"""QA + preview automation for KinetiDeck decks.

Capabilities
------------
* :func:`structural_check` - static OOXML validation (no PowerPoint needed)
* :func:`validate_pptx` - structural + real PowerPoint load + timeline counts
* :func:`export_video` - "press Play and record it" via PowerPoint CreateVideo
* :func:`storyboard` - contact sheets + motion/audio telemetry from the export
* :func:`timeline_report` - human/machine-readable animation timeline
* :func:`doctor` - environment diagnostics (ffmpeg, pywin32, PowerPoint)

The COM helpers run PowerPoint invisible (WithWindow=False) and only quit
PowerPoint when it was not already running with user presentations.  Close
your own open presentations before running heavy preview exports.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
import time
import wave
import zipfile
from pathlib import Path
from typing import Any, Iterable
from xml.sax.saxutils import escape

import numpy as np
from lxml import etree
from PIL import Image, ImageDraw

from .constants import A_NS, NS, P_NS, R_NS, VALID_ATTR_NAMES
from .media import ffmpeg_exe

PKG_REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
P = f"{{{P_NS}}}"
A = f"{{{A_NS}}}"
R = f"{{{R_NS}}}"
MC = f"{{{NS['mc']}}}"
PKG = f"{{{PKG_REL_NS}}}"

# dead-path attrNames (accepted by parser but silently dropped at playback)
_DEAD_ATTRS = {"fill.opacity", "stroke.opacity", "stroke.weight", "line.weight"}


# ---------------------------------------------------------------------------
# Package helpers
# ---------------------------------------------------------------------------
def slide_parts(pptx_path: str | os.PathLike) -> list[str]:
    """Return slide part names (``ppt/slides/slideN.xml``) in presentation order."""
    with zipfile.ZipFile(pptx_path) as z:
        names = set(z.namelist())
        pres = etree.fromstring(z.read("ppt/presentation.xml"))
        rels = etree.fromstring(z.read("ppt/_rels/presentation.xml.rels"))
        rel_map = {r.get("Id"): r.get("Target") for r in rels}
        out: list[str] = []
        for sld in pres.iter(P + "sldId"):
            rid = sld.get(R + "id")
            target = rel_map.get(rid, "")
            target = target.replace("\\", "/")
            if not target.startswith("slides/"):
                target = "slides/" + Path(target).name
            part = "ppt/" + target
            if part in names:
                out.append(part)
        if not out:
            out = sorted(n for n in names if re.fullmatch(r"ppt/slides/slide\d+\.xml", n))
        return out


def _rels_for(part: str) -> str:
    p = Path(part)
    return str(p.parent / "_rels" / (p.name + ".rels")).replace("\\", "/")


def _part_rels(z: zipfile.ZipFile, slide_part: str) -> dict[str, dict[str, str]]:
    rp = _rels_for(slide_part)
    if rp not in z.namelist():
        return {}
    root = etree.fromstring(z.read(rp))
    return {r.get("Id"): {"type": r.get("Type", ""), "target": r.get("Target", "")} for r in root}


# ---------------------------------------------------------------------------
# Structural validation
# ---------------------------------------------------------------------------
def structural_check(pptx_path: str | os.PathLike) -> dict[str, Any]:
    """Static checks on the OOXML package (no PowerPoint required)."""
    pptx_path = Path(pptx_path)
    errors: list[str] = []
    warnings: list[str] = []
    slides: list[dict[str, Any]] = []
    if not pptx_path.exists():
        return {"ok": False, "errors": [f"File not found: {pptx_path}"], "warnings": [], "slides": []}
    try:
        z = zipfile.ZipFile(pptx_path)
        bad = z.testzip()
        if bad:
            errors.append(f"Corrupt zip member: {bad}")
        ct = z.read("[Content_Types].xml").decode("utf-8", "replace")
        slide_part_list = slide_parts(pptx_path)
        for idx, sp in enumerate(slide_part_list, start=1):
            try:
                xml = z.read(sp)
                root = etree.fromstring(xml)
            except Exception as ex:
                errors.append(f"slide {idx} ({sp}): XML parse error: {ex}")
                continue
            ids: set[str] = set()
            for cnv in root.iter(P + "cNvPr"):
                i = cnv.get("id")
                if i in ids:
                    errors.append(f"slide {idx}: duplicate shape id {i}")
                ids.add(i or "")
            sld_errors_before = len(errors)
            # timing checks
            timings = list(root.iter(P + "timing"))
            timing_info = {"present": bool(timings), "effects": 0, "click_groups": 0, "triggers": 0}
            for tm in timings:
                ctn_ids: list[str] = []
                for c in tm.iter(P + "cTn"):
                    cid = c.get("id")
                    if cid is None:
                        errors.append(f"slide {idx}: cTn missing id")
                    elif cid in ctn_ids:
                        errors.append(f"slide {idx}: duplicate timing cTn id {cid}")
                    ctn_ids.append(cid or "")
                for tgt in tm.iter(P + "spTgt"):
                    sid = tgt.get("spid")
                    if sid not in ids:
                        errors.append(f"slide {idx}: timing targets missing shape id {sid}")
                for bld in tm.iter(P + "bldP"):
                    if bld.get("spid") not in ids:
                        errors.append(f"slide {idx}: bldP references missing shape id {bld.get('spid')}")
                for an in tm.iter(P + "attrName"):
                    val = (an.text or "").strip()
                    if val in _DEAD_ATTRS:
                        errors.append(f"slide {idx}: dead-path attrName {val!r} will be silently dropped by PowerPoint")
                    elif val and val not in VALID_ATTR_NAMES:
                        warnings.append(f"slide {idx}: unusual attrName {val!r}")
                for ae in tm.iter(P + "animEffect"):
                    if ae.get("filter") == "image":
                        # needs a paired p:set on style.opacity within the same cTn child list
                        parent = ae.getparent()
                        sib = parent.findall(P + "set") if parent is not None else []
                        if not any("style.opacity" in etree.tostring(s, encoding="unicode") for s in sib):
                            errors.append(f"slide {idx}: animEffect filter='image' without paired style.opacity p:set")
                for par in tm.iter(P + "par"):
                    c = par.find(P + "cTn")
                    if c is None:
                        continue
                    if c.get("nodeType") in ("clickEffect", "withEffect", "afterEffect") and (
                            c.get("presetClass") or c.get("presetID")):
                        timing_info["effects"] += 1
                timing_info["click_groups"] = sum(1 for c in tm.iter(P + "cTn") if c.get("nodeType") == "mainSeq")
                timing_info["triggers"] = sum(1 for c in tm.iter(P + "cTn") if c.get("nodeType") == "interactiveSeq")
            # check filter vocabulary (unknown filter strings are silently ignored by PPT)
            for ae in root.iter(P + "animEffect"):
                f = ae.get("filter")
                if f and f != "image":
                    from .constants import FILTER_PRESETS
                    if f not in FILTER_PRESETS:
                        errors.append(f"slide {idx}: unknown animEffect filter {f!r} (silently ignored)")
            # media reference checks
            rels = _part_rels(z, sp)
            media = []
            for af in root.iter(A + "audioFile"):
                media.append("audio")
            for vf in root.iter(A + "videoFile"):
                media.append("video")
            for rid, rel in rels.items():
                if rel["type"].endswith("/audio") or rel["type"].endswith("/video") or rel["type"].endswith("/media"):
                    target = rel["target"].replace("../", "ppt/")
                    if target not in z.namelist():
                        errors.append(f"slide {idx}: media relationship {rid} target missing: {target}")
            slides.append({"index": idx, "part": sp, "shapes": len(ids), "timing": timing_info,
                           "has_transition": bool(list(root.iter(P + "transition")))})
        # content types vs media parts
        for n in z.namelist():
            if n.startswith("ppt/media/") and not n.endswith("/"):
                ext = Path(n).suffix.lstrip(".").lower()
                if f'Extension="{ext}"' not in ct and f'PartName="/{n}"' not in ct:
                    warnings.append(f"media part {n} missing from [Content_Types].xml")
    except Exception as ex:
        errors.append(f"Package read error: {ex}")
    return {"ok": not errors, "errors": errors, "warnings": warnings, "slides": slides}


# ---------------------------------------------------------------------------
# Parsing timing XML for summaries
# ---------------------------------------------------------------------------
def _int(v: Any, default: int = 0) -> int:
    try:
        return int(v)
    except Exception:
        return default


def _effect_label(preset_class: str | None, preset_id: str | None, filt: str | None) -> str:
    if filt:
        return f"filter:{filt}"
    table = {("entr", "1"): "appear", ("exit", "1"): "disappear", ("entr", "2"): "fly", ("entr", "23"): "zoom",
             ("entr", "10"): "fade", ("emph", "8"): "spin", ("emph", "6"): "grow/shrink", ("emph", "9"): "transparency",
             ("emph", "19"): "fill_color", ("emph", "3"): "text_color", ("emph", "15"): "bold", ("emph", "18"): "underline",
             ("emph", "35"): "blink", ("emph", "27"): "color_pulse", ("entr", "0"): "custom", ("path", None): "motion_path"}
    if preset_class == "path":
        return "motion_path"
    if preset_class == "mediacall":
        return "media_play"
    return table.get((preset_class or "", preset_id or ""), f"{preset_class}:{preset_id}")


def inspect_slide_xml(xml: bytes | str) -> dict[str, Any]:
    """Summarise transition, timing tree and media of a slide XML string."""
    if isinstance(xml, bytes):
        xml = xml.decode("utf-8")
    root = etree.fromstring(xml.encode("utf-8"))
    out: dict[str, Any] = {"transition": None, "groups": [], "triggers": [], "media": []}
    tr = next(root.iter(P + "transition"), None)
    if tr is not None:
        kind = "cut"
        for ch in tr:
            tag = etree.QName(ch).localname
            if tag not in ("sndAc",):
                kind = tag
        out["transition"] = {"kind": kind, "advTm": tr.get("advTm"),
                             "dur": tr.get("{http://schemas.microsoft.com/office/powerpoint/2010/main}dur")}
    timing = next(root.iter(P + "timing"), None)
    if timing is not None:
        for seq in timing.iter(P + "seq"):
            ctn = seq.find(P + "cTn")
            if ctn is None:
                continue
            ntype = ctn.get("nodeType")
            if ntype == "mainSeq":
                def parse_group(gpar: etree._Element, auto: bool) -> dict:
                    effects = []
                    gctn = gpar.find(P + "cTn")
                    for blk in gctn.findall(f"{P}childTnLst/{P}par"):
                        bctn = blk.find(P + "cTn")
                        bdelay = _int(bctn.find(f"{P}stCondLst/{P}cond").get("delay")) if bctn.find(f"{P}stCondLst/{P}cond") is not None else 0
                        for epar in bctn.findall(f"{P}childTnLst/{P}par"):
                            ectn = epar.find(P + "cTn")
                            if ectn is None:
                                continue
                            preset_class = ectn.get("presetClass")
                            preset_id = ectn.get("presetID")
                            node_type = ectn.get("nodeType")
                            if not (preset_class or node_type or ectn.find(f".//{P}cmd") is not None):
                                continue
                            cond = ectn.find(f"{P}stCondLst/{P}cond")
                            edelay = _int(cond.get("delay")) if cond is not None else 0
                            spids = [s.get("spid") for s in ectn.iter(P + "spTgt")]
                            af = next(ectn.iter(P + "animEffect"), None)
                            filt = af.get("filter") if af is not None else None
                            effects.append({
                                "node": node_type, "class": preset_class, "preset": preset_id,
                                "label": _effect_label(preset_class, preset_id, filt),
                                "filter": filt, "spid": spids[0] if spids else None,
                                "block_offset_ms": bdelay, "delay_ms": edelay,
                                "start_ms": bdelay + edelay,
                            })
                    return {"effects": effects}

                for child in ctn.findall(f"{P}childTnLst/{P}par"):
                    gctn = child.find(P + "cTn")
                    cond = gctn.find(f"{P}stCondLst/{P}cond")
                    auto = cond is not None and cond.get("delay") == "0"
                    out["groups"].append(parse_group(child, auto))
            elif ntype == "interactiveSeq":
                eff = 0
                trig_spid = None
                cond = ctn.find(f"{P}stCondLst/{P}cond")
                if cond is not None:
                    sp = cond.find(f".//{P}spTgt")
                    trig_spid = sp.get("spid") if sp is not None else None
                for epar in seq.iter(P + "par"):
                    ectn = epar.find(P + "cTn")
                    if ectn is not None and ectn.get("nodeType") in ("clickEffect", "withEffect", "afterEffect") and (
                            ectn.get("presetClass") or ectn.get("presetID")):
                        eff += 1
                out["triggers"].append({"trigger_spid": trig_spid, "effects": eff})
        for tag in ("audio", "video"):
            for node in timing.iter(P + tag):
                sp = node.find(f".//{P}spTgt")
                out["media"].append({"kind": tag, "spid": sp.get("spid") if sp is not None else None})
    return out


def blueprint_path(pptx_path: str | os.PathLike) -> Path:
    return Path(pptx_path).with_suffix(".blueprint.json")


def timeline_report(pptx_path: str | os.PathLike) -> dict[str, Any]:
    """Timeline summary for a deck: uses the build blueprint when available, else parses XML."""
    pptx_path = Path(pptx_path)
    with zipfile.ZipFile(pptx_path) as z:
        parts = slide_parts(pptx_path)
        slides = []
        for i, part in enumerate(parts, start=1):
            info = inspect_slide_xml(z.read(part))
            info["slide"] = i
            slides.append(info)
    bp = blueprint_path(pptx_path)
    blueprint = None
    if bp.exists():
        try:
            blueprint = json.loads(bp.read_text(encoding="utf-8"))
        except Exception:
            blueprint = None
    return {"pptx": str(pptx_path), "slide_count": len(parts), "slides": slides, "blueprint": blueprint}


def format_timeline_report(report: dict[str, Any]) -> str:
    lines = [f"Deck: {report['pptx']}  ({report['slide_count']} slides)"]
    bp = report.get("blueprint")
    bp_slides = {s["slide"]: s for s in bp["slides"]} if bp else {}
    for s in report["slides"]:
        tr = s["transition"]
        tr_txt = f"transition={tr['kind']}" + (f" dur={tr['dur']}ms" if tr and tr.get("dur") else "") + (f" auto={tr['advTm']}ms" if tr and tr.get("advTm") else "") if tr else "no transition"
        lines.append(f"\nSlide {s['slide']} — {tr_txt}")
        if s["groups"]:
            for gi, g in enumerate(s["groups"], start=1):
                auto = "auto" if g else "click"
                parts = []
                for e in g["effects"]:
                    parts.append(f"spid={e['spid']}:{e['label']}(+{e['start_ms']}ms)")
                lines.append(f"  step {gi} [{'auto-start' if any(x.get('node') == 'clickEffect' for x in g['effects']) and gi == 1 and (bp_slides.get(s['slide'], {}).get('timeline', {}) or {}).get('auto') else 'click'}]: " + ", ".join(parts))
        for t in s["triggers"]:
            lines.append(f"  trigger: on click shape spid={t['trigger_spid']} → {t['effects']} effect(s)")
        for m in s["media"]:
            lines.append(f"  media: {m['kind']} spid={m['spid']}")
        bs = bp_slides.get(s["slide"])
        if bs and bs.get("preview"):
            pv_plan = bs["preview"]
            lines.append(f"  preview plan: duration={pv_plan.get('slide_duration_ms')}ms "
                         f"(software preview auto-runs triggers/click media; effects={len(pv_plan.get('effects', []))}, "
                         f"media_events={len(pv_plan.get('media_events', []))})")
        if bs and bs.get("timeline", {}).get("schedule"):
            tl = bs["timeline"]
            lines.append(f"  timeline: auto={tl.get('auto')} total={tl.get('total_ms')}ms clicks={tl.get('click_count')}")
            for r in tl["schedule"]:
                lab = f" [{r['label']}]" if r.get("label") else ""
                lines.append(f"    {r['start_ms']:7.0f}–{r['end_ms']:<7.0f} {r['target']:>16}  {r['effect']}{lab}  ({r['mode']}, trigger={r['trigger']})")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# COM helpers
# ---------------------------------------------------------------------------
def _com_app():
    import win32com.client as wc
    return wc.gencache.EnsureDispatch("PowerPoint.Application")


def _open_pres(app: Any, pptx_path: Path):
    return app.Presentations.Open(str(pptx_path.resolve()), ReadOnly=True, Untitled=False, WithWindow=False)


def _close_pres(app: Any, pres: Any, quit_app: bool) -> None:
    try:
        if pres is not None:
            pres.Close()
    except Exception:
        pass
    if quit_app:
        try:
            app.Quit()
        except Exception:
            pass


# ---------------------------------------------------------------------------
# PowerPoint validation (loads the deck for real)
# ---------------------------------------------------------------------------
def has_software_blueprint(pptx_path: str | os.PathLike) -> bool:
    """True when the sidecar blueprint contains the preview plan needed by the software renderer."""
    bp = blueprint_path(pptx_path)
    if not bp.exists():
        return False
    try:
        data = json.loads(bp.read_text(encoding="utf-8"))
        slides = data.get("slides") or []
        return bool(slides) and all("preview" in s for s in slides)
    except Exception:
        return False


def _com_import_error() -> str | None:
    """Return None if PowerPoint COM is available on this machine, else a reason string."""
    if os.environ.get("KD_DISABLE_COM") == "1":
        return "disabled via KD_DISABLE_COM=1"
    try:
        import pythoncom  # noqa: F401
        import win32com.client  # noqa: F401
        return None
    except Exception as ex:
        return f"{type(ex).__name__}: {ex}"


def validate_pptx(pptx_path: str | os.PathLike, use_com: Any = True) -> dict[str, Any]:
    """Structural validation + optional real PowerPoint load check + timeline counts.

    PowerPoint COM is optional: when pywin32 or PowerPoint is not available
    the structural result stands and ``powerpoint`` reports ``available=False``.
    Pass ``use_com="strict"`` to treat COM problems as validation failures.
    """
    pptx_path = Path(pptx_path)
    res = structural_check(pptx_path)
    strict = use_com == "strict"
    res["powerpoint"] = {"available": False, "ok": True, "skipped": True}
    if not (res["ok"] and use_com):
        return res
    reason = _com_import_error()
    if reason is not None:
        res["powerpoint"] = {"available": False, "ok": True, "skipped": True, "reason": reason}
        if strict:
            res["ok"] = False
            res["errors"].append(f"PowerPoint COM unavailable: {reason}")
        return res
    import pythoncom
    pythoncom.CoInitialize()
    app = None
    pres = None
    quit_app = False
    try:
        try:
            app = _com_app()
        except Exception as ex:
            msg = f"PowerPoint COM unavailable: {ex}"
            if strict:
                res["ok"] = False
                res["errors"].append(msg)
            res["powerpoint"] = {"available": False, "ok": True, "skipped": True, "reason": msg}
            return res
        initial = int(app.Presentations.Count)
        quit_app = initial == 0
        pres = _open_pres(app, pptx_path)
        ppt_slides = []
        for i in range(1, int(pres.Slides.Count) + 1):
            s = pres.Slides(i)
            tl = s.TimeLine
            try:
                main_n = int(tl.MainSequence.Count)
            except Exception:
                main_n = None
            try:
                inter_n = int(tl.InteractiveSequences.Count)
            except Exception:
                inter_n = None
            ppt_slides.append({"slide": i, "shapes": int(s.Shapes.Count), "main_effects": main_n,
                               "interactive_sequences": inter_n})
        res["powerpoint"] = {"available": True, "ok": True, "version": str(app.Version), "slides": ppt_slides}
    except Exception as ex:
        res["ok"] = False
        res["errors"].append(f"PowerPoint failed to open deck cleanly: {ex}")
        res["powerpoint"] = {"available": True, "ok": False, "error": str(ex)}
    finally:
        _close_pres(app, pres, quit_app)
        pythoncom.CoUninitialize()
    return res


# ---------------------------------------------------------------------------
# Video export via PowerPoint CreateVideo
# ---------------------------------------------------------------------------
def _run_ps_not_needed() -> None:  # pragma: no cover - documentation stub
    pass


def _export_video_powerpoint(pptx_path: Path, out_mp4: Path, *, height: int, fps: int, quality: int,
                             default_slide_duration: float, use_timings: bool, timeout: float) -> dict[str, Any]:
    """Export through PowerPoint ``CreateVideo`` (real PowerPoint playback renderer)."""
    import pythoncom
    pythoncom.CoInitialize()
    app = None
    pres = None
    quit_app = False
    t0 = time.time()
    try:
        app = _com_app()
        quit_app = int(app.Presentations.Count) == 0
        pres = _open_pres(app, pptx_path)
        pres.CreateVideo(str(out_mp4), bool(use_timings), float(default_slide_duration),
                         int(height), int(fps), int(quality))
        st = 0
        while time.time() - t0 < timeout:
            try:
                st = int(pres.CreateVideoStatus)
            except Exception:
                st = 0
            if st in (3, 4):
                break
            time.sleep(0.25)
        if st != 3:
            raise RuntimeError(f"PowerPoint CreateVideo did not finish (status={st}, out exists={out_mp4.exists()})")
        if not out_mp4.exists() or out_mp4.stat().st_size == 0:
            raise RuntimeError("PowerPoint reported success but produced no video file")
        return {"ok": True, "out": str(out_mp4), "renderer": "powerpoint",
                "elapsed_s": round(time.time() - t0, 2), "size_bytes": out_mp4.stat().st_size}
    finally:
        _close_pres(app, pres, quit_app)
        pythoncom.CoUninitialize()


def export_video(pptx_path: str | os.PathLike, out_mp4: str | os.PathLike, *, renderer: str = "auto",
                 height: int = 720, fps: int = 30, quality: int = 85, default_slide_duration: float = 5.0,
                 use_timings: bool = True, timeout: float = 900.0, progress: Any = None) -> dict[str, Any]:
    """Export a playback preview MP4.

    renderer:
      ``auto``       - software renderer when a KinetiDeck blueprint exists (cross-platform,
                       exact timing, auto-runs triggers, muxes audio), else PowerPoint COM
      ``software``   - force the Pillow/NumPy + ffmpeg renderer (needs ``.blueprint.json``)
      ``powerpoint`` / ``com`` - force real PowerPoint ``CreateVideo``
    """
    pptx_path = Path(pptx_path).resolve()
    out_mp4 = Path(out_mp4).resolve()
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    if out_mp4.exists():
        out_mp4.unlink()
    struct = structural_check(pptx_path)
    if not struct["ok"]:
        raise RuntimeError("Deck failed structural check: " + "; ".join(struct["errors"]))
    r = str(renderer or "auto").lower()
    if r == "auto":
        if has_software_blueprint(pptx_path):
            r = "software"
        elif _com_import_error() is None:
            r = "powerpoint"
        else:
            raise RuntimeError("No preview renderer available: build the deck with Deck.save to get a "
                               "software-renderer blueprint, or install PowerPoint COM.")
    if r == "software":
        from .render import render_preview_software
        t0 = time.time()
        res = render_preview_software(pptx_path, out_mp4, height=int(height), fps=int(fps), progress=progress)
        res["elapsed_s"] = round(time.time() - t0, 2)
        res["size_bytes"] = out_mp4.stat().st_size if out_mp4.exists() else 0
        if not out_mp4.exists() or out_mp4.stat().st_size == 0:
            raise RuntimeError("Software renderer produced no video file")
        return res
    if r in ("powerpoint", "com"):
        return _export_video_powerpoint(pptx_path, out_mp4, height=height, fps=fps, quality=quality,
                                        default_slide_duration=default_slide_duration,
                                        use_timings=use_timings, timeout=timeout)
    raise ValueError(f"Unknown renderer {renderer!r}; use auto, software or powerpoint")


def export_slides_png(pptx_path: str | os.PathLike, out_dir: str | os.PathLike, *, width: int = 1280,
                      slide_indices: Iterable[int] | None = None) -> list[str]:
    """Export static slide images via PowerPoint Slide.Export (PNG)."""
    import pythoncom
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    pptx_path = Path(pptx_path).resolve()
    pythoncom.CoInitialize()
    app = None
    pres = None
    quit_app = False
    try:
        app = _com_app()
        quit_app = int(app.Presentations.Count) == 0
        pres = _open_pres(app, pptx_path)
        indices = list(slide_indices) if slide_indices is not None else list(range(1, int(pres.Slides.Count) + 1))
        files = []
        for i in indices:
            p = out_dir / f"slide_{i:02d}.png"
            pres.Slides(i).Export(str(p.resolve()), "PNG", int(width), int(width * 9 / 16))
            files.append(str(p))
        return files
    finally:
        _close_pres(app, pres, quit_app)
        pythoncom.CoUninitialize()


# ---------------------------------------------------------------------------
# Video introspection / frame decoding
# ---------------------------------------------------------------------------
def video_info(mp4_path: str | os.PathLike) -> dict[str, Any]:
    r = subprocess.run([ffmpeg_exe(), "-hide_banner", "-i", str(mp4_path)], capture_output=True, text=True)
    err = r.stderr
    info: dict[str, Any] = {"duration_s": None, "video": None, "audio": None, "has_audio": False}
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", err)
    if m:
        info["duration_s"] = round(int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3)), 3)
    vm = re.search(r"Stream #0:\d+.*?Video: (\w+).*?(\d{2,5})x(\d{2,5}).*?(\d+(?:\.\d+)?) fps", err)
    if vm:
        info["video"] = {"codec": vm.group(1), "width": int(vm.group(2)), "height": int(vm.group(3)),
                         "fps": float(vm.group(4))}
    if re.search(r"Stream #0:\d+.*?Audio:", err):
        am = re.search(r"Audio: (\w+).*?(\d+) Hz,\s*(\w+)", err)
        info["has_audio"] = True
        info["audio"] = {"codec": am.group(1) if am else "unknown", "rate": int(am.group(2)) if am else None,
                         "channels": am.group(3) if am else None}
    return info


def decode_frames(mp4_path: str | os.PathLike, *, sample_fps: float = 2.0, width: int = 640) -> np.ndarray:
    """Decode sampled frames as uint8 array (n, h, w, 3)."""
    w = int(width) - (int(width) % 2)
    h = int(round(w * 9 / 16))
    h -= h % 2
    cmd = [ffmpeg_exe(), "-v", "error", "-i", str(mp4_path), "-vf", f"fps={sample_fps},scale={w}:{h}",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    r = subprocess.run(cmd, capture_output=True)
    if r.returncode != 0 or not r.stdout:
        raise RuntimeError(f"ffmpeg frame decode failed: {r.stderr.decode('utf-8', 'replace')[-400:]}")
    return np.frombuffer(r.stdout, dtype=np.uint8).reshape(-1, h, w, 3)


def frame_at(mp4_path: str | os.PathLike, t: float, width: int = 640) -> np.ndarray:
    """Decode a single frame at time ``t`` seconds."""
    w = int(width) - (int(width) % 2)
    h = int(round(w * 9 / 16)); h -= h % 2
    cmd = [ffmpeg_exe(), "-v", "error", "-ss", f"{max(0.0, t):.3f}", "-i", str(mp4_path), "-frames:v", "1",
           "-vf", f"scale={w}:{h}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    r = subprocess.run(cmd, capture_output=True)
    if r.returncode != 0 or len(r.stdout) < w * h * 3:
        raise RuntimeError(f"ffmpeg could not extract frame at t={t}")
    return np.frombuffer(r.stdout[:w * h * 3], dtype=np.uint8).reshape(h, w, 3)


def analyze_motion(frames: np.ndarray, sample_fps: float) -> dict[str, Any]:
    """Frame-difference motion curve + scene cuts + active windows."""
    n = len(frames)
    if n == 0:
        return {"samples": [], "scene_cuts": [], "active_windows": [], "peak_times": []}
    f = frames.astype(np.int16)
    diffs = [0.0] + [round(float(np.abs(f[i] - f[i - 1]).mean()), 3) for i in range(1, n)]
    samples = [{"t": round(i / sample_fps, 2), "motion": diffs[i]} for i in range(n)]
    vals = np.array(diffs[1:]) if n > 1 else np.array([0.0])
    med = float(np.median(vals)) if len(vals) else 0.0
    peak = float(np.percentile(vals, 95)) if len(vals) else 0.0
    scene_thresh = max(10.0, med * 6 + 4)
    scene_cuts = [round(i / sample_fps, 2) for i in range(1, n) if diffs[i] > scene_thresh]
    active_thresh = max(0.35, med * 1.5 + 0.15)
    windows: list[list[float]] = []
    start = None
    for i, d in enumerate(diffs):
        if d > active_thresh and start is None:
            start = i / sample_fps
        elif d <= active_thresh and start is not None:
            windows.append([round(start, 2), round(i / sample_fps, 2)])
            start = None
    if start is not None:
        windows.append([round(start, 2), round(n / sample_fps, 2)])
    # merge windows closer than 0.4s
    merged: list[list[float]] = []
    for w0, w1 in windows:
        if merged and w0 - merged[-1][1] < 0.4:
            merged[-1][1] = w1
        else:
            merged.append([w0, w1])
    top_idx = sorted(range(1, n), key=lambda i: diffs[i], reverse=True)[:6]
    peaks = sorted([{"t": round(i / sample_fps, 2), "motion": diffs[i]} for i in top_idx], key=lambda x: x["t"])
    return {"samples": samples, "scene_cuts": scene_cuts, "active_windows": merged, "peak_times": peaks,
            "median_motion": round(med, 3), "p95_motion": round(peak, 3)}


def analyze_audio(mp4_path: str | os.PathLike, *, window_ms: int = 100, sr: int = 16000) -> dict[str, Any] | None:
    """Decode the exported video's audio track and report active (non-silent) windows."""
    info = video_info(mp4_path)
    if not info.get("has_audio"):
        return None
    cmd = [ffmpeg_exe(), "-v", "error", "-i", str(mp4_path), "-vn", "-ac", "1", "-ar", str(sr), "-f", "s16le", "-"]
    r = subprocess.run(cmd, capture_output=True)
    if r.returncode != 0 or not r.stdout:
        return None
    a = np.frombuffer(r.stdout, dtype="<i2").astype(np.float64) / 32768.0
    step = int(sr * window_ms / 1000)
    nwin = len(a) // step
    if nwin == 0:
        return {"active_windows": [], "peak_rms": 0.0, "duration_s": 0.0}
    rms = np.sqrt(np.mean(a[:nwin * step].reshape(nwin, step) ** 2, axis=1))
    thr = max(0.01, float(rms.max()) * 0.05)
    active = rms > thr
    windows = []
    start = None
    for i, on in enumerate(active):
        t = i * window_ms / 1000.0
        if on and start is None:
            start = t
        elif not on and start is not None:
            windows.append([round(start, 2), round(t, 2)])
            start = None
    if start is not None:
        windows.append([round(start, 2), round(nwin * window_ms / 1000.0, 2)])
    merged: list[list[float]] = []
    for w0, w1 in windows:
        if merged and w0 - merged[-1][1] < 0.25:
            merged[-1][1] = w1
        else:
            merged.append([w0, w1])
    return {"active_windows": merged, "peak_rms": round(float(rms.max()), 4),
            "duration_s": round(len(a) / sr, 3)}


# ---------------------------------------------------------------------------
# Storyboard: watch the playback like a reviewer
# ---------------------------------------------------------------------------
def _sheet(frames: np.ndarray, sample_fps: float, out_png: Path, *, cols: int = 4,
           tile_w: int = 426, tile_h: int = 240, start_index: int = 0) -> None:
    n = len(frames)
    rows = (n + cols - 1) // cols
    sheet = Image.new("RGB", (cols * tile_w, rows * tile_h), (10, 10, 16))
    d = ImageDraw.Draw(sheet)
    for i in range(n):
        im = Image.fromarray(frames[i]).resize((tile_w, tile_h), Image.LANCZOS)
        x, y = (i % cols) * tile_w, (i // cols) * tile_h
        sheet.paste(im, (x, y))
        label = f"t={ (start_index + i) / sample_fps:.2f}s"
        d.rectangle([x + 4, y + 4, x + 78, y + 20], fill=(0, 0, 0))
        d.text((x + 8, y + 6), label, fill=(255, 255, 255))
    sheet.save(out_png)


def storyboard(pptx_path: str | os.PathLike, out_dir: str | os.PathLike, *, height: int = 480,
               fps: int = 30, sample_fps: float = 2.0, max_sheet_frames: int = 24,
               quality: int = 85, default_slide_duration: float = 5.0,
               video_path: str | os.PathLike | None = None, timeout: float = 900.0,
               renderer: str = "auto") -> dict[str, Any]:
    """Render (or reuse) the preview video, then build contact sheets + telemetry."""
    pptx_path = Path(pptx_path)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    export_res: dict[str, Any] | None = None
    if video_path:
        video = Path(video_path)
    else:
        video = out_dir / "preview.mp4"
        export_res = export_video(pptx_path, video, renderer=renderer, height=height, fps=fps,
                                  quality=quality, default_slide_duration=default_slide_duration,
                                  timeout=timeout)
    info = video_info(video)
    frames = decode_frames(video, sample_fps=sample_fps, width=640)
    motion = analyze_motion(frames, sample_fps)
    audio = analyze_audio(video)
    # contact sheets: prefer all frames if <= max, else evenly select
    n = len(frames)
    if n > max_sheet_frames:
        idx = np.linspace(0, n - 1, max_sheet_frames).round().astype(int)
        sheet_frames = frames[idx]
        # store original indices only for labels via frame timing approximation
        times = idx / sample_fps
    else:
        sheet_frames = frames
        times = np.arange(n) / sample_fps
    sheets: list[str] = []
    per_sheet = 12
    for si in range(0, len(sheet_frames), per_sheet):
        chunk = sheet_frames[si:si + per_sheet]
        chunk_times = times[si:si + per_sheet]
        cols = 3
        rows = (len(chunk) + cols - 1) // cols
        tile_w, tile_h = 480, 270
        sheet = Image.new("RGB", (cols * tile_w, rows * tile_h), (10, 10, 16))
        d = ImageDraw.Draw(sheet)
        for j in range(len(chunk)):
            im = Image.fromarray(chunk[j]).resize((tile_w, tile_h), Image.LANCZOS)
            x, y = (j % cols) * tile_w, (j // cols) * tile_h
            sheet.paste(im, (x, y))
            lbl = f"t={chunk_times[j]:.2f}s"
            d.rectangle([x + 5, y + 5, x + 88, y + 23], fill=(0, 0, 0))
            d.text((x + 9, y + 8), lbl, fill=(255, 255, 255))
        p = out_dir / f"storyboard_{len(sheets) + 1:02d}.png"
        sheet.save(p)
        sheets.append(str(p))
    report = {
        "pptx": str(pptx_path),
        "video": str(video),
        "video_info": info,
        "export": ({k: v for k, v in export_res.items() if k not in ("out",)} if export_res else None),
        "renderer": (export_res or {}).get("renderer", "reused-video"),
        "motion": {k: motion[k] for k in ("active_windows", "scene_cuts", "peak_times", "median_motion", "p95_motion")},
        "motion_samples": motion["samples"],
        "audio": audio,
        "contact_sheets": sheets,
        "sample_fps": sample_fps,
    }
    (out_dir / "motion_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


# ---------------------------------------------------------------------------
# Doctor
# ---------------------------------------------------------------------------
def doctor() -> dict[str, Any]:
    out: dict[str, Any] = {"ok": True, "checks": {}}
    checks = out["checks"]
    try:
        import pptx
        checks["python-pptx"] = pptx.__version__
    except Exception as ex:
        checks["python-pptx"] = f"MISSING: {ex}"; out["ok"] = False
    try:
        import PIL
        checks["Pillow"] = PIL.__version__
    except Exception as ex:
        checks["Pillow"] = f"MISSING: {ex}"; out["ok"] = False
    try:
        import numpy
        checks["numpy"] = numpy.__version__
    except Exception as ex:
        checks["numpy"] = f"MISSING: {ex}"; out["ok"] = False
    try:
        ff = ffmpeg_exe()
        r = subprocess.run([ff, "-version"], capture_output=True, text=True, timeout=20)
        checks["ffmpeg"] = {"path": ff, "version": r.stdout.splitlines()[0] if r.stdout else "unknown"}
    except Exception as ex:
        checks["ffmpeg"] = f"MISSING: {ex}"; out["ok"] = False
    try:
        if os.environ.get("KD_DISABLE_COM") == "1":
            raise RuntimeError("disabled via KD_DISABLE_COM=1")
        import win32com.client  # noqa: F401
        import pythoncom
        pythoncom.CoInitialize()
        app = None
        try:
            app = _com_app()
            checks["powerpoint"] = {"available": True, "ok": True, "version": str(app.Version),
                                    "note": "optional: real-engine validation/export"}
        finally:
            if app is not None:
                try:
                    if int(app.Presentations.Count) == 0:
                        app.Quit()
                except Exception:
                    pass
            pythoncom.CoUninitialize()
    except Exception as ex:
        # PowerPoint COM is optional; software preview/validation works without it.
        checks["powerpoint"] = {"available": False, "ok": True, "note": "optional (software preview renderer active)",
                                "reason": str(ex)}
    return out
