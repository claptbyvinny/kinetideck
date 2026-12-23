"""Cross-platform software preview renderer (Pillow + NumPy + bundled ffmpeg).

Renders a KinetiDeck deck (with its ``.blueprint.json`` sidecar) to an MP4
preview *without* Microsoft PowerPoint:

* deterministic auto-running preview timeline (click steps auto-advance,
  interactive triggers run automatically, click-to-play media fires, linked
  SFX cues play at their effect's time)
* exact audio mixdown (autoplay soundtracks, per-click SFX, click-to-play
  audio; optional video audio) - no CreateVideo duration inflation
* native animation playback: filters, fly, zoom, spin, grow/shrink/pulse,
  transparency, fill/text colour, bold, underline, path motion, custom
  compounds
* slide transitions approximated (fade/morph cross-fade, cut instant)
* embedded MP4 video frames decoded via ffmpeg and drawn during their event
* static pictures / GIF first frame, shapes, gradients, alpha, shadows, glow,
  text layout/wrap/alignment, speaker icon & video poster

It renders KinetiDeck decks (blueprint required).  For arbitrary PowerPoint
files use the COM/PowerPoint backend when PowerPoint is available.
"""
from __future__ import annotations

import io
import json
import math
import os
import re
import struct
import subprocess
import tempfile
import wave
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable, Sequence

import numpy as np
from lxml import etree
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

from .constants import A_NS, EMU_PER_INCH, P_NS, R_NS, hex_to_rgb, mix, norm_hex
from .media import ffmpeg_exe

P = f"{{{P_NS}}}"
A = f"{{{A_NS}}}"
R = f"{{{R_NS}}}"
P14 = "{http://schemas.microsoft.com/office/powerpoint/2010/main}"

SLIDE_W_IN = 13.3333333333
SLIDE_H_IN = 7.5
DEFAULT_THEME_TEXT = "#F4F7FF"
THEME_BG = "#070B18"


class PreviewRenderError(RuntimeError):
    pass


# ---------------------------------------------------------------------------
# Small utils
# ---------------------------------------------------------------------------
def _normalize_rId_target(target: str) -> str:
    target = target.replace("\\", "/")
    if target.startswith("/"):
        return target.lstrip("/")
    if target.startswith("../"):
        return "ppt/" + target[3:]
    if target.startswith("media/"):
        return "ppt/" + target
    return target


def _parse_color(el: Any) -> tuple[str, float] | None:
    """Parse an *Fill child (solidFill) → (RRGGBB, alpha 0..1)."""
    if el is None:
        return None
    srgb = el.find(A + "srgbClr")
    if srgb is not None:
        try:
            c = norm_hex(srgb.get("val", "FFFFFF"))
        except Exception:
            c = "FFFFFF"
        alpha = 1.0
        ae = srgb.find(A + "alpha")
        if ae is not None:
            try:
                alpha = max(0.0, min(1.0, int(ae.get("val", "100000")) / 100000.0))
            except Exception:
                pass
        return c, alpha
    # scheme colors fallback (we always use explicit srgbClr in decks)
    return None


def _parse_fill(parent: Any) -> dict[str, Any] | None:
    if parent is None:
        return None
    for child in parent:
        tag = etree.QName(child).localname
        if tag == "noFill":
            return None
        if tag == "solidFill":
            c = _parse_color(child)
            if c:
                return {"type": "solid", "color": c[0], "alpha": c[1]}
            return None
        if tag == "gradFill":
            stops = []
            for gs in child.findall(f"{A}gsLst/{A}gs"):
                try:
                    pos = int(gs.get("pos", "0")) / 100000.0
                except Exception:
                    pos = 0.0
                c = _parse_color(gs)
                if c:
                    stops.append((pos, c[0], c[1]))
            ang_el = child.find(A + "lin")
            try:
                ang = int(ang_el.get("ang", "0")) / 60000.0 if ang_el is not None else 90.0
            except Exception:
                ang = 90.0
            if stops:
                stops.sort(key=lambda s: s[0])
                return {"type": "grad", "stops": stops, "angle": ang}
            return None
    return None


def _parse_line(spPr: Any) -> dict[str, Any] | None:
    ln = spPr.find(A + "ln") if spPr is not None else None
    if ln is None:
        return None
    if ln.find(A + "noFill") is not None:
        return None
    sf = ln.find(A + "solidFill")
    c = _parse_color(sf) if sf is not None else None
    if c is None:
        return None
    try:
        width_pt = int(ln.get("w", "12700")) / 12700.0
    except Exception:
        width_pt = 1.0
    dash = None
    de = ln.find(A + "prstDash")
    if de is not None:
        dash = de.get("val")
    arrow_start = False
    arrow_end = False
    he = ln.find(A + "headEnd")
    te = ln.find(A + "tailEnd")
    if he is not None and he.get("type", "none") != "none":
        arrow_start = True
    if te is not None and te.get("type", "none") != "none":
        arrow_end = True
    return {"color": c[0], "alpha": c[1], "width_pt": width_pt, "dash": dash,
            "arrow_start": arrow_start, "arrow_end": arrow_end}


def _parse_effects(spPr: Any) -> dict[str, Any]:
    out: dict[str, Any] = {"shadow": None, "glow": None}
    el = spPr.find(A + "effectLst") if spPr is not None else None
    if el is None:
        return out
    sh = el.find(A + "outerShdw")
    if sh is not None:
        c = _parse_color(sh)
        out["shadow"] = {
            "blur_pt": int(sh.get("blurRad", "0")) / 12700.0,
            "dist_pt": int(sh.get("dist", "0")) / 12700.0,
            "dir_deg": int(sh.get("dir", "0")) / 60000.0,
            "color": c[0] if c else "000000",
            "alpha": (c[1] if c else 1.0) * 0.5,
        }
    gl = el.find(A + "glow")
    if gl is not None:
        c = _parse_color(gl)
        out["glow"] = {"rad_pt": int(gl.get("rad", "0")) / 12700.0,
                       "color": c[0] if c else "FFFFFF", "alpha": c[1] if c else 0.5}
    return out


def _parse_xfrm(spPr: Any) -> tuple[float, float, float, float, float, bool, bool] | None:
    if spPr is None:
        return None
    xfrm = spPr.find(A + "xfrm")
    if xfrm is None:
        return None
    off, ext = xfrm.find(A + "off"), xfrm.find(A + "ext")
    if off is None or ext is None:
        return None
    try:
        x = int(off.get("x", "0")) / EMU_PER_INCH
        y = int(off.get("y", "0")) / EMU_PER_INCH
        w = int(ext.get("cx", "0")) / EMU_PER_INCH
        h = int(ext.get("cy", "0")) / EMU_PER_INCH
        rot = int(xfrm.get("rot", "0")) / 60000.0
    except Exception:
        return None
    return x, y, w, h, rot, xfrm.get("flipH") == "1", xfrm.get("flipV") == "1"


def _parse_text(txBody: Any) -> dict[str, Any]:
    out: dict[str, Any] = {"paragraphs": [], "anchor": "t", "insets_in": (0.0, 0.0, 0.0, 0.0), "wrap": "square"}
    if txBody is None:
        return out
    bp = txBody.find(A + "bodyPr")
    if bp is not None:
        out["anchor"] = bp.get("anchor", "t")
        def _ins(k: str, default: int) -> float:
            try:
                return int(bp.get(k, str(default))) / EMU_PER_INCH
            except Exception:
                return default / EMU_PER_INCH
        out["insets_in"] = (_ins("lIns", 91440), _ins("tIns", 45720), _ins("rIns", 91440), _ins("bIns", 45720))
        out["wrap"] = bp.get("wrap", "square")
    for p in txBody.findall(A + "p"):
        para: dict[str, Any] = {"runs": [], "align": "left", "line_spacing": None, "space_after_pt": 0.0}
        pPr = p.find(A + "pPr")
        if pPr is not None:
            al = pPr.get("algn", "l")
            para["align"] = {"l": "left", "ctr": "center", "r": "right", "just": "justify"}.get(al, "left")
            ln = pPr.find(f"{A}lnSpc/{A}spcPct")
            if ln is not None:
                try:
                    para["line_spacing"] = int(ln.get("val", "100000")) / 100000.0
                except Exception:
                    pass
            sa = pPr.find(f"{A}spcAft/{A}spcPts")
            if sa is not None:
                try:
                    para["space_after_pt"] = int(sa.get("val", "0")) / 100.0
                except Exception:
                    pass
        for child in p:
            tag = etree.QName(child).localname
            if tag == "r":
                rPr = child.find(A + "rPr")
                style = {"size_pt": 18.0, "bold": False, "italic": False, "color": DEFAULT_THEME_TEXT,
                         "alpha": 1.0, "font": "Segoe UI", "spc_pt": 0.0}
                if rPr is not None:
                    try:
                        style["size_pt"] = int(rPr.get("sz", "1800")) / 100.0
                    except Exception:
                        pass
                    style["bold"] = rPr.get("b") == "1"
                    style["italic"] = rPr.get("i") == "1"
                    try:
                        style["spc_pt"] = int(rPr.get("spc", "0")) / 100.0
                    except Exception:
                        pass
                    sf = rPr.find(A + "solidFill")
                    c = _parse_color(sf) if sf is not None else None
                    if c:
                        style["color"], style["alpha"] = c
                    latin = rPr.find(A + "latin")
                    if latin is not None and latin.get("typeface"):
                        style["font"] = latin.get("typeface")
                t = child.find(A + "t")
                if t is not None and t.text:
                    para["runs"].append({"text": t.text, **style})
            elif tag == "br":
                para["runs"].append({"text": "\n", "size_pt": 18.0, "bold": False, "italic": False,
                                     "color": DEFAULT_THEME_TEXT, "alpha": 1.0, "font": "Segoe UI",
                                     "spc_pt": 0.0})
        out["paragraphs"].append(para)
    return out


@dataclass
class SlideModel:
    index: int
    part: str
    bg: dict[str, Any] | None
    shapes: list[dict[str, Any]]
    by_id: dict[int, dict[str, Any]]
    rels: dict[str, dict[str, str]]


def _load_rels(z: zipfile.ZipFile, slide_part: str) -> dict[str, dict[str, str]]:
    p = Path(slide_part)
    rp = str(p.parent / "_rels" / (p.name + ".rels")).replace("\\", "/")
    out: dict[str, dict[str, str]] = {}
    if rp not in z.namelist():
        return out
    root = etree.fromstring(z.read(rp))
    for r in root:
        out[r.get("Id")] = {"type": r.get("Type", ""), "target": _normalize_rId_target(r.get("Target", ""))}
    return out


def _convert_shape_model(z: zipfile.ZipFile, el: Any, rels: dict[str, dict[str, str]],
                         image_cache: dict[str, Image.Image]) -> dict[str, Any] | None:
    tag = etree.QName(el).localname
    if tag == "sp":
        nv = el.find(P + "nvSpPr")
        cnv = nv.find(P + "cNvPr")
        spPr = el.find(P + "spPr")
        xf = _parse_xfrm(spPr)
        if xf is None:
            return None
        x, y, w, h, rot, fh, fv = xf
        prst_el = spPr.find(A + "prstGeom")
        prst = prst_el.get("prst", "rect") if prst_el is not None else "rect"
        adj = 0.0
        if prst_el is not None:
            gd = prst_el.find(f"{A}avLst/{A}gd")
            if gd is not None:
                m = gd.get("fmla", "")
                try:
                    adj = float(m.split()[-1]) / 100000.0
                except Exception:
                    adj = 0.0
        text = _parse_text(el.find(P + "txBody"))
        eff = _parse_effects(spPr)
        return {
            "kind": "sp", "id": int(cnv.get("id")), "name": cnv.get("name", ""),
            "x": x, "y": y, "w": w, "h": h, "rot": rot, "flipH": fh, "flipV": fv,
            "prst": prst, "adj": adj, "fill": _parse_fill(spPr), "line": _parse_line(spPr),
            "shadow": eff["shadow"], "glow": eff["glow"], **text,
        }
    if tag == "cxnSp":
        nv = el.find(P + "nvCxnSpPr")
        cnv = nv.find(P + "cNvPr")
        spPr = el.find(P + "spPr")
        xf = _parse_xfrm(spPr)
        if xf is None:
            return None
        x, y, w, h, rot, fh, fv = xf
        line = _parse_line(spPr)
        # connector endpoints from off/ext + flips
        if fh:
            x1, x2 = x + w, x
        else:
            x1, x2 = x, x + w
        if fv:
            y1, y2 = y + h, y
        else:
            y1, y2 = y, y + h
        return {"kind": "cxn", "id": int(cnv.get("id")), "name": cnv.get("name", ""),
                "x": x, "y": y, "w": w, "h": h, "rot": rot, "flipH": fh, "flipV": fv,
                "prst": "line", "line": line, "x1": x1, "y1": y1, "x2": x2, "y2": y2,
                "fill": None, "shadow": None, "glow": None, "paragraphs": [], "anchor": "t",
                "insets_in": (0, 0, 0, 0), "wrap": "square"}
    if tag == "pic":
        nv = el.find(P + "nvPicPr")
        cnv = nv.find(P + "cNvPr")
        spPr = el.find(P + "spPr")
        xf = _parse_xfrm(spPr)
        if xf is None:
            return None
        x, y, w, h, rot, fh, fv = xf
        blip = el.find(f"{P}blipFill/{A}blip")
        img = None
        if blip is not None:
            rid = blip.get(f"{{{R_NS}}}embed")
            rel = rels.get(rid or "")
            if rel and rel["type"].endswith("/image"):
                target = rel["target"]
                if target not in image_cache:
                    try:
                        image_cache[target] = Image.open(io.BytesIO(z.read(target))).convert("RGBA")
                    except Exception:
                        image_cache[target] = Image.new("RGBA", (4, 4), (80, 80, 80, 255))
                img = image_cache[target]
        media_part = None
        raw_media = None
        nvPr = nv.find(P + "nvPr")
        if nvPr is not None:
            for tagname, kind in ((A + "audioFile", "audio"), (A + "videoFile", "video")):
                f = nvPr.find(tagname)
                if f is not None:
                    raw_media = kind
                    rid = f.get(f"{{{R_NS}}}link")
                    rel = rels.get(rid or "")
                    if rel:
                        media_part = rel["target"]
                    break
            if media_part is None:
                # p14:media ext embed
                for m in nvPr.iter(P14 + "media"):
                    rid = m.get(f"{{{R_NS}}}embed")
                    rel = rels.get(rid or "")
                    if rel:
                        media_part = rel["target"]
                        break
        return {"kind": "pic", "id": int(cnv.get("id")), "name": cnv.get("name", ""),
                "x": x, "y": y, "w": w, "h": h, "rot": rot, "flipH": fh, "flipV": fv,
                "prst": "rect", "image": img, "media_part": media_part, "raw_media": raw_media,
                "fill": None, "line": None, "shadow": None, "glow": None, "paragraphs": [],
                "anchor": "t", "insets_in": (0, 0, 0, 0), "wrap": "square"}
    return None


def parse_slide_model(z: zipfile.ZipFile, slide_part: str, index: int,
                      image_cache: dict[str, Image.Image] | None = None) -> SlideModel:
    if image_cache is None:
        image_cache = {}
    rels = _load_rels(z, slide_part)
    root = etree.fromstring(z.read(slide_part))
    cSld = root.find(P + "cSld")
    bg = None
    bgPr = cSld.find(f"{P}bg/{P}bgPr") if cSld is not None else None
    if bgPr is not None:
        bg = _parse_fill(bgPr)
    if bg is None:
        bg = {"type": "grad", "stops": [(0.0, "#070B18", 1.0), (1.0, "#111B36", 1.0)], "angle": 135.0}
    shapes: list[dict[str, Any]] = []
    by_id: dict[int, dict[str, Any]] = {}
    spTree = cSld.find(P + "spTree") if cSld is not None else None
    if spTree is not None:
        for el in spTree:
            tag = etree.QName(el).localname
            if tag not in ("sp", "cxnSp", "pic"):
                continue
            m = _convert_shape_model(z, el, rels, image_cache)
            if m is not None:
                shapes.append(m)
                by_id[m["id"]] = m
    return SlideModel(index=index, part=slide_part, bg=bg, shapes=shapes, by_id=by_id, rels=rels)


# ---------------------------------------------------------------------------
# Text + font helpers
# ---------------------------------------------------------------------------
_FONT_DIRS = [Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts",
              Path("/usr/share/fonts/truetype"), Path("/usr/share/fonts"), Path("/Library/Fonts"),
              Path("/System/Library/Fonts")]
_FONT_FILES = {
    ("Segoe UI", False): ["segoeui.ttf", "DejaVuSans.ttf", "LiberationSans-Regular.ttf", "Arial.ttf"],
    ("Segoe UI", True): ["segoeuib.ttf", "DejaVuSans-Bold.ttf", "LiberationSans-Bold.ttf", "Arial Bold.ttf"],
    ("Bahnschrift", False): ["bahnschrift.ttf", "segoeuib.ttf", "DejaVuSans-Bold.ttf", "Arial Bold.ttf"],
    ("Bahnschrift", True): ["bahnschrift.ttf", "segoeuib.ttf", "DejaVuSans-Bold.ttf", "Arial Bold.ttf"],
    ("Georgia", False): ["georgia.ttf", "DejaVuSerif.ttf", "LiberationSerif-Regular.ttf"],
    ("Georgia", True): ["georgiab.ttf", "DejaVuSerif-Bold.ttf", "LiberationSerif-Bold.ttf"],
    ("Consolas", False): ["consola.ttf", "DejaVuSansMono.ttf", "LiberationMono-Regular.ttf"],
    ("Consolas", True): ["consolab.ttf", "DejaVuSansMono-Bold.ttf", "LiberationMono-Bold.ttf"],
    ("Cascadia Mono", False): ["CascadiaMono.ttf", "consola.ttf", "DejaVuSansMono.ttf"],
    ("Cascadia Mono", True): ["CascadiaMono-Bold.ttf", "consolab.ttf", "DejaVuSansMono-Bold.ttf"],
}
_font_cache: dict[tuple[str, int, bool, bool], ImageFont.FreeTypeFont | ImageFont.ImageFont] = {}
_font_file_cache: dict[tuple[str, bool, bool], str | None] = {}
_symbol_font_file_cache: str | None | bool = False


def _find_symbol_font_file() -> str | None:
    global _symbol_font_file_cache
    if _symbol_font_file_cache is not False:
        return _symbol_font_file_cache  # type: ignore[return-value]
    for nm in ("seguisym.ttf", "DejaVuSans.ttf", "segoeui.ttf", "arial.ttf"):
        for d in _FONT_DIRS:
            p = d / nm
            if p.exists():
                _symbol_font_file_cache = str(p)
                return _symbol_font_file_cache
    _symbol_font_file_cache = None
    return None


def load_symbol_font(size_px: float):
    size_i = max(1, int(round(size_px)))
    key = ("<symbol>", size_i, False, False)
    if key in _font_cache:
        return _font_cache[key]
    path = _find_symbol_font_file()
    try:
        f = ImageFont.truetype(path, size_i) if path else ImageFont.load_default()
    except Exception:
        f = ImageFont.load_default()
    _font_cache[key] = f
    return f


def _needs_symbol(tok: str) -> bool:
    return any(ord(ch) >= 0x2500 for ch in tok)


def _find_font_file(family: str, bold: bool, italic: bool) -> str | None:
    key = (family, bold, italic)
    if key in _font_file_cache:
        return _font_file_cache[key]
    names: list[str] = []
    for (fam, b), lst in _FONT_FILES.items():
        if fam.lower() == str(family).lower() and b == bold:
            names = lst
            break
    if not names:
        names = _FONT_FILES[("Segoe UI", bold)]
    found = None
    for nm in names:
        for d in _FONT_DIRS:
            for p in (d / nm, d / nm.lower()):
                if p.exists():
                    found = str(p)
                    break
            if found:
                break
        if found:
            break
    _font_file_cache[key] = found
    return found


def load_font(family: str, size_px: float, bold: bool = False, italic: bool = False):
    size_i = max(1, int(round(size_px)))
    key = (str(family), size_i, bool(bold), bool(italic))
    if key in _font_cache:
        return _font_cache[key]
    path = _find_font_file(str(family), bool(bold), bool(italic))
    f: Any
    if path:
        try:
            f = ImageFont.truetype(path, size_i)
            if bold and "bahnschrift" in path.lower():
                try:
                    f.set_variation_by_name("Bold")
                except Exception:
                    pass
        except Exception:
            f = ImageFont.load_default()
    else:
        try:
            f = ImageFont.load_default(size=size_i)
        except Exception:
            f = ImageFont.load_default()
    _font_cache[key] = f
    return f


def _rgb(c: str) -> tuple[int, int, int]:
    return hex_to_rgb(c)


def _rgba(c: str, alpha: float = 1.0) -> tuple[int, int, int, int]:
    r, g, b = hex_to_rgb(c)
    return r, g, b, int(round(max(0.0, min(1.0, alpha)) * 255))


# ---------------------------------------------------------------------------
# State evaluation
# ---------------------------------------------------------------------------
def _ease_curve(p: float, accel: float, decel: float) -> float:
    p = max(0.0, min(1.0, p))
    a = max(0.0, min(1.0, accel or 0.0))
    d = max(0.0, min(1.0, decel or 0.0))
    if a <= 1e-6 and d <= 1e-6:
        return p
    # cubic-bezier(a, 0, 1-d, 1)
    x1, x2 = a, 1.0 - d
    # solve x(t)=p via bisection
    lo, hi = 0.0, 1.0
    for _ in range(24):
        t = (lo + hi) / 2
        x = 3 * (1 - t) ** 2 * t * x1 + 3 * (1 - t) * t * t * x2 + t ** 3
        if x < p:
            lo = t
        else:
            hi = t
    t = (lo + hi) / 2
    return 3 * (1 - t) ** 2 * t * 0.0 + 3 * (1 - t) * t * t * 1.0 + t ** 3


def _phase(inst: dict[str, Any], elapsed: float) -> tuple[float, str]:
    """Return (progress 0..1, status 'active'|'done') for an effect at elapsed ms."""
    dur = max(1.0, float(inst.get("duration_ms", 500)))
    repeat = max(1.0, float(inst.get("repeat", 1.0)))
    rev = bool(inst.get("auto_reverse", False))
    total = dur * repeat * (2.0 if rev else 1.0)
    accel = float(inst.get("accel", 0.0) or 0.0)
    decel = float(inst.get("decel", 0.0) or 0.0)
    if elapsed >= total - 1e-6:
        raw_end = 0.0 if rev else 1.0
        return _ease_curve(raw_end, accel, decel), "done"
    if rev:
        unit = dur * 2.0
        within = elapsed % unit
        raw = within / dur if within <= dur else 2.0 - within / dur
    else:
        raw = (elapsed % dur) / dur
    return _ease_curve(raw, accel, decel), "active"


def _is_entrance(spec: dict[str, Any]) -> bool:
    e = spec.get("effect")
    m = spec.get("mode")
    return e in ("appear", "filter", "fly", "zoom") and m == "entr"


def _is_exit(spec: dict[str, Any]) -> bool:
    e = spec.get("effect")
    m = spec.get("mode")
    return e in ("appear", "filter", "fly") and m == "exit"


def _eval_formula(formula: str, w_frac: float, h_frac: float) -> float:
    """Evaluate fly formulas like '1+#ppt_h/2', '0-#ppt_w/2', '#ppt_y'."""
    s = formula.strip()
    # only the forms our fly generator emits and '#' placeholders
    s = s.replace("#ppt_w", f"({w_frac})").replace("#ppt_h", f"({h_frac})")
    s = s.replace("#ppt_x", "0").replace("#ppt_y", "0")
    try:
        return float(eval(s, {"__builtins__": {}}, {}))
    except Exception:
        return 0.0


_path_cache: dict[str, list[tuple[str, list[tuple[float, float]]]]] = {}


def _parse_path(path: str) -> list[tuple[str, list[tuple[float, float]]]]:
    if path in _path_cache:
        return _path_cache[path]
    toks = path.replace(",", " ").split()
    segs: list[tuple[str, list[tuple[float, float]]]] = []
    i = 0
    cmd = None
    while i < len(toks):
        t = toks[i]
        if t in ("M", "L", "C", "Z", "E"):
            cmd = t
            i += 1
            if cmd in ("Z", "E"):
                segs.append((cmd, []))
                continue
        if cmd in ("M", "L"):
            if i + 1 >= len(toks):
                break
            segs.append((cmd, [(float(toks[i]), float(toks[i + 1]))]))
            i += 2
            if cmd == "M":
                cmd = "L"
        elif cmd == "C":
            if i + 5 >= len(toks):
                break
            segs.append((cmd, [(float(toks[i]), float(toks[i + 1])),
                               (float(toks[i + 2]), float(toks[i + 3])),
                               (float(toks[i + 4]), float(toks[i + 5]))]))
            i += 6
        else:
            i += 1
    _path_cache[path] = segs
    return segs


def _path_point(path: str, p: float) -> tuple[float, float]:
    """Approximate point at p (0..1) along a motion path (uniform arc length)."""
    segs = _parse_path(path)
    if not segs:
        return 0.0, 0.0
    pts: list[tuple[float, float]] = []
    cur = (0.0, 0.0)
    start = (0.0, 0.0)
    # sample polyline points along all segments
    for cmd, coords in segs:
        if cmd == "M":
            cur = coords[0]
            start = cur
            pts.append(cur)
        elif cmd == "L":
            cur = coords[0]
            pts.append(cur)
        elif cmd == "C":
            c1, c2, end = coords
            for k in range(1, 17):
                u = k / 16.0
                x = ((1 - u) ** 3 * cur[0] + 3 * (1 - u) ** 2 * u * c1[0]
                     + 3 * (1 - u) * u * u * c2[0] + u ** 3 * end[0])
                y = ((1 - u) ** 3 * cur[1] + 3 * (1 - u) ** 2 * u * c1[1]
                     + 3 * (1 - u) * u * u * c2[1] + u ** 3 * end[1])
                pts.append((x, y))
            cur = end
        elif cmd in ("Z", "E"):
            if cmd == "Z":
                pts.append(start)
                cur = start
    if not pts:
        return 0.0, 0.0
    if len(pts) == 1:
        return pts[0]
    cum = [0.0]
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        cum.append(cum[-1] + math.hypot(x1 - x0, y1 - y0))
    total = cum[-1]
    if total <= 1e-12:
        return pts[-1]
    target = max(0.0, min(1.0, p)) * total
    for i in range(1, len(cum)):
        if cum[i] >= target:
            seg_len = cum[i] - cum[i - 1]
            u = 0.0 if seg_len <= 1e-12 else (target - cum[i - 1]) / seg_len
            return (pts[i - 1][0] + (pts[i][0] - pts[i - 1][0]) * u,
                    pts[i - 1][1] + (pts[i][1] - pts[i - 1][1]) * u)
    return pts[-1]


def _shape_base_fill_color(shape: dict[str, Any]) -> str:
    f = shape.get("fill")
    if f and f.get("type") == "solid":
        return f["color"]
    if f and f.get("type") == "grad" and f.get("stops"):
        return f["stops"][0][1]
    return "#000000"


def _shape_para_base_color(shape: dict[str, Any], pi: int) -> str:
    paras = shape.get("paragraphs") or []
    if 0 <= pi < len(paras):
        for r in paras[pi].get("runs", []):
            if r.get("text", "").strip():
                return r.get("color", DEFAULT_THEME_TEXT)
        if paras[pi].get("runs"):
            return paras[pi]["runs"][0].get("color", DEFAULT_THEME_TEXT)
    return DEFAULT_THEME_TEXT


def _merge_clip(existing: Any, new: Any) -> Any:
    # keep the most restrictive; sufficient for preview
    if existing is None:
        return new
    if new is None:
        return existing
    return new


def _effect_state(shape: dict[str, Any], shape_effects: list[dict[str, Any]], t_ms: float,
                  slide_w_px: float, slide_h_px: float, dpi: float) -> dict[str, Any]:
    state: dict[str, Any] = {
        "visible": True, "opacity": 1.0, "dx": 0.0, "dy": 0.0, "scale": 1.0, "rot": float(shape.get("rot", 0.0)),
        "clip": None, "fill_override": None, "para_overrides": {},
    }
    if not shape_effects:
        return state
    entrance_starts = [float(e["preview_start_ms"]) for e in shape_effects if _is_entrance(e.get("spec", {}))]
    if entrance_starts:
        first_ent = min(entrance_starts)
        if t_ms < first_ent - 1e-6:
            state["visible"] = False
            return state
        state["visible"] = False  # becomes visible when the entrance starts
    w_px = float(shape["w"]) * dpi
    h_px = float(shape["h"]) * dpi
    w_frac = float(shape["w"]) / SLIDE_W_IN
    h_frac = float(shape["h"]) / SLIDE_H_IN

    for e in shape_effects:
        start = float(e["preview_start_ms"])
        elapsed = t_ms - start
        if elapsed < -1e-6:
            continue
        spec = e.get("spec") or {}
        effect = spec.get("effect")
        mode = spec.get("mode")
        opts = spec.get("opts") or {}
        estart = e.get("preview_start_ms", start)
        # elapsed relative to effect start already includes delay via preview_start
        p, status = _phase(e, elapsed)
        dur = max(1.0, float(e.get("duration_ms", 500)))

        if effect == "appear":
            if mode == "exit":
                if elapsed >= 0:
                    state["visible"] = False
            else:
                state["visible"] = True
            continue

        if effect == "filter":
            filt = str(opts.get("filter", "fade"))
            if mode == "entr":
                state["visible"] = True
                if filt.startswith("wipe"):
                    d = filt[5:-1] if "(" in filt else "down"
                    state["clip"] = _merge_clip(state["clip"], {"type": "wipe", "dir": d, "p": p, "entr": True})
                elif filt.startswith("circle"):
                    state["clip"] = _merge_clip(state["clip"], {"type": "circle", "p": p, "entr": True})
                else:
                    # fade, dissolve and exotic filters approximated by opacity/blinds
                    state["opacity"] *= p
            else:  # exit
                if status == "done":
                    state["visible"] = False
                else:
                    state["visible"] = True
                    if filt.startswith("wipe"):
                        d = filt[5:-1] if "(" in filt else "down"
                        state["clip"] = _merge_clip(state["clip"], {"type": "wipe", "dir": d, "p": p, "entr": False})
                    else:
                        state["opacity"] *= max(0.0, 1.0 - p)
            continue

        if effect == "fly":
            attr = opts.get("attr", "ppt_y")
            formula = opts.get("formula", "#ppt_y")
            direction = opts.get("direction", "bottom")
            if mode == "entr":
                state["visible"] = True
                # start offset relative to resting top-left in px
                if attr == "ppt_x":
                    start_frac = _eval_formula(formula, w_frac, h_frac) + (w_frac / 2.0 if formula.startswith("1+") else -w_frac / 2.0) * 0
                    # formula includes #ppt_w/2 terms already; base is slide coordinate fraction
                    rest_px = float(shape["x"]) * dpi
                    start_px = start_frac * slide_w_px
                    off = start_px - rest_px
                    state["dx"] += off * (1.0 - p)
                else:
                    start_frac = _eval_formula(formula, w_frac, h_frac)
                    rest_px = float(shape["y"]) * dpi
                    start_px = start_frac * slide_h_px
                    off = start_px - rest_px
                    state["dy"] += off * (1.0 - p)
            else:
                if status == "done":
                    state["visible"] = False
                else:
                    state["visible"] = True
                    if attr == "ppt_x":
                        dest_frac = _eval_formula(formula, w_frac, h_frac)
                        off = dest_frac * slide_w_px - float(shape["x"]) * dpi
                        state["dx"] += off * p
                    else:
                        dest_frac = _eval_formula(formula, w_frac, h_frac)
                        off = dest_frac * slide_h_px - float(shape["y"]) * dpi
                        state["dy"] += off * p
            continue

        if effect == "zoom":
            state["visible"] = True
            state["scale"] *= p
            continue

        if effect == "spin":
            by = float(opts.get("by", opts.get("degrees", 360)))
            state["rot"] += by * p
            continue

        if effect == "scale":
            pct = float(opts.get("scale", opts.get("to", 150)))
            sx = float(opts.get("scale_x", pct))
            sy = float(opts.get("scale_y", pct))
            # approximate uniform scalar from geometric mean of x/y factors
            factor = 1.0 + ((max(0.001, sx / 100.0) * max(0.001, sy / 100.0)) ** 0.5 - 1.0) * p
            state["scale"] *= factor
            continue

        if effect == "transparency":
            target = float(opts.get("to", opts.get("opacity", 0.5)))
            state["opacity"] *= max(0.0, min(1.0, 1.0 + (target - 1.0) * p))
            continue

        if effect == "fill_color":
            target = norm_hex(opts.get("to", opts.get("color", "#FFFFFF")))
            base = state["fill_override"] or _shape_base_fill_color(shape)
            state["fill_override"] = mix(base, target, p)
            continue

        if effect == "text_color":
            target = norm_hex(opts.get("to", opts.get("color", "#FFFFFF")))
            p0 = int(e.get("para_start", 0) or 0)
            p1 = int(e.get("para_end", p0) or p0)
            for pi in range(p0, p1 + 1):
                ov = state["para_overrides"].setdefault(pi, {})
                ov["color"] = mix(_shape_para_base_color(shape, pi), target, p)
            continue

        if effect == "bold":
            p0 = int(e.get("para_start", 0) or 0)
            p1 = int(e.get("para_end", p0) or p0)
            for pi in range(p0, p1 + 1):
                state["para_overrides"].setdefault(pi, {})["bold"] = True
            continue

        if effect == "underline":
            p0 = int(e.get("para_start", 0) or 0)
            p1 = int(e.get("para_end", p0) or p0)
            for pi in range(p0, p1 + 1):
                state["para_overrides"].setdefault(pi, {})["underline"] = True
            continue

        if effect == "color_pulse":
            target = norm_hex(opts.get("to", opts.get("color", "#FFFFFF")))
            p0 = int(e.get("para_start", 0) or 0)
            p1 = int(e.get("para_end", p0) or p0)
            base_fill = _shape_base_fill_color(shape)
            state["fill_override"] = mix(base_fill, target, p)
            for pi in range(p0, p1 + 1):
                state["para_overrides"].setdefault(pi, {})["color"] = mix(
                    _shape_para_base_color(shape, pi), target, p)
            continue

        if effect == "blink":
            # discrete: hidden in the first half of each cycle, visible in the second
            cyc = (elapsed % dur) / dur
            state["visible"] = cyc >= 0.5
            continue

        if effect == "path":
            path = opts.get("path", "M 0 0 L 0.25 0 E")
            x, y = _path_point(path, p)
            state["dx"] += x * slide_w_px
            state["dy"] += y * slide_h_px
            continue

        if effect == "custom":
            if opts.get("show", True):
                state["visible"] = True
            for beh in opts.get("behaviors") or []:
                typ = str(beh.get("type", beh.get("name", ""))).lower()
                if typ in ("motion", "move", "path"):
                    path = beh.get("path")
                    if path is None:
                        dx = float(beh.get("dx", 0.0) or 0.0)
                        dy = float(beh.get("dy", 0.0) or 0.0)
                        if "dx_in" in beh or "dy_in" in beh:
                            dx = float(beh.get("dx_in", 0.0) or 0.0) / SLIDE_W_IN
                            dy = float(beh.get("dy_in", 0.0) or 0.0) / SLIDE_H_IN
                        path = f"M 0 0 L {dx} {dy} E"
                    x, y = _path_point(path, p)
                    state["dx"] += x * slide_w_px
                    state["dy"] += y * slide_h_px
                elif typ in ("rotate", "rotation", "spin"):
                    state["rot"] += float(beh.get("by", beh.get("degrees", 360))) * p
                elif typ in ("scale", "grow"):
                    pct = float(beh.get("scale", beh.get("by", 150)))
                    sx = float(beh.get("x", pct))
                    sy = float(beh.get("y", pct))
                    state["scale"] *= 1.0 + ((max(0.001, sx / 100.0) * max(0.001, sy / 100.0)) ** 0.5 - 1.0) * p
                elif typ == "transparency":
                    target = float(beh.get("to", 0.5))
                    state["opacity"] *= max(0.0, min(1.0, 1.0 + (target - 1.0) * p))
                elif typ == "fill_color":
                    target = norm_hex(beh.get("to", "#FFFFFF"))
                    state["fill_override"] = mix(state["fill_override"] or _shape_base_fill_color(shape), target, p)
                elif typ == "text_color":
                    target = norm_hex(beh.get("to", "#FFFFFF"))
                    for pi in range(len(shape.get("paragraphs") or [])):
                        state["para_overrides"].setdefault(pi, {})["color"] = mix(
                            _shape_para_base_color(shape, pi), target, p)
                elif typ == "fade_in":
                    state["visible"] = True
                    state["opacity"] *= p
                elif typ == "fade_out":
                    if status == "done":
                        state["visible"] = False
                    else:
                        state["opacity"] *= max(0.0, 1.0 - p)
                elif typ == "show":
                    state["visible"] = True
                elif typ == "hide":
                    if status == "done" or elapsed >= 0:
                        state["visible"] = False
            continue
    return state


# ---------------------------------------------------------------------------
# Shape layer rendering
# ---------------------------------------------------------------------------
def _adj_frac(shape: dict[str, Any]) -> float:
    try:
        return max(0.0, min(0.5, float(shape.get("adj", 0.0))))
    except Exception:
        return 0.0


def _polygon_for_arrow(shape: dict[str, Any], l: float, t: float, r: float, b: float) -> list[tuple[float, float]]:
    w, h = r - l, b - t
    prst = shape.get("prst", "rightArrow")
    if prst in ("rightArrow", "leftArrow"):
        head = min(w * 0.45, h * 0.55)
        shaft = h * 0.48
        cy = (t + b) / 2
        if prst == "rightArrow":
            return [(l, cy - shaft / 2), (r - head, cy - shaft / 2), (r - head, t), (r, cy),
                    (r - head, b), (r - head, cy + shaft / 2), (l, cy + shaft / 2)]
        return [(r, cy - shaft / 2), (l + head, cy - shaft / 2), (l + head, t), (l, cy),
                (l + head, b), (l + head, cy + shaft / 2), (r, cy + shaft / 2)]
    if prst in ("upArrow", "downArrow"):
        head = min(h * 0.45, w * 0.55)
        shaft = w * 0.48
        cx = (l + r) / 2
        if prst == "upArrow":
            return [(cx - shaft / 2, b), (cx - shaft / 2, t + head), (l, t + head), (cx, t),
                    (r, t + head), (cx + shaft / 2, t + head), (cx + shaft / 2, b)]
        return [(cx - shaft / 2, t), (cx - shaft / 2, b - head), (l, b - head), (cx, b),
                (r, b - head), (cx + shaft / 2, b - head), (cx + shaft / 2, t)]
    return [(l, t), (r, t), (r, b), (l, b)]


def _shape_mask(shape: dict[str, Any], size: tuple[int, int], offset: tuple[float, float],
                shape_box: tuple[float, float, float, float], value: int = 255,
                outlined_only: bool = False, stroke_px: int = 1) -> Image.Image:
    mask = Image.new("L", size, 0)
    d = ImageDraw.Draw(mask)
    l, t, r, b = shape_box
    ox, oy = offset
    l += ox; t += oy; r += ox; b += oy
    prst = shape.get("prst", "rect")
    if outlined_only:
        wpx = max(1, int(stroke_px))
        if prst == "ellipse":
            d.ellipse([l, t, r, b], outline=value, width=wpx)
        elif prst == "roundRect":
            rad = _adj_frac(shape) * min(r - l, b - t)
            d.rounded_rectangle([l, t, r, b], radius=rad, outline=value, width=wpx)
        elif prst in ("rightArrow", "leftArrow", "upArrow", "downArrow"):
            pts = _polygon_for_arrow(shape, l, t, r, b)
            d.line(pts + [pts[0]], fill=value, width=wpx, joint="curve")
        else:
            d.rectangle([l, t, r, b], outline=value, width=wpx)
        return mask
    if prst == "ellipse":
        d.ellipse([l, t, r, b], fill=value)
    elif prst == "roundRect":
        rad = _adj_frac(shape) * min(r - l, b - t)
        d.rounded_rectangle([l, t, r, b], radius=rad, fill=value)
    elif prst in ("rightArrow", "leftArrow", "upArrow", "downArrow"):
        d.polygon(_polygon_for_arrow(shape, l, t, r, b), fill=value)
    else:
        d.rectangle([l, t, r, b], fill=value)
    return mask


def _gradient_image(size: tuple[int, int], stops: Sequence[tuple[float, str, float]], angle_deg: float) -> Image.Image:
    w, h = size
    if w <= 0 or h <= 0:
        return Image.new("RGBA", (1, 1), (0, 0, 0, 0))
    xs = np.linspace(0.0, 1.0, w)[None, :]
    ys = np.linspace(0.0, 1.0, h)[:, None]
    rad = math.radians(angle_deg)
    proj = xs * math.cos(rad) + ys * math.sin(rad)
    pmin, pmax = float(proj.min()), float(proj.max())
    if pmax - pmin < 1e-9:
        proj = np.zeros_like(proj)
    else:
        proj = (proj - pmin) / (pmax - pmin)
    stops = sorted(stops, key=lambda s: s[0])
    pos = np.array([s[0] for s in stops], dtype=float)
    cols = np.array([_rgba(s[1], s[2] if len(s) > 2 else 1.0) for s in stops], dtype=float)
    out = np.zeros((h, w, 4), dtype=float)
    for ch in range(4):
        out[..., ch] = np.interp(proj, pos, cols[:, ch])
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), "RGBA")


def _draw_text_layer(layer: Image.Image, shape: dict[str, Any], bx: float, by: float, bw: float, bh: float,
                     dpi: float, para_overrides: dict[int, dict[str, Any]]) -> None:
    paras = shape.get("paragraphs") or []
    if not paras:
        return
    l_ins, t_ins, r_ins, b_ins = (float(v) * dpi for v in shape.get("insets_in", (0, 0, 0, 0)))
    box_l = bx + l_ins
    box_t = by + t_ins
    wrap_w = max(1.0, bw - l_ins - r_ins)
    avail_h = max(1.0, bh - t_ins - b_ins)
    overlay = Image.new("RGBA", layer.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    # Build wrapped lines first to compute total height
    paragraphs_lines: list[dict[str, Any]] = []
    for pi, para in enumerate(paras):
        ov = para_overrides.get(pi, {})
        runs = para.get("runs") or []
        atoms: list[dict[str, Any]] = []
        base_size = 18.0
        first_run = True
        for run in runs:
            size_pt = float(run.get("size_pt", 18.0)) or 18.0
            if first_run:
                base_size = size_pt
                first_run = False
            else:
                base_size = max(base_size, size_pt)
            col = ov.get("color") or run.get("color", DEFAULT_THEME_TEXT)
            bold = bool(ov.get("bold", False)) or bool(run.get("bold", False))
            italic = bool(run.get("italic", False))
            underline = bool(ov.get("underline", False))
            font = load_font(run.get("font", "Segoe UI"), size_pt * dpi / 72.0, bold, italic)
            spc_px = float(run.get("spc_pt", 0.0) or 0.0) * dpi / 72.0
            text = run.get("text", "")
            parts = text.split("\n")
            for k, part in enumerate(parts):
                if k > 0:
                    atoms.append({"newline": True})
                for tok in re.findall(r"\S+|\s+", part):
                    use_font = load_symbol_font(size_pt * dpi / 72.0) if _needs_symbol(tok) else font
                    atoms.append({"text": tok, "font": use_font, "bold": bold, "underline": underline,
                                  "color": col, "alpha": float(run.get("alpha", 1.0)), "size_pt": size_pt,
                                  "spc_px": spc_px, "base_font": font})
        # greedy wrap
        lines: list[list[dict[str, Any]]] = [[]]
        line_w = 0.0
        for atom in atoms:
            if atom.get("newline"):
                lines.append([])
                line_w = 0.0
                continue
            is_space = atom["text"].isspace()
            w_atom = draw.textlength(atom["text"], font=atom["font"]) + atom["spc_px"] * len(atom["text"])
            if (not is_space) and line_w > 0 and line_w + w_atom > wrap_w:
                # trim trailing space atoms from previous line
                while lines[-1] and lines[-1][-1]["text"].isspace():
                    lines[-1].pop()
                lines.append([])
                line_w = 0.0
            if is_space and not lines[-1]:
                continue
            atom = dict(atom)
            atom["width"] = w_atom
            lines[-1].append(atom)
            line_w += w_atom
        # trim trailing spaces on each line
        for ln in lines:
            while ln and ln[-1]["text"].isspace():
                ln.pop()
        line_spacing = float(para.get("line_spacing") or 1.0)
        line_h = base_size * dpi / 72.0 * 1.2 * line_spacing
        paragraphs_lines.append({"lines": lines, "line_h": line_h,
                                 "space_after": float(para.get("space_after_pt", 0.0)) * dpi / 72.0,
                                 "align": para.get("align", "left")})
    total_h = sum(p["line_h"] * max(1, len(p["lines"])) + p["space_after"] for p in paragraphs_lines)
    anchor = shape.get("anchor", "t")
    if anchor == "ctr":
        y = box_t + (avail_h - total_h) / 2.0
    elif anchor == "b":
        y = box_t + avail_h - total_h
    else:
        y = box_t
    for para in paragraphs_lines:
        align = para["align"]
        for line in para["lines"]:
            line_w = sum(a.get("width", 0.0) for a in line)
            if align == "center":
                x = box_l + (wrap_w - line_w) / 2.0
            elif align == "right":
                x = box_l + wrap_w - line_w
            else:
                x = box_l
            for a in line:
                font = a["font"]
                col = _rgba(a["color"], a["alpha"])
                if abs(a.get("spc_px", 0.0)) > 1e-6:
                    cx = x
                    for ch in a["text"]:
                        draw.text((cx, y), ch, font=font, fill=col)
                        cx += draw.textlength(ch, font=font) + a["spc_px"]
                else:
                    draw.text((x, y), a["text"], font=font, fill=col)
                if a.get("underline"):
                    uy = y + font.size * 1.02 if hasattr(font, "size") else y + a["size_pt"] * dpi / 72.0
                    draw.line([(x, uy), (x + draw.textlength(a["text"], font=font), uy)], fill=col,
                              width=max(1, int(round(font.size / 16.0))) if hasattr(font, "size") else 1)
                x += draw.textlength(a["text"], font=font) + a.get("spc_px", 0.0) * len(a["text"])
            y += para["line_h"]
        y += para["space_after"]
    layer.alpha_composite(overlay)


class ShapeArtist:
    """Renders and caches per-shape RGBA layers for a slide at a given output size."""

    def __init__(self, dpi: float, slide_w_px: int, slide_h_px: int):
        self.dpi = dpi
        self.W = slide_w_px
        self.H = slide_h_px
        self.pad = int(math.ceil(0.7 * dpi))
        self._cache: dict[tuple[Any, ...], tuple[Image.Image, int]] = {}

    def _style_key(self, style: dict[str, Any]) -> tuple[Any, ...]:
        po = style.get("para_overrides") or {}
        po_key = tuple(sorted((int(k), v.get("color"), bool(v.get("bold")), bool(v.get("underline")))
                              for k, v in po.items()))
        return (style.get("fill_override"), po_key, style.get("video_frame_key"))

    def layer(self, shape: dict[str, Any], style: dict[str, Any] | None = None) -> tuple[Image.Image, int]:
        style = style or {}
        key = (shape["id"], self._style_key(style))
        if key in self._cache:
            return self._cache[key]
        dpi, pad = self.dpi, self.pad
        wpx = max(1, int(round(shape["w"] * dpi)))
        hpx = max(1, int(round(shape["h"] * dpi)))
        Lw, Lh = wpx + 2 * pad, hpx + 2 * pad
        layer = Image.new("RGBA", (Lw, Lh), (0, 0, 0, 0))
        kind = shape["kind"]
        box = (pad, pad, pad + wpx, pad + hpx)
        if kind == "pic":
            img = shape.get("image")
            if img is not None:
                im2 = img.resize((wpx, hpx), Image.LANCZOS)
                layer.alpha_composite(im2, (pad, pad))
        elif kind == "cxn":
            self._draw_connector(layer, shape, pad)
        else:
            prst = shape.get("prst", "rect")
            # shadow & glow masks
            if (shape.get("shadow") or shape.get("glow")) and prst not in ("line",):
                outlined_only = shape.get("fill") is None and shape.get("line") is not None
                stroke_px = 1
                if shape.get("line"):
                    stroke_px = max(1, int(round(shape["line"].get("width_pt", 1.0) * dpi / 72.0)))
                mask = _shape_mask(shape, (Lw, Lh), (0, 0), (pad, pad, pad + wpx, pad + hpx),
                                   outlined_only=outlined_only, stroke_px=stroke_px)
                if shape.get("shadow"):
                    sh = shape["shadow"]
                    blur = max(0.5, sh["blur_pt"] * dpi / 72.0)
                    dist = sh["dist_pt"] * dpi / 72.0
                    ang = math.radians(sh["dir_deg"])
                    dx, dy = math.cos(ang) * dist, math.sin(ang) * dist
                    sm = ImageChops.offset(mask.filter(ImageFilter.GaussianBlur(blur)), int(round(dx)), int(round(dy)))
                    sm = sm.point(lambda v: int(v * sh["alpha"]))
                    sh_layer = Image.new("RGBA", (Lw, Lh), _rgb(sh["color"]) + (255,))
                    sh_layer.putalpha(sm)
                    layer.alpha_composite(sh_layer)
                if shape.get("glow"):
                    gl = shape["glow"]
                    rad = max(0.5, gl["rad_pt"] * dpi / 72.0)
                    gm = mask.filter(ImageFilter.GaussianBlur(rad * 0.55)).point(lambda v: int(v * gl["alpha"]))
                    gl_layer = Image.new("RGBA", (Lw, Lh), _rgb(gl["color"]) + (255,))
                    gl_layer.putalpha(gm)
                    layer.alpha_composite(gl_layer)
            # fill
            fo = style.get("fill_override")
            fill = shape.get("fill")
            if fo is not None:
                fill = {"type": "solid", "color": fo, "alpha": 1.0}
            self._draw_fill(layer, shape, box, fill, Lw, Lh)
            # line / outline
            self._draw_shape_line(layer, shape, box)
            # text
            _draw_text_layer(layer, shape, pad, pad, wpx, hpx, dpi, style.get("para_overrides") or {})
        self._cache[key] = (layer, pad)
        return layer, pad

    def _draw_fill(self, layer: Image.Image, shape: dict[str, Any], box: tuple[float, float, float, float],
                   fill: dict[str, Any] | None, Lw: int, Lh: int) -> None:
        if not fill:
            return
        prst = shape.get("prst", "rect")
        l, t, r, b = box
        if fill.get("type") == "solid":
            col = _rgba(fill["color"], fill.get("alpha", 1.0))
            d = ImageDraw.Draw(layer)
            if prst == "ellipse":
                d.ellipse([l, t, r, b], fill=col)
            elif prst == "roundRect":
                rad = _adj_frac(shape) * min(r - l, b - t)
                d.rounded_rectangle([l, t, r, b], radius=rad, fill=col)
            elif prst in ("rightArrow", "leftArrow", "upArrow", "downArrow"):
                d.polygon(_polygon_for_arrow(shape, l, t, r, b), fill=col)
            else:
                d.rectangle([l, t, r, b], fill=col)
        elif fill.get("type") == "grad":
            grad = _gradient_image((Lw, Lh), fill["stops"], fill.get("angle", 90.0))
            mask = _shape_mask(shape, (Lw, Lh), (0, 0), box)
            grad.putalpha(ImageChops.multiply(grad.getchannel("A"), mask))
            layer.alpha_composite(grad)

    def _draw_shape_line(self, layer: Image.Image, shape: dict[str, Any], box: tuple[float, float, float, float]) -> None:
        ln = shape.get("line")
        if not ln:
            return
        prst = shape.get("prst", "rect")
        l, t, r, b = box
        col = _rgba(ln["color"], ln.get("alpha", 1.0))
        w = max(1, int(round(ln["width_pt"] * self.dpi / 72.0)))
        d = ImageDraw.Draw(layer)
        if prst == "ellipse":
            d.ellipse([l, t, r, b], outline=col, width=w)
        elif prst == "roundRect":
            rad = _adj_frac(shape) * min(r - l, b - t)
            d.rounded_rectangle([l, t, r, b], radius=rad, outline=col, width=w)
        elif prst in ("rightArrow", "leftArrow", "upArrow", "downArrow"):
            pts = _polygon_for_arrow(shape, l, t, r, b)
            d.line(pts + [pts[0]], fill=col, width=w, joint="curve")
        else:
            d.rectangle([l, t, r, b], outline=col, width=w)

    def _draw_connector(self, layer: Image.Image, shape: dict[str, Any], pad: float) -> None:
        ln = shape.get("line")
        if not ln:
            return
        col = _rgba(ln["color"], ln.get("alpha", 1.0))
        w = max(1, int(round(ln["width_pt"] * self.dpi / 72.0)))
        x_off = shape["x"] * self.dpi
        y_off = shape["y"] * self.dpi
        x1 = shape["x1"] * self.dpi - x_off + pad
        y1 = shape["y1"] * self.dpi - y_off + pad
        x2 = shape["x2"] * self.dpi - x_off + pad
        y2 = shape["y2"] * self.dpi - y_off + pad
        d = ImageDraw.Draw(layer)
        # dashed approximation
        dash = ln.get("dash")
        if dash in ("dash", "lgDash", "sysDash", "sysDot"):
            length = math.hypot(x2 - x1, y2 - y1)
            if length > 1:
                seg = max(2.0, w * 3.5)
                gap = seg * 0.75
                n = int(length // (seg + gap)) + 1
                ux, uy = (x2 - x1) / length, (y2 - y1) / length
                for k in range(n):
                    a = k * (seg + gap)
                    b2 = min(length, a + seg)
                    if a >= length:
                        break
                    d.line([(x1 + ux * a, y1 + uy * a), (x1 + ux * b2, y1 + uy * b2)], fill=col, width=w)
        else:
            d.line([(x1, y1), (x2, y2)], fill=col, width=w)
        # arrowheads
        def _head(tip_x: float, tip_y: float, from_x: float, from_y: float) -> None:
            length = math.hypot(tip_x - from_x, tip_y - from_y)
            if length < 1e-3:
                return
            ux, uy = (tip_x - from_x) / length, (tip_y - from_y) / length
            size = max(6.0, w * 4.0)
            px, py = -uy, ux
            base_x, base_y = tip_x - ux * size, tip_y - uy * size
            d.polygon([(tip_x, tip_y), (base_x + px * size * 0.45, base_y + py * size * 0.45),
                       (base_x - px * size * 0.45, base_y - py * size * 0.45)], fill=col)
        if ln.get("arrow_end"):
            _head(x2, y2, x1, y1)
        if ln.get("arrow_start"):
            _head(x1, y1, x2, y2)


def _apply_clip(layer: Image.Image, shape: dict[str, Any], clip: dict[str, Any], pad: int, dpi: float) -> Image.Image:
    p = max(0.0, min(1.0, float(clip.get("p", 1.0))))
    if p >= 0.999:
        return layer
    if p <= 0.001:
        return Image.new("RGBA", layer.size, (0, 0, 0, 0))
    wpx = max(1, int(round(shape["w"] * dpi)))
    hpx = max(1, int(round(shape["h"] * dpi)))
    mask = Image.new("L", layer.size, 0)
    d = ImageDraw.Draw(mask)
    ctype = clip.get("type")
    entr = clip.get("entr", True)
    frac = p if entr else 1.0 - p
    if ctype == "wipe":
        direction = clip.get("dir", "down")
        if direction in ("right", "left"):
            if direction == "right":
                x0, x1 = pad, pad + wpx * frac
            else:
                x0, x1 = pad + wpx * (1.0 - frac), pad + wpx
            d.rectangle([x0, pad, x1, pad + hpx], fill=255)
        else:
            if direction == "down":
                y0, y1 = pad, pad + hpx * frac
            else:
                y0, y1 = pad + hpx * (1.0 - frac), pad + hpx
            d.rectangle([pad, y0, pad + wpx, y1], fill=255)
    elif ctype == "circle":
        f = p if entr else 1.0 - p
        rx, ry = wpx / 2.0 * f, hpx / 2.0 * f
        cx, cy = pad + wpx / 2.0, pad + hpx / 2.0
        d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=255)
    out = layer.copy()
    out.putalpha(ImageChops.multiply(out.getchannel("A"), mask))
    return out


def _paste_rgba(dst: Image.Image, src: Image.Image, left: float, top: float) -> None:
    x, y = int(round(left)), int(round(top))
    W, H = dst.size
    # clip to destination bounds
    x0, y0 = max(0, x), max(0, y)
    x1, y1 = min(W, x + src.width), min(H, y + src.height)
    if x1 <= x0 or y1 <= y0:
        return
    cropped = src.crop((x0 - x, y0 - y, x1 - x, y1 - y))
    dst.alpha_composite(cropped, (x0, y0))


# ---------------------------------------------------------------------------
# Audio helpers
# ---------------------------------------------------------------------------
def _decode_audio_bytes(data: bytes, suffix: str, sr: int = 44100) -> np.ndarray | None:
    """Decode WAV/MP3/video bytes into stereo float32 (n, 2) at ``sr``."""
    if not data:
        return None
    if suffix.lower() == ".wav" or data[:4] == b"RIFF":
        try:
            with wave.open(io.BytesIO(data), "rb") as w:
                ch = w.getnchannels()
                sw = w.getsampwidth()
                fr = w.getframerate()
                raw = w.readframes(w.getnframes())
            if sw == 2:
                a = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0
            elif sw == 1:
                a = (np.frombuffer(raw, dtype=np.uint8).astype(np.float32) - 128.0) / 128.0
            elif sw == 3:
                b = np.frombuffer(raw, dtype=np.uint8).reshape(-1, 3).astype(np.int32)
                v = b[:, 0] | (b[:, 1] << 8) | (b[:, 2] << 16)
                v = np.where(v >= 0x800000, v - 0x1000000, v)
                a = v.astype(np.float32) / 8388608.0
            else:
                return None
            if ch == 2:
                a = a.reshape(-1, 2)
            else:
                a = np.stack([a, a], axis=1)
            if fr != sr and len(a) > 0:
                n_new = int(round(len(a) * sr / fr))
                idx = np.linspace(0, len(a) - 1, n_new)
                a = np.stack([np.interp(idx, np.arange(len(a)), a[:, 0]),
                              np.interp(idx, np.arange(len(a)), a[:, 1])], axis=1).astype(np.float32)
            return a
        except Exception:
            pass
    # fallback: ffmpeg pipe decode
    try:
        r = subprocess.run([ffmpeg_exe(), "-v", "error", "-i", "pipe:0", "-vn", "-f", "f32le", "-ac", "2",
                            "-ar", str(sr), "pipe:1"], input=data, capture_output=True, timeout=60)
        if r.returncode == 0 and r.stdout:
            return np.frombuffer(r.stdout, dtype="<f4").reshape(-1, 2).copy()
    except Exception:
        pass
    return None


def _read_audio_from_part(z: zipfile.ZipFile, target: str, sr: int = 44100) -> np.ndarray | None:
    if target not in z.namelist():
        return None
    return _decode_audio_bytes(z.read(target), Path(target).suffix, sr=sr)


# ---------------------------------------------------------------------------
# Main renderer
# ---------------------------------------------------------------------------
class SoftwarePreviewRenderer:
    def __init__(self, pptx_path: str | os.PathLike, *, height: int = 480, fps: int = 24,
                 width: int | None = None, blueprint: dict[str, Any] | None = None):
        self.pptx_path = Path(pptx_path)
        self.fps = int(fps)
        self.height = int(height)
        if width is None:
            width = int(round(height * 16.0 / 9.0))
            width += width % 2
        self.width = int(width)
        if self.width % 2:
            self.width += 1
        self.dpi = self.width / SLIDE_W_IN
        self.W, self.H = self.width, self.height
        self.blueprint = blueprint or self._load_blueprint()
        self.z = zipfile.ZipFile(self.pptx_path)
        from .preview import slide_parts
        self.slide_parts = slide_parts(self.pptx_path)
        self.image_cache: dict[str, Image.Image] = {}
        self.models: list[SlideModel] = []
        self.plans: list[dict[str, Any]] = []
        self.slide_starts: list[float] = []
        self.artists: dict[int, ShapeArtist] = {}
        self._render_cache: dict[tuple[int, int], Image.Image] = {}
        self._build_slides()

    def _load_blueprint(self) -> dict[str, Any]:
        bp = self.pptx_path.with_suffix(".blueprint.json")
        if not bp.exists():
            raise PreviewRenderError(
                f"Software preview needs the sidecar blueprint: {bp} (build the deck with Deck.save first)")
        return json.loads(bp.read_text(encoding="utf-8"))

    def _build_slides(self) -> None:
        bp_slides = {int(s["slide"]): s for s in self.blueprint.get("slides", [])}
        cursor = 0.0
        for i, part in enumerate(self.slide_parts, start=1):
            model = parse_slide_model(self.z, part, i, self.image_cache)
            self.models.append(model)
            plan = bp_slides.get(i, {}).get("preview")
            if plan is None:
                # fall back to blueprint transition/notes with blank duration
                plan = {"slide_duration_ms": 3000.0, "effects": [], "media_events": [],
                        "has_auto_group": False, "has_interactions": False}
            plan = dict(plan)
            plan["duration_ms"] = float(plan.get("slide_duration_ms", 3000.0))
            self.plans.append(plan)
            self.slide_starts.append(cursor)
            cursor += plan["duration_ms"]
        self.total_ms = cursor
        self.artists = {i: ShapeArtist(self.dpi, self.W, self.H) for i in range(1, len(self.models) + 1)}

    # ------------------------------------------------------------- helpers
    def _media_part_for(self, slide_idx: int, shape_id: int) -> tuple[str | None, str | None]:
        model = self.models[slide_idx - 1]
        sh = model.by_id.get(shape_id)
        if sh is None:
            return None, None
        return sh.get("media_part"), Path(sh.get("media_part") or "").suffix

    def _slide_effects_by_shape(self, slide_idx: int) -> dict[int, list[dict[str, Any]]]:
        plan = self.plans[slide_idx - 1]
        out: dict[int, list[dict[str, Any]]] = {}
        for e in plan.get("effects", []):
            out.setdefault(int(e["target_id"]), []).append(e)
        for lst in out.values():
            lst.sort(key=lambda r: (float(r.get("preview_start_ms", 0.0)), float(r.get("preview_end_ms", 0.0))))
        return out

    def _bg_image(self, slide_idx: int) -> Image.Image:
        key = (slide_idx, -1)
        if key in self._render_cache:
            return self._render_cache[key]
        bg = self.models[slide_idx - 1].bg
        if bg and bg.get("type") == "grad":
            img = _gradient_image((self.W, self.H), bg["stops"], bg.get("angle", 135.0)).convert("RGB")
        elif bg and bg.get("type") == "solid":
            img = Image.new("RGB", (self.W, self.H), _rgb(bg["color"]))
            if bg.get("alpha", 1.0) < 0.999:
                black = Image.new("RGB", (self.W, self.H), (0, 0, 0))
                img = Image.blend(black, img, bg["alpha"])
        else:
            img = Image.new("RGB", (self.W, self.H), (255, 255, 255))
        self._render_cache[key] = img
        return img

    def _static_frame(self, slide_idx: int) -> Image.Image:
        key = (slide_idx, -2)
        if key in self._render_cache:
            return self._render_cache[key]
        frame = self._render_slide(slide_idx, 1e12, apply_video=False)
        self._render_cache[key] = frame
        return frame

    # --------------------------------------------------------- video frames
    def _video_frames_cache(self, slide_idx: int, event: dict[str, Any], shape: dict[str, Any]) -> list[np.ndarray] | None:
        key = (slide_idx, shape["id"], round(float(event.get("start_ms", 0.0)), 1), self.fps)
        if not hasattr(self, "_video_cache"):
            self._video_cache: dict[Any, list[np.ndarray] | None] = {}
        if key in self._video_cache:
            return self._video_cache[key]
        part = shape.get("media_part")
        frames = None
        if part and part in self.z.namelist():
            try:
                tmpdir = Path(tempfile.gettempdir()) / "kinetideck_cache" / "video"
                tmpdir.mkdir(parents=True, exist_ok=True)
                clip = tmpdir / f"{self.pptx_path.stem}_{slide_idx}_{shape['id']}_{Path(part).suffix}"
                clip.write_bytes(self.z.read(part))
                w = max(2, int(round(shape["w"] * self.dpi)))
                h = max(2, int(round(shape["h"] * self.dpi)))
                w -= w % 2; h -= h % 2
                dur_s = max(0.05, float(event.get("end_ms", 1000.0)) - float(event.get("start_ms", 0.0)))
                dur_s = min(dur_s / 1000.0, 30.0)
                r = subprocess.run([ffmpeg_exe(), "-v", "error", "-i", str(clip), "-t", f"{dur_s:.3f}",
                                    "-vf", f"fps={self.fps},scale={w}:{h}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                                   capture_output=True, timeout=120)
                if r.returncode == 0 and len(r.stdout) >= w * h * 3:
                    arr = np.frombuffer(r.stdout, dtype=np.uint8)
                    n = len(arr) // (w * h * 3)
                    frames = [arr[i * w * h * 3:(i + 1) * w * h * 3].reshape(h, w, 3) for i in range(n)]
            except Exception:
                frames = None
        self._video_cache[key] = frames
        return frames

    def _active_video_event(self, slide_idx: int, shape_id: int, t_ms: float) -> dict[str, Any] | None:
        for ev in self.plans[slide_idx - 1].get("media_events", []):
            if int(ev.get("shape_id", -1)) != shape_id or ev.get("kind") != "video":
                continue
            if ev.get("event") not in ("autoplay", "click"):
                continue
            if float(ev["start_ms"]) <= t_ms < float(ev["end_ms"]):
                return ev
        return None

    # ------------------------------------------------------- slide rendering
    def _render_slide(self, slide_idx: int, t_ms: float, *, apply_video: bool = True) -> Image.Image:
        model = self.models[slide_idx - 1]
        plan = self.plans[slide_idx - 1]
        artist = self.artists[slide_idx]
        eff_by_shape = self._slide_effects_by_shape(slide_idx)
        media_kind: dict[int, dict[str, Any]] = {}
        for m in self.blueprint.get("slides", [])[slide_idx - 1].get("media", []) if slide_idx - 1 < len(self.blueprint.get("slides", [])) else []:
            media_kind[int(m["shape_id"])] = m
        frame = self._bg_image(slide_idx).copy().convert("RGBA")
        for shape in model.shapes:
            sid = shape["id"]
            mid = media_kind.get(sid)
            # audio shapes
            if shape["kind"] == "pic" and (shape.get("raw_media") == "audio" or (mid and mid.get("kind") == "audio")):
                # autoplay/transparent and sfx audio are invisible; click-to-play audio draws its speaker icon
                if mid and not mid.get("autoplay") and mid.get("link") is None:
                    pass  # draw poster icon
                else:
                    continue
            effects = eff_by_shape.get(sid, [])
            state = _effect_state(shape, effects, t_ms, self.W, self.H, self.dpi)
            if not state["visible"] or state["opacity"] <= 0.003:
                continue
            # video replacement during an active playback event
            layer_override = None
            if shape["kind"] == "pic" and (shape.get("raw_media") == "video" or (mid and mid.get("kind") == "video")) and apply_video:
                ev = self._active_video_event(slide_idx, sid, t_ms)
                if ev is not None:
                    frames = self._video_frames_cache(slide_idx, ev, shape)
                    if frames:
                        idx = int(round((t_ms - float(ev["start_ms"])) / 1000.0 * self.fps))
                        if ev.get("loop") and idx >= len(frames):
                            idx = idx % len(frames)
                        idx = max(0, min(len(frames) - 1, idx))
                        video_img = Image.fromarray(frames[idx], "RGB").convert("RGBA")
                        pad = artist.pad
                        Lw = video_img.width + 2 * pad
                        Lh = video_img.height + 2 * pad
                        layer_override = (Image.new("RGBA", (Lw, Lh), (0, 0, 0, 0)), pad)
                        layer_override[0].alpha_composite(video_img, (pad, pad))
            if layer_override is not None:
                layer, pad = layer_override
            else:
                layer, pad = artist.layer(shape, {"fill_override": state.get("fill_override"),
                                                  "para_overrides": state.get("para_overrides") or {}})
            if state["clip"]:
                layer = _apply_clip(layer, shape, state["clip"], pad, self.dpi)
            # transforms around shape center
            wpx = shape["w"] * self.dpi
            hpx = shape["h"] * self.dpi
            cx = (shape["x"] + shape["w"] / 2.0) * self.dpi + state["dx"]
            cy = (shape["y"] + shape["h"] / 2.0) * self.dpi + state["dy"]
            scale = max(0.0001, float(state["scale"]))
            rot = float(state["rot"])
            if abs(scale - 1.0) > 1e-3:
                nw = max(1, int(round(layer.width * scale)))
                nh = max(1, int(round(layer.height * scale)))
                layer = layer.resize((nw, nh), Image.LANCZOS)
            if abs(rot) > 0.05:
                layer = layer.rotate(-rot, resample=Image.BICUBIC, expand=True)
            if state["opacity"] < 0.999:
                a = layer.getchannel("A").point(lambda v: int(v * state["opacity"]))
                layer = layer.copy()
                layer.putalpha(a)
            _paste_rgba(frame, layer, cx - layer.width / 2.0, cy - layer.height / 2.0)
        return frame.convert("RGB")

    # ------------------------------------------------------------- timeline
    def _frame_at(self, index: int) -> Image.Image:
        t_ms = index * 1000.0 / self.fps
        # clamp to total
        total = self.total_ms
        if t_ms >= total:
            t_ms = max(0.0, total - 1.0)
        # locate slide
        si = 0
        for i, st in enumerate(self.slide_starts):
            if st <= t_ms:
                si = i
            else:
                break
        local = t_ms - self.slide_starts[si]
        cur = self._render_slide(si + 1, local)
        tr = (self.blueprint["slides"][si].get("transition") or {}) if si < len(self.blueprint.get("slides", [])) else {}
        dur_tr = float(tr.get("duration_ms", 0) or 0)
        name = str(tr.get("name", "") or "").lower()
        if si > 0 and dur_tr > 0 and name not in ("cut", "") and local < dur_tr:
            prev = self._static_frame(si)  # previous slide index is si (1-based)
            p = max(0.0, min(1.0, local / dur_tr))
            if name in ("push", "cover", "wipe"):
                # approximate directional transitions with an eased crossfade
                return Image.blend(prev, cur, p)
            else:
                return Image.blend(prev, cur, p)
        return cur

    # --------------------------------------------------------------- audio
    def build_audio(self, sr: int = 44100) -> np.ndarray | None:
        n_frames = int(math.ceil(self.total_ms / 1000.0 * self.fps))
        total_s = n_frames / self.fps if n_frames > 0 else self.total_ms / 1000.0
        total_samples = int(round(total_s * sr)) + 16
        buf = np.zeros((total_samples, 2), dtype=np.float64)
        any_audio = False
        for si, model in enumerate(self.models, start=1):
            plan = self.plans[si - 1]
            slide_start_ms = self.slide_starts[si - 1]
            for ev in plan.get("media_events", []):
                start_ms = slide_start_ms + float(ev["start_ms"])
                pos = int(round(max(0.0, start_ms) / 1000.0 * sr))
                if pos >= total_samples:
                    continue
                vol = float(ev.get("volume", 1.0))
                if ev.get("kind") == "audio":
                    part, _ = self._media_part_for(si, int(ev["shape_id"]))
                    if not part:
                        continue
                    data = _read_audio_from_bytes_safe(self.z, part, sr)
                    if data is None:
                        continue
                    any_audio = True
                    gain = vol
                else:
                    if vol <= 1e-4:
                        continue
                    part, _ = self._media_part_for(si, int(ev["shape_id"]))
                    if not part or part not in self.z.namelist():
                        continue
                    # decode audio track from embedded video via temp file
                    tmpdir = Path(tempfile.gettempdir()) / "kinetideck_cache" / "video"
                    tmpdir.mkdir(parents=True, exist_ok=True)
                    clip = tmpdir / f"{self.pptx_path.stem}_{si}_{ev['shape_id']}{Path(part).suffix}"
                    if not clip.exists():
                        clip.write_bytes(self.z.read(part))
                    try:
                        r = subprocess.run([ffmpeg_exe(), "-v", "error", "-i", str(clip), "-vn", "-f", "f32le",
                                            "-ac", "2", "-ar", str(sr), "pipe:1"], capture_output=True, timeout=120)
                        data = np.frombuffer(r.stdout, dtype="<f4").reshape(-1, 2).copy() if r.returncode == 0 and r.stdout else None
                    except Exception:
                        data = None
                    if data is None:
                        continue
                    any_audio = True
                    gain = vol
                seg = data * gain
                if ev.get("loop"):
                    end_limit = total_samples - pos
                    if end_limit > 0 and len(seg) > 0:
                        reps = int(math.ceil(end_limit / len(seg)))
                        seg = np.tile(seg, (reps, 1))[:end_limit]
                end = min(total_samples, pos + len(seg))
                if end > pos:
                    buf[pos:end] += seg[:end - pos]
        if not any_audio:
            return None
        peak = float(np.max(np.abs(buf))) if buf.size else 0.0
        if peak > 0.99:
            buf *= 0.99 / peak
        return buf.astype(np.float32)

    # --------------------------------------------------------------- export
    def render_mp4(self, out_mp4: str | os.PathLike, *, crf: int = 21, preset: str = "veryfast",
                   progress: Any = None) -> dict[str, Any]:
        out_mp4 = Path(out_mp4)
        out_mp4.parent.mkdir(parents=True, exist_ok=True)
        n_frames = max(1, int(math.ceil(self.total_ms / 1000.0 * self.fps)))
        audio = self.build_audio()
        tmp_wav = None
        cmd = [ffmpeg_exe(), "-y", "-hide_banner", "-loglevel", "error",
               "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{self.W}x{self.H}", "-r", str(self.fps), "-i", "-"]
        if audio is not None:
            tmpdir = Path(tempfile.gettempdir()) / "kinetideck_cache"
            tmpdir.mkdir(parents=True, exist_ok=True)
            tmp_wav = tmpdir / f"preview_audio_{os.getpid()}.wav"
            # ensure exact duration N/fps
            want = int(round(n_frames / self.fps * 44100))
            if len(audio) < want:
                audio = np.vstack([audio, np.zeros((want - len(audio), 2), dtype=np.float32)])
            else:
                audio = audio[:want]
            pcm = (np.clip(audio, -1.0, 1.0) * 32767.0).astype("<i2")
            with wave.open(str(tmp_wav), "wb") as w:
                w.setnchannels(2); w.setsampwidth(2); w.setframerate(44100); w.writeframes(pcm.tobytes())
            cmd += ["-i", str(tmp_wav), "-c:v", "libx264", "-preset", preset, "-crf", str(crf),
                    "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-shortest",
                    "-movflags", "+faststart", str(out_mp4)]
        else:
            cmd += ["-an", "-c:v", "libx264", "-preset", preset, "-crf", str(crf), "-pix_fmt", "yuv420p",
                    "-movflags", "+faststart", str(out_mp4)]
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
        assert proc.stdin is not None
        try:
            for i in range(n_frames):
                img = self._frame_at(i)
                b = img.resize((self.W, self.H), Image.BILINEAR) if img.size != (self.W, self.H) else img
                proc.stdin.write(b.tobytes())
                if progress and (i % max(1, self.fps) == 0):
                    progress(i, n_frames)
            proc.stdin.close()
        except BrokenPipeError:
            pass
        err = proc.stderr.read().decode("utf-8", "replace") if proc.stderr else ""
        code = proc.wait()
        if tmp_wav is not None:
            try:
                tmp_wav.unlink()
            except Exception:
                pass
        if code != 0:
            raise PreviewRenderError(f"ffmpeg encode failed ({code}): {err[-600:]}")
        return {"ok": True, "out": str(out_mp4), "renderer": "software",
                "duration_ms": round(n_frames / self.fps * 1000.0, 1),
                "width": self.W, "height": self.H, "fps": self.fps,
                "frames": n_frames, "has_audio": audio is not None,
                "slides": [{"slide": i + 1, "start_ms": round(self.slide_starts[i], 1),
                            "duration_ms": round(self.plans[i]["duration_ms"], 1)}
                           for i in range(len(self.models))]}


def _read_audio_from_bytes_safe(z: zipfile.ZipFile, target: str, sr: int) -> np.ndarray | None:
    try:
        if target not in z.namelist():
            return None
        return _decode_audio_bytes(z.read(target), Path(target).suffix, sr=sr)
    except Exception:
        return None


def render_preview_software(pptx_path: str | os.PathLike, out_mp4: str | os.PathLike, *,
                            height: int = 480, fps: int = 24, width: int | None = None,
                            crf: int = 21, progress: Any = None) -> dict[str, Any]:
    """Render a KinetiDeck deck (needs sidecar blueprint) to MP4 without PowerPoint."""
    r = SoftwarePreviewRenderer(pptx_path, height=height, fps=fps, width=width)
    res = r.render_mp4(out_mp4, crf=crf, progress=progress)
    return res
