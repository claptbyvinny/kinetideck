"""Asset pipeline for the 1960s-newspaper Vietnam War deck (examples/04_vietnam.py).

* newsprint / black-edition paper backgrounds
* 34 authentic archival photographs (Wikimedia Commons, PD / CC0 / CC BY) graded to
  warm duotone and masked as postage stamps, torn clippings, arches, circles, ovals
* a cutout Republic F-105D Thunderchief (from a USAF photo) for the hero fly-by
* grunge ink stamps and a paper-ink contrail ribbon

Every photograph is an original archival image; nothing is AI-generated.
"""
from __future__ import annotations

import json
import math
import os
import random
import sys
from pathlib import Path
from typing import Any, Sequence

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageChops

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "out"
ASSETS = OUT / "vietnam_assets"
RAW = ROOT / "examples" / "assets" / "vietnam" / "raw"
DATA = ROOT / "examples" / "assets" / "vietnam"
PHOTOS = ASSETS / "photos"
STAMPS = ASSETS / "stamps"

# ---------------------------------------------------------------------------
# Palette (newsprint, ink, muted spot colours)
# ---------------------------------------------------------------------------
PAPER = "#EDE6D8"
PAPER_L = "#F7F2E7"
PAPER_D = "#DFD7C6"
INK = "#161514"
INK2 = "#2D2A25"
GRAY = "#625C52"
RULE = "#B8AE9C"
RED = "#9B3D30"
OLIVE = "#4E5647"
WHITE = "#FBF8F0"
COAL = "#0D0D0C"

F_SERIF = "Georgia"
F_MAST = "Bookman Old Style"
F_COND = "Arial Narrow"
F_MONO = "Courier New"

FONT_FILES = {
    "book": ["BOOKOSB.TTF", "bookosb.ttf"],
    "book_r": ["BOOKOS.TTF", "bookos.ttf"],
    "georgia_b": ["georgiab.ttf"],
    "georgia": ["georgia.ttf"],
    "georgia_i": ["georgiai.ttf"],
    "cond_b": ["ARIALNB.TTF", "arialnb.ttf"],
    "cond": ["ARIALN.TTF", "arialn.ttf"],
    "cour_b": ["courbd.ttf"],
    "cour": ["cour.ttf"],
}


def _font(kind: str, px: int) -> ImageFont.FreeTypeFont:
    win = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
    for cand in FONT_FILES[kind]:
        for base in (win, Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "Windows" / "Fonts"):
            p = base / cand
            if p.exists():
                try:
                    return ImageFont.truetype(str(p), px)
                except Exception:
                    pass
    return ImageFont.load_default()


# ---------------------------------------------------------------------------
# Photo specs
# ---------------------------------------------------------------------------
def _P(raw: str, size: tuple[int, int], style: str, focal: tuple[float, float] = (0.5, 0.5), zoom: float = 1.03,
       *, tilt: float = 0.0, contrast: float = 1.10, brightness: float = 1.0, gamma: float = 1.0,
       border: int | None = None, tone: str = "warm") -> dict[str, Any]:
    return dict(raw=raw, size=size, style=style, focal=focal, zoom=zoom, tilt=tilt, contrast=contrast,
                brightness=brightness, gamma=gamma, border=border, tone=tone)


PHOTO_SPECS: dict[str, dict[str, Any]] = {
    "hero_bombing": _P("hero_bombing", (1000, 760), "torn", (0.50, 0.48), 1.03, tilt=-1.2, contrast=1.12),
    "dienbienphu": _P("dienbienphu", (900, 640), "stamp", (0.50, 0.50), 1.03, tilt=-2.0, contrast=1.10),
    "hochiminh": _P("hochiminh", (620, 620), "circle", (0.50, 0.37), 1.02, contrast=1.08, gamma=0.98),
    "geneva": _P("geneva", (820, 610), "torn", (0.50, 0.50), 1.05, tilt=1.4, contrast=1.10),
    "diem": _P("diem", (540, 660), "oval", (0.50, 0.35), 1.0, contrast=1.08),
    "tonkin_boats": _P("tonkin_boats", (980, 560), "torn", (0.50, 0.52), 1.45, tilt=-1.0, contrast=1.14),
    "lbj_tonkin": _P("lbj_tonkin", (760, 760), "arch", (0.50, 0.44), 1.0, contrast=1.10),
    "f105_bombs": _P("f105_bombs", (1080, 720), "torn", (0.50, 0.46), 1.02, tilt=1.0, contrast=1.10),
    "ia_drang_huey": _P("ia_drang_huey", (900, 620), "stamp", (0.50, 0.50), 1.03, tilt=1.6, contrast=1.10),
    "intruders": _P("intruders", (1100, 680), "arch", (0.50, 0.50), 1.02, contrast=1.12),
    "skyhawks_bridge": _P("skyhawks_bridge", (660, 660), "circle", (0.50, 0.50), 1.04, contrast=1.10),
    "f105_sa2": _P("f105_sa2", (560, 430), "stamp", (0.50, 0.50), 1.08, tilt=2.6, contrast=1.16),
    "marine_danang": _P("marine_danang", (740, 1040), "arch", (0.50, 0.34), 1.0, contrast=1.10),
    "hueys_insert": _P("hueys_insert", (1000, 620), "torn", (0.50, 0.50), 1.03, tilt=-1.2, contrast=1.10),
    "nurse_child": _P("nurse_child", (580, 540), "oval", (0.50, 0.48), 1.04, contrast=1.08),
    "giap_ho": _P("giap_ho", (680, 760), "arch", (0.50, 0.34), 1.0, contrast=1.10),
    "nlf_troops": _P("nlf_troops", (940, 690), "torn", (0.50, 0.50), 1.02, tilt=1.0, contrast=1.12),
    "trail_supplies": _P("trail_supplies", (540, 720), "stamp", (0.50, 0.46), 1.05, tilt=-1.8, contrast=1.12),
    "arvn_saigon_tet": _P("arvn_saigon_tet", (1050, 760), "arch", (0.50, 0.50), 1.02, contrast=1.12),
    "saigon_smoke": _P("saigon_smoke", (520, 710), "stamp", (0.50, 0.44), 1.02, tilt=2.0, contrast=1.12),
    "khesanh_lapes": _P("khesanh_lapes", (900, 600), "torn", (0.50, 0.54), 1.05, tilt=-1.0, contrast=1.12),
    "pentagon_march": _P("pentagon_march", (640, 820), "stamp", (0.50, 0.45), 1.0, tilt=-1.2, contrast=1.10),
    "flower_power": _P("flower_power", (680, 680), "stamp", (0.50, 0.50), 1.05, tilt=1.8, contrast=1.10),
    "dnc_1968": _P("dnc_1968", (820, 560), "torn", (0.50, 0.50), 1.04, tilt=1.2, contrast=1.10),
    "nixon_cambodia": _P("nixon_cambodia", (1060, 720), "arch", (0.50, 0.45), 1.02, contrast=1.10),
    "nixon_portrait": _P("nixon_portrait", (560, 560), "circle", (0.50, 0.36), 1.0, contrast=1.10),
    "nixon_soldier": _P("nixon_soldier", (540, 740), "stamp", (0.50, 0.42), 1.04, tilt=1.5, contrast=1.10),
    "paris_signing": _P("paris_signing", (820, 580), "torn", (0.50, 0.50), 1.03, tilt=-1.0, contrast=1.10),
    "c130_burning": _P("c130_burning", (1050, 760), "arch", (0.50, 0.50), 1.02, contrast=1.12),
    "refugees_carrier": _P("refugees_carrier", (660, 560), "stamp", (0.50, 0.46), 1.02, tilt=2.0, contrast=1.10),
    "hue_wounded": _P("hue_wounded", (980, 660), "torn", (0.50, 0.50), 1.03, tilt=-1.0, contrast=1.10),
    "ranchhand": _P("ranchhand", (620, 620), "circle", (0.50, 0.50), 1.03, contrast=1.14),
    "memorial_veteran": _P("memorial_veteran", (660, 880), "arch", (0.50, 0.50), 1.04, contrast=1.10),
    "memorial_reflection": _P("memorial_reflection", (900, 620), "stamp", (0.50, 0.50), 1.03, tilt=1.0, contrast=1.10),
}

CREDITS: dict[str, dict[str, str]] = {}


def load_credits() -> None:
    global CREDITS
    if CREDITS:
        return
    p = DATA / "credits.json"
    if p.exists():
        CREDITS = json.loads(p.read_text(encoding="utf-8"))


def credit_note(slugs: Sequence[str]) -> str:
    load_credits()
    lines = ["Archival photographs — Wikimedia Commons (cropped, converted to duotone and framed for this deck):"]
    for s in slugs:
        c = CREDITS.get(s)
        if not c:
            continue
        lines.append(f"- {c['title']} — {c['artist'] or 'Unknown author'} — {c['license']} — {c['page']} (public domain unless noted; CC images credited on slide 14)")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Grading & mask helpers
# ---------------------------------------------------------------------------
def _cover_crop(im: Image.Image, W: int, H: int, focal: tuple[float, float], zoom: float) -> Image.Image:
    iw, ih = im.size
    aspect = W / H
    if iw / ih > aspect:
        bh = ih
        bw = int(round(ih * aspect))
    else:
        bw = iw
        bh = int(round(iw / aspect))
    cw, ch = max(1, int(round(bw / zoom))), max(1, int(round(bh / zoom)))
    fx, fy = int(round(focal[0] * iw)), int(round(focal[1] * ih))
    l = max(0, min(iw - cw, fx - cw // 2))
    t = max(0, min(ih - ch, fy - ch // 2))
    return im.crop((l, t, l + cw, t + ch)).resize((W, H), Image.LANCZOS)


def _duotone(im: Image.Image, *, contrast: float = 1.10, brightness: float = 1.0, gamma: float = 1.0,
             grain: float = 4.8, vignette: float = 0.10, hi: tuple[int, int, int] = (244, 238, 226),
             sh: tuple[int, int, int] = (20, 19, 17)) -> Image.Image:
    W, H = im.size
    a = np.asarray(im.convert("RGB")).astype(np.float32) / 255.0
    lum = a @ np.array([0.299, 0.587, 0.114], np.float32)
    lo, hi_p = np.percentile(lum, 1.0), np.percentile(lum, 99.0)
    lum = np.clip((lum - lo) / max(1e-4, hi_p - lo), 0.0, 1.0)
    lum = np.clip((lum - 0.5) * contrast + 0.5, 0.0, 1.0)
    lum = np.clip(lum * brightness, 0.0, 1.0) ** gamma
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    nx, ny = (xx / max(1, W - 1) - 0.5) * 2, (yy / max(1, H - 1) - 0.5) * 2
    lum = np.clip(lum * (1.0 - vignette * (nx * nx + ny * ny)), 0.0, 1.0)
    h = np.array(hi, np.float32)
    s = np.array(sh, np.float32)
    rgb = s[None, None, :] + (h - s)[None, None, :] * lum[..., None]
    rng = np.random.default_rng(abs(hash((W, H, round(float(lum.mean()), 4)))) % 100000)
    noise = rng.normal(0, grain, (H, W, 1)).astype(np.float32)
    # sparse ink flecks, like halftone paper dust
    specks = (rng.random((H, W)) < 0.0018).astype(np.float32)[..., None] * rng.uniform(-28, 28, (H, W, 1))
    rgb = np.clip(rgb + noise + specks, 0, 255).astype(np.uint8)
    return Image.fromarray(rgb, "RGB")


def _shadow(mask: Image.Image, blur: float, offset: tuple[int, int], alpha: int) -> Image.Image:
    W, H = mask.size
    base = Image.new("L", (W, H), 0)
    base.paste(mask, offset)
    base = base.filter(ImageFilter.GaussianBlur(blur))
    sh = Image.new("RGBA", (W, H), (16, 14, 12, 255))
    sh.putalpha(base.point(lambda v: int(v * alpha / 255)))
    return sh


def _rot(img: Image.Image, tilt: float) -> Image.Image:
    if abs(tilt) < 0.05:
        return img
    return img.rotate(tilt, resample=Image.BICUBIC, expand=True)


def _frame_stamp(im: Image.Image, W: int, H: int, tilt: float, border: int = 22, backing: str = PAPER_L) -> Image.Image:
    PADX, PADY = 28, 26
    OW, OH = W + 2 * border + 2 * PADX, H + 2 * border + 2 * PADY
    m = Image.new("L", (OW, OH), 0)
    d = ImageDraw.Draw(m)
    x0, y0, x1, y1 = PADX, PADY, OW - PADX, OH - PADY
    d.rectangle([x0, y0, x1, y1], fill=255)
    # perforation punches along all edges
    step = 24
    r = 6.8
    for x in range(x0 + step // 2, x1, step):
        for y in (y0, y1):
            d.ellipse([x - r, y - r, x + r, y + r], fill=0)
    for y in range(y0 + step // 2, y1, step):
        for x in (x0, x1):
            d.ellipse([x - r, y - r, x + r, y + r], fill=0)
    out = Image.new("RGBA", (OW, OH), (0, 0, 0, 0))
    out = Image.alpha_composite(out, _shadow(m, 9, (6, 7), 105))
    backing_im = Image.new("RGBA", (OW, OH), (*_rgb(backing), 255))
    backing_im.putalpha(m)
    out = Image.alpha_composite(out, backing_im)
    # inner image
    ix, iy = PADX + border, PADY + border
    paper = Image.new("RGBA", (OW, OH), (0, 0, 0, 0))
    paper.paste(im, (ix, iy))
    d2 = ImageDraw.Draw(paper)
    d2.rectangle([ix - 1, iy - 1, ix + W, iy + H], outline=(22, 21, 20, 210), width=2)
    out = Image.alpha_composite(out, paper)
    return _rot(out, tilt)


def _deckle_mask(W: int, H: int, seed: int, amp: float = 7.0, step: int = 16) -> Image.Image:
    rng = random.Random(seed)
    pts: list[tuple[float, float]] = []
    # top
    x = 0.0
    while x < W:
        pts.append((x, rng.uniform(-amp, amp) + amp * 0.55))
        x += step * rng.uniform(0.75, 1.3)
    for y in np.arange(0, H, step * rng.uniform(0.8, 1.25)):
        pts.append((W - amp * 0.55 + rng.uniform(-amp, amp), float(y)))
    for x in np.arange(W, 0, -step * rng.uniform(0.75, 1.3)):
        pts.append((float(x), H - amp * 0.55 + rng.uniform(-amp, amp)))
    for y in np.arange(H, 0, -step * rng.uniform(0.8, 1.25)):
        pts.append((amp * 0.55 + rng.uniform(-amp, amp), float(y)))
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).polygon(pts, fill=255)
    return mask.filter(ImageFilter.GaussianBlur(0.55))


def _frame_torn(im: Image.Image, W: int, H: int, tilt: float, seed: int, backing: str = PAPER_L) -> Image.Image:
    M = 12
    W2, H2 = W + 2 * M, H + 2 * M
    mask = _deckle_mask(W2, H2, seed, amp=6.5, step=15)
    back = mask.filter(ImageFilter.MaxFilter(9))
    pad = 22
    OW, OH = W2 + 2 * pad, H2 + 2 * pad
    full = Image.new("L", (OW, OH), 0)
    full.paste(back, (pad, pad))
    out = Image.new("RGBA", (OW, OH), (0, 0, 0, 0))
    out = Image.alpha_composite(out, _shadow(full, 7.5, (5, 6), 95))
    bk = Image.new("RGBA", (OW, OH), (*_rgb(backing), 255)); bk.putalpha(full)
    out = Image.alpha_composite(out, bk)
    layer = Image.new("RGBA", (OW, OH), (0, 0, 0, 0))
    layer.paste(im, (pad + M, pad + M))
    mfull = Image.new("L", (OW, OH), 0); mfull.paste(mask, (pad + M, pad + M))
    layer.putalpha(mfull)
    out = Image.alpha_composite(out, layer)
    return _rot(out, tilt)


def _arch_mask(W: int, H: int) -> Image.Image:
    m = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(m)
    r = W // 2
    d.ellipse([0, 0, W - 1, 2 * r - 1], fill=255)
    d.rectangle([0, r, W - 1, H - 1], fill=255)
    return m


def _frame_arch(im: Image.Image, W: int, H: int, tilt: float, border: int = 11, backing: str = PAPER_L) -> Image.Image:
    pad = 18
    OW, OH = W + 2 * border + 2 * pad, H + 2 * border + 2 * pad
    outer = Image.new("L", (OW, OH), 0)
    outer.paste(_arch_mask(W + 2 * border, H + 2 * border), (pad, pad))
    out = Image.new("RGBA", (OW, OH), (0, 0, 0, 0))
    out = Image.alpha_composite(out, _shadow(outer, 8.5, (6, 7), 100))
    bk = Image.new("RGBA", (OW, OH), (*_rgb(backing), 255)); bk.putalpha(outer)
    out = Image.alpha_composite(out, bk)
    inner = Image.new("RGBA", (OW, OH), (0, 0, 0, 0))
    inner.paste(im, (pad + border, pad + border))
    imask = Image.new("L", (OW, OH), 0)
    imask.paste(_arch_mask(W, H), (pad + border, pad + border))
    inner.putalpha(imask)
    out = Image.alpha_composite(out, inner)
    d = ImageDraw.Draw(out)
    ox, oy = pad + border, pad + border
    d.arc([ox, oy, ox + W - 1, oy + 2 * (W // 2) - 1], 180, 360, fill=(22, 21, 20, 205), width=2)
    d.line([(ox, oy + W // 2), (ox, oy + H - 1)], fill=(22, 21, 20, 205), width=2)
    d.line([(ox + W - 1, oy + W // 2), (ox + W - 1, oy + H - 1)], fill=(22, 21, 20, 205), width=2)
    d.line([(ox, oy + H - 1), (ox + W - 1, oy + H - 1)], fill=(22, 21, 20, 205), width=2)
    return _rot(out, tilt)


def _frame_oval(im: Image.Image, W: int, H: int, tilt: float, border: int = 11, backing: str = PAPER_L) -> Image.Image:
    pad = 18
    OW, OH = W + 2 * border + 2 * pad, H + 2 * border + 2 * pad
    outer = Image.new("L", (OW, OH), 0)
    ImageDraw.Draw(outer).ellipse([pad, pad, OW - pad - 1, OH - pad - 1], fill=255)
    out = Image.new("RGBA", (OW, OH), (0, 0, 0, 0))
    out = Image.alpha_composite(out, _shadow(outer, 8.5, (6, 7), 100))
    bk = Image.new("RGBA", (OW, OH), (*_rgb(backing), 255)); bk.putalpha(outer)
    out = Image.alpha_composite(out, bk)
    inner = Image.new("RGBA", (OW, OH), (0, 0, 0, 0))
    inner.paste(im, (pad + border, pad + border))
    imask = Image.new("L", (OW, OH), 0)
    ImageDraw.Draw(imask).ellipse([pad + border, pad + border, pad + border + W - 1, pad + border + H - 1], fill=255)
    inner.putalpha(imask)
    out = Image.alpha_composite(out, inner)
    d = ImageDraw.Draw(out)
    d.ellipse([pad + border, pad + border, pad + border + W - 1, pad + border + H - 1], outline=(22, 21, 20, 205), width=2)
    return _rot(out, tilt)


def _rgb(hexstr: str) -> tuple[int, int, int]:
    h = hexstr.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def _color(hexstr: str) -> tuple[int, int, int]:
    return _rgb(hexstr)


def make_photo_asset(name: str, spec: dict[str, Any], out_png: Path) -> None:
    W, H = spec["size"]
    raw = Image.open(RAW / f"{spec['raw']}.jpg").convert("RGB")
    im = _cover_crop(raw, W, H, spec["focal"], spec["zoom"])
    im = _duotone(im, contrast=spec["contrast"], brightness=spec["brightness"], gamma=spec["gamma"])
    style = spec["style"]
    tilt = spec["tilt"]
    seed = sum(ord(c) for c in name)
    border = spec["border"]
    if style == "stamp":
        out = _frame_stamp(im, W, H, tilt, border=border or 22)
    elif style == "torn":
        out = _frame_torn(im, W, H, tilt, seed)
    elif style == "arch":
        out = _frame_arch(im, W, H, tilt, border=border or 11)
    elif style == "circle":
        out = _frame_oval(im, W, H, tilt, border=border or 12)
    elif style == "oval":
        out = _frame_oval(im, W, H, tilt, border=border or 12)
    else:
        out = _frame_stamp(im, W, H, tilt, border=border or 22)
    out.save(out_png, optimize=True)


# ---------------------------------------------------------------------------
# Jet cutout (from the original USAF F-105D photo)
# ---------------------------------------------------------------------------
def make_jet_cutout(out_png: Path, W_crop: tuple[int, int, int, int] = (1100, 608, 1860, 940)) -> None:
    raw = Image.open(RAW / "f105_bombs.jpg").convert("RGB")
    crop = raw.crop(W_crop)
    W, H = crop.size
    a = np.asarray(crop).astype(np.float32) / 255.0
    R, G, B = a[..., 0], a[..., 1], a[..., 2]
    lum = 0.299 * R + 0.587 * G + 0.114 * B
    sat = a.max(axis=2) - a.min(axis=2)
    m = ((lum < 0.675) | ((R - B > 0.10) & (lum < 0.79)) | ((sat > 0.14) & (lum < 0.81))).astype(np.uint8) * 255
    mask = Image.fromarray(m, "L")
    mask = mask.filter(ImageFilter.MaxFilter(11)).filter(ImageFilter.MinFilter(11))
    mask = mask.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.MinFilter(5))
    mask = mask.filter(ImageFilter.GaussianBlur(1.2))
    # duotone photo
    gray = np.clip((lum - 0.07) / 0.72, 0.0, 1.0)
    gray = np.clip((gray - 0.5) * 1.15 + 0.5, 0, 1) ** 0.95
    sh, hi = np.array([18, 17, 15], np.float32), np.array([242, 236, 224], np.float32)
    rgb = sh[None, None, :] + (hi - sh)[None, None, :] * gray[..., None]
    rgb = np.clip(rgb + np.random.default_rng(3).normal(0, 4.0, (H, W, 1)), 0, 255).astype(np.uint8)
    jet = Image.fromarray(rgb, "RGB").convert("RGBA")
    jet.putalpha(mask)
    # sticker outline + soft shadow
    pad = 26
    OW, OH = W + 2 * pad, H + 2 * pad
    full_m = Image.new("L", (OW, OH), 0); full_m.paste(mask, (pad, pad))
    # dilate sticker edge
    edge = Image.new("L", (OW, OH), 0); edge.paste(mask.filter(ImageFilter.MaxFilter(9)), (pad, pad))
    edge = edge.filter(ImageFilter.GaussianBlur(0.6))
    out = Image.new("RGBA", (OW, OH), (0, 0, 0, 0))
    out = Image.alpha_composite(out, _shadow(edge, 6.5, (5, 8), 95))
    backing = Image.new("RGBA", (OW, OH), (247, 242, 231, 255)); backing.putalpha(edge)
    out = Image.alpha_composite(out, backing)
    layer = Image.new("RGBA", (OW, OH), (0, 0, 0, 0)); layer.paste(jet, (pad, pad))
    out = Image.alpha_composite(out, layer)
    out = out.rotate(1.2, resample=Image.BICUBIC, expand=True)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    out.save(out_png, optimize=True)


# ---------------------------------------------------------------------------
# Stamps & contrail
# ---------------------------------------------------------------------------
def _arc_text(img: Image.Image, center: tuple[float, float], text: str, font: ImageFont.FreeTypeFont,
              radius: float, start_deg: float, end_deg: float, fill: tuple[int, int, int, int]) -> None:
    n = len(text)
    for i, ch in enumerate(text):
        ang = math.radians(start_deg + (end_deg - start_deg) * (i / max(1, n - 1)))
        px = center[0] + radius * math.cos(ang)
        py = center[1] + radius * math.sin(ang)
        tile = Image.new("RGBA", (140, 140), (0, 0, 0, 0))
        td = ImageDraw.Draw(tile)
        td.text((70, 70), ch, font=font, fill=fill, anchor="mm")
        rot = -(math.degrees(ang) + 90)
        tile = tile.rotate(rot, resample=Image.BICUBIC)
        img.alpha_composite(tile, (int(px - 70), int(py - 70)))


def _grunge(img: Image.Image, seed: int, strength: float = 0.24) -> Image.Image:
    W, H = img.size
    arr = np.asarray(img).astype(np.float32)
    rng = np.random.default_rng(seed)
    noise = rng.random((H, W)).astype(np.float32)
    blade = rng.random((H, W)).astype(np.float32)
    holes = (noise < 0.07 + 0.10 * blade).astype(np.float32)
    # soften holes slightly
    hm = Image.fromarray((holes * 255).astype(np.uint8), "L").filter(ImageFilter.GaussianBlur(0.8))
    hole = 1.0 - np.asarray(hm).astype(np.float32) / 255.0 * 0.85
    arr[..., 3] *= hole * (1.0 - strength) + 0.15
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")


def _fit_font(kind: str, text: str, max_w: float, px: int, min_px: int = 18) -> ImageFont.FreeTypeFont:
    probe = ImageDraw.Draw(Image.new("RGB", (8, 8)))
    f = _font(kind, px)
    while px > min_px and probe.textlength(text, font=f) > max_w:
        px -= 4
        f = _font(kind, px)
    return f


def make_stamp_circle(out_png: Path, top: str, center: str, center2: str, bottom: str, *, size: int = 420, color: str = RED,
                      angle: float = -9.0, seed: int = 1) -> None:
    S = size * 2
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
    c = _rgb(color) + (225,)
    cx = cy = S / 2
    d.ellipse([54, 54, S - 54, S - 54], outline=c, width=14)
    d.ellipse([86, 86, S - 86, S - 86], outline=c, width=5)
    _arc_text(img, (cx, cy), top, _font("cond_b", int(size * 0.25)), S * 0.372, -168, -12, c)
    _arc_text(img, (cx, cy), bottom, _font("cond_b", int(size * 0.215)), S * 0.372, 164, 16, c)
    d = ImageDraw.Draw(img)
    f_c = _fit_font("book", center, S * 0.56, int(size * 0.56 * S / 380))
    f_c2 = _fit_font("cond_b", center2, S * 0.46, int(size * 0.22 * S / 380))
    d.text((cx, cy - size * 0.055), center, font=f_c, fill=c, anchor="mm")
    d.text((cx, cy + size * 0.255), center2, font=f_c2, fill=c, anchor="mm")
    img = _grunge(img, seed)
    img = img.resize((size, size), Image.LANCZOS).rotate(angle, resample=Image.BICUBIC, expand=True)
    img.save(out_png, optimize=True)


def make_stamp_rect(out_png: Path, line1: str, line2: str, line3: str, *, w: int = 560, h: int = 250, color: str = RED,
                    angle: float = -5.0, seed: int = 3) -> None:
    S = 2
    W, H = w * S, h * S
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
    c = _rgb(color) + (228,)
    d.rounded_rectangle([18, 18, W - 18, H - 18], radius=20, outline=c, width=12)
    d.rounded_rectangle([40, 40, W - 40, H - 40], radius=12, outline=c, width=4)
    f1 = _fit_font("book", line1, W - 180, int(h * 0.44 * S), min_px=40)
    f2 = _fit_font("cond_b", line2, W - 150, int(h * 0.155 * S))
    f3 = _fit_font("cond_b", line3, W - 150, int(h * 0.12 * S))
    y1 = H * (0.41 if line3 else 0.44)
    y2 = H * (0.70 if line3 else 0.71)
    d.text((W / 2, y1), line1, font=f1, fill=c, anchor="mm")
    d.text((W / 2, y2), line2, font=f2, fill=c, anchor="mm")
    if line3:
        d.text((W / 2, H * 0.86), line3, font=f3, fill=c, anchor="mm")
    img = _grunge(img, seed).resize((w, h), Image.LANCZOS).rotate(angle, resample=Image.BICUBIC, expand=True)
    img.save(out_png, optimize=True)


def make_stamps() -> None:
    STAMPS.mkdir(parents=True, exist_ok=True)
    make_stamp_rect(STAMPS / "stamp_extra.png", "EXTRA", "THE SUNDAY LEDGER  ·  SAIGON, 1968", "", w=640, h=260, color=RED, angle=-7.0, seed=11)
    make_stamp_circle(STAMPS / "stamp_1968.png", "THE YEAR THAT SHOOK", "1968", "TET · LBJ · CHICAGO", "VIETNAM", size=340, color=INK2, angle=8.0, seed=14)
    make_stamp_rect(STAMPS / "stamp_ceasefire.png", "CEASE-FIRE", "PARIS  ·  27 JAN 1973", "SIGNED — NOT KEPT", w=560, h=270, color=OLIVE, angle=-7.0, seed=17)
    make_stamp_rect(STAMPS / "stamp_topsecret.png", "TOP SECRET", "PENTAGON PAPERS · 1971", "THE CREDIBILITY GAP", w=590, h=260, color=RED, angle=6.0, seed=19)
    make_stamp_rect(STAMPS / "stamp_memory.png", "58,220", "U.S. DEAD · VIETNAM", "REMEMBERED", w=560, h=300, color=INK2, angle=-6.0, seed=22)


def make_contrail(out_png: Path, W: int = 1600, H: int = 900) -> None:
    """Ink/paper exhaust ribbon behind the hero headline; wiped left-to-right while the jet flies by."""
    scale = 2
    Ws, Hs = W * scale, H * scale
    layer = Image.new("RGBA", (Ws, Hs), (0, 0, 0, 0)); d = ImageDraw.Draw(layer)
    p0, p1, p2, p3 = (0.00 * Ws, 0.485 * Hs), (0.22 * Ws, 0.505 * Hs), (0.51 * Ws, 0.38 * Hs), (0.748 * Ws, 0.285 * Hs)
    N = 100
    rng = random.Random(1965)
    for i in range(N):
        t0, t1 = i / N, (i + 1.6) / N
        def bez(t):
            mt = 1 - t
            x = mt ** 3 * p0[0] + 3 * mt * mt * t * p1[0] + 3 * mt * t * t * p2[0] + t ** 3 * p3[0]
            y = mt ** 3 * p0[1] + 3 * mt * mt * t * p1[1] + 3 * mt * t * t * p2[1] + t ** 3 * p3[1]
            return x, y
        x0, y0 = bez(min(1.0, t0)); x1, y1 = bez(min(1.0, t1))
        w = 2.0 + 26.0 * (t0 ** 1.4)
        # soft outer haze
        a = int(20 + 34 * t0)
        d.line([(x0, y0), (x1, y1)], fill=(24, 22, 19, a), width=int(w * 1.9))
        # darker core nearer the jet
        a2 = int(30 + 90 * (t0 ** 1.6))
        d.line([(x0, y0), (x1, y1)], fill=(24, 22, 19, a2), width=max(1, int(w * 0.62)))
    layer = layer.filter(ImageFilter.GaussianBlur(2.2 * scale))
    # a few broken paper-smoke puffs
    pf = Image.new("RGBA", (Ws, Hs), (0, 0, 0, 0)); pd = ImageDraw.Draw(pf)
    for _ in range(34):
        t = rng.uniform(0.05, 0.96); u = 1 - t
        x = u ** 3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t ** 3 * p3[0]
        y = u ** 3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t ** 3 * p3[1]
        r = rng.uniform(6, 22) * (0.6 + t) * scale
        pd.ellipse([x - r * 1.6 + rng.uniform(-20, 20), y - r + rng.uniform(-16, 16), x + r * 1.6, y + r], fill=(24, 22, 19, rng.randint(9, 21)))
    pf = pf.filter(ImageFilter.GaussianBlur(5 * scale))
    layer = Image.alpha_composite(layer, pf)
    layer = layer.resize((W, H), Image.LANCZOS)
    layer.save(out_png, optimize=True)


# ---------------------------------------------------------------------------
# Paper backgrounds
# ---------------------------------------------------------------------------
def make_paper(out_jpg: Path, *, dark: bool = False, seed: int = 1, W: int = 1600, H: int = 900) -> None:
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    nx, ny = xx / (W - 1), yy / (H - 1)
    if not dark:
        base = np.array([238, 231, 218], np.float32)
        # warm light pool top-left, slightly darker edges
        arr = base[None, None, :] + (0.5 - ny)[..., None] * np.array([7, 6, 5], np.float32) + (0.5 - nx)[..., None] * np.array([3, 3, 2], np.float32)
        arr = np.broadcast_to(arr, (H, W, 3)).copy()
        # large soft age mottling
        low = rng.normal(0, 1, (H // 12, W // 12))
        low_im = Image.fromarray(np.clip(low * 40 + 128, 0, 255).astype(np.uint8), "L").resize((W, H), Image.BICUBIC).filter(ImageFilter.GaussianBlur(18))
        lowv = (np.asarray(low_im).astype(np.float32) - 128) / 128.0
        arr += lowv[..., None] * np.array([3.2, 3.0, 2.6], np.float32)
        # paper fibers
        fib = Image.new("RGBA", (W, H), (0, 0, 0, 0)); fd = ImageDraw.Draw(fib)
        r = random.Random(seed + 5)
        for _ in range(1700):
            x, y = r.uniform(0, W), r.uniform(0, H)
            ln = r.uniform(3, 16); ang = r.uniform(-0.25, 0.25) + (math.pi if r.random() < 0.5 else 0)
            c = (120, 110, 92) if r.random() < 0.55 else (255, 252, 244)
            fd.line([(x, y), (x + math.cos(ang) * ln, y + math.sin(ang) * ln)], fill=(*c, r.randint(8, 22)), width=1)
        for _ in range(70):
            x, y = r.uniform(0, W), r.uniform(0, H); rr = r.uniform(0.5, 1.7)
            fd.ellipse([x - rr, y - rr, x + rr, y + rr], fill=(90, 82, 68, r.randint(18, 46)))
        fib_arr = np.asarray(fib).astype(np.float32)
        alpha = fib_arr[..., 3:4] / 255.0
        arr = arr * (1 - alpha) + fib_arr[..., :3] * alpha
        # fold creases
        for (cx, cy, horiz) in ((0.5, 0.5, True),):
            if horiz:
                band = np.exp(-((ny - 0.5) / 0.0045) ** 2)
                arr -= band[..., None] * 7.0
                arr += np.exp(-((ny - 0.508) / 0.004) ** 2)[..., None] * 5.0
        # vignette warm edge
        vx, vy = (nx - 0.5) * 2, (ny - 0.5) * 2
        vig = np.clip(1.0 - 0.055 * (vx * vx + vy * vy), 0, 1)
        arr *= vig[..., None]
        # light grain
        arr += rng.normal(0, 1.4, (H, W, 1)).astype(np.float32)
    else:
        base = np.array([14, 14, 13], np.float32)
        arr = np.broadcast_to(base[None, None, :] + (1 - ny)[..., None] * 5.0, (H, W, 3)).copy()
        # charcoal wash + faint fibers / dust
        low = rng.normal(0, 1, (H // 14, W // 14))
        lowv = np.asarray(Image.fromarray(np.clip(low * 40 + 128, 0, 255).astype(np.uint8), "L").resize((W, H), Image.BICUBIC).filter(ImageFilter.GaussianBlur(20))).astype(np.float32)
        arr += ((lowv - 128) / 128.0)[..., None] * 4.0
        fib = Image.new("RGBA", (W, H), (0, 0, 0, 0)); fd = ImageDraw.Draw(fib); r = random.Random(seed + 9)
        for _ in range(1300):
            x, y = r.uniform(0, W), r.uniform(0, H); ln = r.uniform(3, 14); ang = r.uniform(-0.3, 0.3)
            fd.line([(x, y), (x + math.cos(ang) * ln, y + math.sin(ang) * ln)], fill=(220, 214, 200, r.randint(5, 17)), width=1)
        for _ in range(120):
            x, y = r.uniform(0, W), r.uniform(0, H); rr = r.uniform(0.4, 1.4)
            fd.ellipse([x - rr, y - rr, x + rr, y + rr], fill=(225, 218, 204, r.randint(8, 28)))
        fib_arr = np.asarray(fib).astype(np.float32); alpha = fib_arr[..., 3:4] / 255.0
        arr = arr * (1 - alpha) + fib_arr[..., :3] * alpha
        # fold crease
        band = np.exp(-((ny - 0.5) / 0.004) ** 2)
        arr -= band[..., None] * 4.0
        arr += np.exp(-((ny - 0.506) / 0.004) ** 2)[..., None] * 3.0
        vx, vy = (nx - 0.5) * 2, (ny - 0.5) * 2
        arr *= np.clip(1.08 - 0.17 * (vx * vx + vy * vy), 0, 1.1)[..., None]
        arr += rng.normal(0, 1.8, (H, W, 1)).astype(np.float32)
    out_jpg.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB").save(out_jpg, quality=92, subsampling=1, optimize=True)


# ---------------------------------------------------------------------------
# Orchestration
# ---------------------------------------------------------------------------
def photo_dims(name: str) -> tuple[int, int]:
    with Image.open(PHOTOS / f"{name}.png") as im:
        return im.size


def ensure_assets(force: bool = False) -> None:
    for d in (ASSETS, PHOTOS, STAMPS):
        d.mkdir(parents=True, exist_ok=True)
    for nm, kw in (("bg_paper.jpg", dict(dark=False, seed=3)), ("bg_paper2.jpg", dict(dark=False, seed=8)),
                   ("bg_black.jpg", dict(dark=True, seed=5))):
        p = ASSETS / nm
        if force or not p.exists():
            make_paper(p, **kw)
    for name, spec in PHOTO_SPECS.items():
        p = PHOTOS / f"{name}.png"
        if force or not p.exists():
            make_photo_asset(name, spec, p)
    p_jet = ASSETS / "jet_flyby.png"
    if force or not p_jet.exists():
        make_jet_cutout(p_jet)
    p_tr = ASSETS / "contrail.png"
    if force or not p_tr.exists():
        make_contrail(p_tr)
    if force or not (STAMPS / "stamp_extra.png").exists():
        make_stamps()


if __name__ == "__main__":
    ensure_assets(force="--force" in sys.argv)
    print("Vietnam newspaper assets ready in", ASSETS)
