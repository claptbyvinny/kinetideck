"""Asset pipeline for the cinematic Napoleon deck (examples/03_napoleon.py).

Generates:
* antique-ink slide backgrounds
* colour-graded, gold-framed cards from public-domain paintings (Wikimedia Commons)
* full-height painted panel (Nile)
* stylised editorial maps (Italy 1796-97, Austerlitz 1805, Europe 1810, Russia 1812)
* frame-rendered motion graphics: hero aura, finale dawn, Waterloo rain/smoke loop

All maps are original schematics, not to scale.  All paintings are public
domain except the Code civil photograph (DerHexer, CC BY-SA 4.0).
"""
from __future__ import annotations

import math
import os
import random
import sys
from pathlib import Path
from typing import Any, Iterable, Sequence

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from kinetideck.constants import hex_to_rgb, mix
from kinetideck.motion import render_video

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "out"
ASSETS = OUT / "napoleon_assets"
ART = ASSETS / "art"
RAW = ROOT / "examples" / "assets" / "napoleon" / "raw"
MAPS = ASSETS / "maps"
MOTION = ASSETS / "motion"
SND = ASSETS / "snd"

# ---------------------------------------------------------------------------
# Palette / design tokens
# ---------------------------------------------------------------------------
BG0, BG1 = "#05070D", "#0F1822"
SURF, SURF2 = "#12161E", "#1A1D26"
TEXT, MUTED, DIM = "#F5EAD5", "#B7A78C", "#887960"
GOLD, GOLD2 = "#E6B65C", "#FFD98C"
CRIM, CRIM2 = "#D4554D", "#8F2D34"
BLUE, STEEL, TEAL = "#5C8CE6", "#9DB4D4", "#4FB7AE"
WHITE, COAL = "#FFF8EA", "#07090F"
ON_GOLD = "#1A1105"

# ---------------------------------------------------------------------------
# Paintings (raw files already downloaded from Wikimedia Commons)
# ---------------------------------------------------------------------------
CREDITS: dict[str, dict[str, str]] = {
    "study": {"title": "The Emperor Napoleon in His Study at the Tuileries", "author": "Jacques-Louis David", "year": "1812", "license": "Public domain"},
    "alps": {"title": "Napoleon Crossing the Alps (Malmaison version)", "author": "Jacques-Louis David", "year": "1801", "license": "Public domain"},
    "toulon": {"title": "Siège de Toulon", "author": "Jean-Antoine-Siméon Fort", "year": "1830s", "license": "Public domain"},
    "arcole": {"title": "La Bataille du Pont d'Arcole", "author": "Horace Vernet", "year": "1826", "license": "Public domain"},
    "rivoli": {"title": "Napoleon at the Battle of Rivoli", "author": "Henri Félix Emmanuel Philippoteaux", "year": "1840s", "license": "Public domain"},
    "pyramids": {"title": "The Battle of the Pyramids", "author": "François-Louis-Joseph Watteau", "year": "c. 1800", "license": "Public domain"},
    "nile": {"title": "The Battle of the Nile", "author": "George Arnald", "year": "1825–27", "license": "Public domain"},
    "brumaire": {"title": "Le général Bonaparte au Conseil des Cinq-Cents", "author": "François Bouchot", "year": "1840", "license": "Public domain"},
    "marengo": {"title": "Bataille de Marengo", "author": "Louis-François Lejeune", "year": "1801", "license": "Public domain"},
    "code": {"title": "Code civil des Français (Historical Museum of the Palatinate, Speyer)", "author": "Photo: DerHexer", "year": "1804 book", "license": "CC BY-SA 4.0 (photo)", "license_url": "https://creativecommons.org/licenses/by-sa/4.0/"},
    "coronation": {"title": "The Coronation of Napoleon", "author": "Jacques-Louis David / Georges Rouget", "year": "1805–07", "license": "Public domain"},
    "austerlitz": {"title": "La bataille d'Austerlitz, 2 décembre 1805", "author": "François Gérard", "year": "1810", "license": "Public domain"},
    "jena": {"title": "Battle of Jena", "author": "Horace Vernet", "year": "1836", "license": "Public domain"},
    "eylau": {"title": "Napoleon at the Battle of Eylau", "author": "Antoine-Jean Gros", "year": "1808", "license": "Public domain"},
    "friedland": {"title": "Battle of Friedland", "author": "Horace Vernet", "year": "1835", "license": "Public domain"},
    "mayo": {"title": "The Third of May 1808", "author": "Francisco Goya", "year": "1814", "license": "Public domain"},
    "wagram": {"title": "Battle of Wagram", "author": "Horace Vernet", "year": "1836", "license": "Public domain"},
    "borodino": {"title": "Battle of Borodino", "author": "Louis Lejeune", "year": "1822", "license": "Public domain"},
    "berezina": {"title": "Przejście przez Berezynę (Crossing the Berezina)", "author": "January Suchodolski", "year": "1850s", "license": "Public domain"},
    "leipzig": {"title": "Battle of Leipzig", "author": "Vladimir Moshkov", "year": "1815", "license": "Public domain"},
    "montmirail": {"title": "The Battle of Montmirail in 1814", "author": "Horace Vernet", "year": "1822", "license": "Public domain"},
    "paris": {"title": "La Barrière de Clichy: défense de Paris, 30 mars 1814", "author": "Horace Vernet", "year": "1820", "license": "Public domain"},
    "waterloo": {"title": "The Battle of Waterloo 1815", "author": "William Sadler II", "year": "1815", "license": "Public domain"},
    "death": {"title": "Death of Napoleon", "author": "Charles de Steuben", "year": "1826", "license": "Public domain"},
}
for _slug, _c in CREDITS.items():
    _c["page"] = "Wikimedia Commons — File:" + _c["title"]


def _raw_file(slug: str) -> Path:
    for ext in (".jpg", ".png", ".JPG", ".PNG"):
        p = RAW / (slug + ext)
        if p.exists():
            return p
    raise FileNotFoundError(f"Missing raw artwork for '{slug}' in {RAW}")


# ---------------------------------------------------------------------------
# Colour grading
# ---------------------------------------------------------------------------
def _cover_crop(im: Image.Image, W: int, H: int, focal: tuple[float, float], zoom: float = 1.0) -> Image.Image:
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
    left = max(0, min(iw - cw, fx - cw // 2))
    top = max(0, min(ih - ch, fy - ch // 2))
    return im.crop((left, top, left + cw, top + ch)).resize((W, H), Image.LANCZOS)


def _grade(im: Image.Image, *, brightness: float = 1.04, sat: float = 1.05, contrast: float = 1.07,
           warm: float = 1.03, accent: str = GOLD, accent_gain: float = 0.07, vignette: float = 0.44,
           bottom: float = 0.10) -> Image.Image:
    """Cinematic old-master grade: warm highlights, ink shadows, accent wash, vignette."""
    W, H = im.size
    arr = np.asarray(im.convert("RGB")).astype(np.float32) / 255.0
    lum = arr @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    arr = lum[..., None] + (arr - lum[..., None]) * sat
    arr = (arr - 0.5) * contrast + 0.5
    # warm highlights, cool ink shadows
    hi = np.clip((lum - 0.42) / 0.58, 0.0, 1.0)[..., None]
    sh = np.clip((0.5 - lum) / 0.5, 0.0, 1.0)[..., None]
    arr = arr * (1.0 + hi * np.array([(warm - 1) * 1.3 + 0.02, (warm - 1) * 0.65, (warm - 1) * -0.55 - 0.01], np.float32))
    ink = np.array(hex_to_rgb("#07111B"), np.float32) / 255.0
    arr = arr * (1.0 - 0.10 * sh) + ink[None, None, :] * 0.10 * sh
    # accent light leak + corner wash
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    nx, ny = xx / max(1, W - 1), yy / max(1, H - 1)
    acc = np.array(hex_to_rgb(accent), np.float32) / 255.0
    wash = np.exp(-(((nx - 0.1) ** 2 + (ny - 0.06) ** 2) * 3.2)) * (accent_gain * 1.7)
    wash2 = np.exp(-(((nx - 0.95) ** 2 + (ny - 1.02) ** 2) * 4.0)) * (accent_gain * 0.9)
    arr = arr + acc[None, None, :] * (wash + wash2)[..., None]
    # bottom fade for caption legibility
    if bottom > 0:
        f = (np.clip((ny - 0.70) / 0.30, 0.0, 1.0) ** 1.7) * bottom
        dark = np.array(hex_to_rgb("#03050A"), np.float32) / 255.0
        arr = arr * (1.0 - f[..., None]) + dark[None, None, :] * f[..., None]
    # vignette
    vx, vy = (nx - 0.5) * 2.0, (ny - 0.5) * 2.0
    vig = np.clip(1.0 - vignette * 0.50 * (vx * vx + vy * vy), 0.0, 1.06)
    arr = np.clip(arr * vig[..., None] * brightness, 0.0, 1.0)
    return Image.fromarray((arr * 255.0).astype(np.uint8), "RGB")


# ---------------------------------------------------------------------------
# Framed art cards
# ---------------------------------------------------------------------------
def _A(raw: str, size: tuple[int, int], focal: tuple[float, float], zoom: float = 1.04, accent: str = GOLD,
       *, radius: int = 22, glow: int = 20, border: int = 3, vignette: float = 0.44,
       brightness: float = 1.04, sat: float = 1.05, contrast: float = 1.07, warm: float = 1.03,
       bottom: float = 0.10) -> dict[str, Any]:
    return dict(raw=raw, size=size, focal=focal, zoom=zoom, accent=accent, radius=radius, glow=glow,
                border=border, vignette=vignette, brightness=brightness, sat=sat, contrast=contrast,
                warm=warm, bottom=bottom)


ART_SPECS: dict[str, dict[str, Any]] = {
    "hero_study": _A("study.jpg", (720, 1180), (0.52, 0.39), 1.0, GOLD2, radius=26, glow=30, border=3, vignette=0.42, brightness=1.05, bottom=0.08),
    "toulon": _A("toulon.png", (900, 920), (0.50, 0.48), 1.06, GOLD, radius=22, glow=22, brightness=1.06, warm=1.05),
    "alps": _A("alps.jpg", (520, 640), (0.50, 0.40), 1.0, GOLD2, radius=18, glow=18, brightness=1.05, bottom=0.08),
    "arcole": _A("arcole.jpg", (700, 500), (0.50, 0.50), 1.0, GOLD, radius=20, glow=18, brightness=1.08, warm=1.06),
    "pyramids": _A("pyramids.jpg", (880, 590), (0.52, 0.48), 1.05, GOLD, radius=22, glow=22, brightness=1.03),
    "brumaire": _A("brumaire.jpg", (760, 800), (0.50, 0.42), 1.02, GOLD, radius=22, glow=22, brightness=1.08),
    "marengo": _A("marengo.jpg", (1000, 680), (0.52, 0.48), 1.03, GOLD, radius=24, glow=24, brightness=1.04),
    "code": _A("code.jpg", (760, 500), (0.50, 0.52), 1.0, GOLD2, radius=20, glow=20, brightness=1.06, sat=0.92, warm=1.04, bottom=0.08),
    "coronation": _A("coronation.jpg", (1000, 600), (0.52, 0.46), 1.04, GOLD, radius=24, glow=24, brightness=1.05),
    "austerlitz": _A("austerlitz.jpg", (820, 480), (0.50, 0.50), 1.04, GOLD, radius=20, glow=20, brightness=1.03),
    "jena": _A("jena.jpg", (760, 640), (0.52, 0.48), 1.03, GOLD, radius=22, glow=22, brightness=1.04),
    "eylau": _A("eylau.jpg", (900, 500), (0.50, 0.44), 1.04, GOLD, radius=20, glow=20, brightness=1.02, warm=1.06),
    "friedland": _A("friedland.jpg", (900, 520), (0.52, 0.46), 1.03, GOLD, radius=20, glow=20, brightness=1.05),
    "mayo": _A("mayo.jpg", (820, 600), (0.48, 0.50), 1.04, CRIM, radius=22, glow=24, brightness=1.0, warm=1.0, sat=0.95),
    "wagram": _A("wagram.jpg", (820, 600), (0.50, 0.46), 1.03, GOLD, radius=22, glow=22, brightness=1.04),
    "borodino": _A("borodino.jpg", (800, 650), (0.52, 0.50), 1.03, GOLD, radius=22, glow=22, brightness=1.04),
    "berezina": _A("berezina.jpg", (800, 600), (0.50, 0.52), 1.03, STEEL, radius=22, glow=20, brightness=1.08, warm=1.0, sat=0.95),
    "leipzig": _A("leipzig.jpg", (1500, 400), (0.50, 0.47), 1.03, GOLD, radius=24, glow=24, brightness=1.08),
    "montmirail": _A("montmirail.jpg", (920, 600), (0.50, 0.50), 1.03, GOLD, radius=22, glow=22, brightness=1.03),
    "paris": _A("paris.jpg", (620, 470), (0.50, 0.50), 1.03, GOLD, radius=20, glow=20, brightness=1.02),
    "death": _A("death.jpg", (760, 520), (0.50, 0.50), 1.03, GOLD2, radius=24, glow=24, brightness=1.05),
}


def make_art_card(spec: dict[str, Any], out_png: Path) -> None:
    W, H = spec["size"]
    im = _cover_crop(Image.open(_raw_file(spec["raw"].rsplit(".", 1)[0])).convert("RGB"), W, H, spec["focal"], spec["zoom"])
    im = _grade(im, brightness=spec["brightness"], sat=spec["sat"], contrast=spec["contrast"], warm=spec["warm"],
                accent=spec["accent"], vignette=spec["vignette"], bottom=spec["bottom"])
    accent = spec["accent"]
    radius, glow, border = spec["radius"], spec["glow"], spec["border"]
    pad = (glow + 6) if glow else 4
    out = Image.new("RGBA", (W + 2 * pad, H + 2 * pad), (0, 0, 0, 0))
    mask = Image.new("L", out.size, 0)
    md = ImageDraw.Draw(mask)
    md.rounded_rectangle([pad, pad, pad + W - 1, pad + H - 1], radius=radius, fill=255)
    if glow:
        soft = mask.filter(ImageFilter.GaussianBlur(glow * 0.72))
        warm = Image.new("RGBA", out.size, (*hex_to_rgb(accent), 255))
        warm.putalpha(soft.point(lambda v: int(v * 0.62)))
        out = Image.alpha_composite(out, warm)
        tight = mask.filter(ImageFilter.GaussianBlur(max(2.0, glow * 0.22)))
        warm2 = Image.new("RGBA", out.size, (*hex_to_rgb(accent), 255))
        warm2.putalpha(tight.point(lambda v: int(v * 0.55)))
        out = Image.alpha_composite(out, warm2)
    card = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    card.paste(im, (0, 0), mask.crop((pad, pad, pad + W, pad + H)))
    out.alpha_composite(card, (pad, pad))
    if border:
        bd = ImageDraw.Draw(out)
        bd.rounded_rectangle([pad, pad, pad + W - 1, pad + H - 1], radius=radius,
                             outline=(*hex_to_rgb(accent), 235), width=border)
        bd.rounded_rectangle([pad + border + 1, pad + border + 1, pad + W - border - 2, pad + H - border - 2],
                             radius=max(1, radius - border), outline=(255, 246, 225, 42), width=1)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    out.save(out_png, optimize=True)


def make_panel_asset(raw_slug: str, out_jpg: Path, W: int, H: int, focal: tuple[float, float], zoom: float = 1.0,
                     fade_left: float = 0.26, fade_bottom: float = 0.14, accent: str = GOLD,
                     brightness: float = 1.0, warm: float = 1.02) -> None:
    """Full-height painted panel with a soft fade into the slide background."""
    im = _cover_crop(Image.open(_raw_file(raw_slug)).convert("RGB"), W, H, focal, zoom)
    im = _grade(im, brightness=brightness, sat=1.02, contrast=1.06, warm=warm, accent=accent, accent_gain=0.05, vignette=0.36, bottom=0.0)
    arr = np.asarray(im).astype(np.float32) / 255.0
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    nx, ny = xx / (W - 1), yy / (H - 1)
    bg0 = np.array(hex_to_rgb(BG0), np.float32) / 255.0
    # fade left edge to slide ink colour
    fl = np.clip(1.0 - nx / fade_left, 0.0, 1.0) ** 1.6
    arr = arr * (1.0 - fl[..., None]) + bg0[None, None, :] * fl[..., None]
    # soft bottom fade
    fb = np.clip((ny - (1.0 - fade_bottom)) / fade_bottom, 0.0, 1.0) ** 1.5 * 0.72
    arr = arr * (1.0 - fb[..., None]) + bg0[None, None, :] * fb[..., None]
    out_jpg.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.clip(arr * 255, 0, 255).astype(np.uint8), "RGB").save(out_jpg, quality=93, subsampling=1, optimize=True)


# ---------------------------------------------------------------------------
# Backgrounds
# ---------------------------------------------------------------------------
BG_GLOWS: dict[str, list[tuple[float, float, float, float, str, float]]] = {
    "hero": [(0.76, 0.48, 0.42, 0.62, GOLD, 0.12), (0.16, 0.86, 0.38, 0.42, CRIM, 0.055)],
    "prologue": [(0.25, 0.72, 0.42, 0.50, GOLD, 0.075), (0.82, 0.44, 0.42, 0.55, BLUE, 0.085)],
    "italy": [(0.78, 0.50, 0.40, 0.55, GOLD, 0.085), (0.12, 0.68, 0.38, 0.45, TEAL, 0.055)],
    "egypt": [(0.84, 0.60, 0.42, 0.50, GOLD, 0.10), (0.16, 0.24, 0.40, 0.46, BLUE, 0.07)],
    "brumaire": [(0.20, 0.56, 0.40, 0.52, CRIM, 0.075), (0.84, 0.30, 0.40, 0.52, GOLD, 0.08)],
    "marengo": [(0.76, 0.42, 0.44, 0.55, GOLD, 0.095), (0.14, 0.82, 0.40, 0.40, CRIM, 0.055)],
    "code": [(0.24, 0.50, 0.42, 0.52, GOLD, 0.08), (0.84, 0.55, 0.40, 0.50, TEAL, 0.05)],
    "austerlitz": [(0.62, 0.26, 0.38, 0.42, GOLD, 0.10), (0.17, 0.72, 0.38, 0.45, CRIM, 0.06), (0.86, 0.80, 0.32, 0.4, BLUE, 0.055)],
    "jena": [(0.20, 0.52, 0.40, 0.55, GOLD, 0.075), (0.85, 0.42, 0.40, 0.50, GOLD, 0.075)],
    "tilsit": [(0.20, 0.50, 0.42, 0.55, BLUE, 0.075), (0.82, 0.50, 0.42, 0.52, GOLD, 0.095)],
    "spain": [(0.82, 0.48, 0.42, 0.55, CRIM, 0.10), (0.15, 0.40, 0.42, 0.52, GOLD, 0.06)],
    "wagram": [(0.74, 0.30, 0.48, 0.55, GOLD, 0.11), (0.14, 0.80, 0.40, 0.40, CRIM, 0.055)],
    "borodino": [(0.83, 0.42, 0.42, 0.55, CRIM, 0.095), (0.18, 0.56, 0.42, 0.55, BLUE, 0.065)],
    "berezina": [(0.80, 0.44, 0.42, 0.55, STEEL, 0.075), (0.20, 0.66, 0.40, 0.45, CRIM, 0.055)],
    "leipzig": [(0.50, 0.26, 0.50, 0.55, GOLD, 0.085), (0.83, 0.80, 0.40, 0.40, CRIM, 0.065), (0.13, 0.70, 0.36, 0.42, BLUE, 0.05)],
    "france": [(0.26, 0.54, 0.42, 0.55, CRIM, 0.085), (0.84, 0.40, 0.42, 0.52, GOLD, 0.075)],
    "waterloo": [(0.74, 0.42, 0.44, 0.55, GOLD, 0.075), (0.20, 0.62, 0.42, 0.5, BLUE, 0.065)],
    "legacy": [(0.30, 0.62, 0.42, 0.55, GOLD, 0.09), (0.82, 0.52, 0.40, 0.55, CRIM, 0.065)],
}


def make_bg(path: Path, mode: str = "prologue", W: int = 1600, H: int = 900) -> None:
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    nx, ny = xx / (W - 1), yy / (H - 1)
    c0 = np.array(hex_to_rgb(BG0), np.float32)
    c1 = np.array(hex_to_rgb(BG1), np.float32)
    g = (0.25 + 0.75 * (0.58 * ny + 0.42 * nx))[..., None]
    arr = c0 * (1 - g) + c1 * g
    for cx, cy, rx, ry, col, strength in BG_GLOWS.get(mode, BG_GLOWS["prologue"]):
        d = ((nx - cx) / rx) ** 2 + ((ny - cy) / ry) ** 2
        m = np.exp(-d * 2.3) * strength
        c = np.array(hex_to_rgb(col), np.float32)
        arr = arr + c[None, None, :] * m[..., None]
    # soft horizontal horizon shade
    for k in range(2):
        arr *= (1.0 - 0.06 * np.exp(-((ny - (0.38 + 0.38 * k)) / 0.02) ** 2))[..., None]

    base = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB").convert("RGBA")
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    # astronomical / cartographic graticule
    for x in range(0, W + 1, 80):
        d.line([(x, 0), (x, H)], fill=(196, 170, 115, 12), width=1)
    for y in range(0, H + 1, 80):
        d.line([(0, y), (W, y)], fill=(196, 170, 115, 12), width=1)
    # sweeping contour arcs
    rng = random.Random(17 + sum(ord(ch) for ch in mode))
    for k in range(9):
        cx = rng.uniform(0.05, 0.95) * W
        cy = rng.uniform(0.0, 1.0) * H
        rad = rng.uniform(180, 520)
        for j in range(3):
            r = rad * (1.0 + j * 0.16)
            a0 = rng.uniform(0, 180)
            d.arc([cx - r, cy - r, cx + r, cy + r], a0, a0 + rng.uniform(70, 170), fill=(214, 183, 118, 16), width=2)
    # star dust
    for _ in range(190):
        sx, sy = rng.randint(0, W - 1), rng.randint(0, H - 1)
        a = rng.randint(10, 42)
        rr = 1 if rng.random() < 0.82 else 2
        col = (255, 226, 174, a) if rng.random() < 0.7 else (170, 200, 240, a)
        d.ellipse([sx, sy, sx + rr, sy + rr], fill=col)
    # corner brackets
    for (cx, cy, sx, sy) in ((34, 30, 1, 1), (W - 34, 30, -1, 1), (34, H - 30, 1, -1), (W - 34, H - 30, -1, -1)):
        d.line([(cx, cy), (cx + sx * 110, cy)], fill=(230, 182, 92, 60), width=2)
        d.line([(cx, cy), (cx, cy + sy * 70)], fill=(230, 182, 92, 60), width=2)
    base = Image.alpha_composite(base, ov).convert("RGB")
    out = np.asarray(base).astype(np.float32)
    rng2 = np.random.default_rng(31 + len(mode))
    out += rng2.normal(0, 2.0, out.shape).astype(np.float32)
    vx, vy = (nx - 0.5) * 2, (ny - 0.5) * 2
    out *= np.clip(1.08 - 0.26 * (vx * vx + vy * vy), 0.0, 1.1)[..., None]
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), "RGB").save(path, quality=91, subsampling=1, optimize=True)


# ---------------------------------------------------------------------------
# Fonts for baked maps
# ---------------------------------------------------------------------------
def _font(kind: str, px: int) -> ImageFont.FreeTypeFont:
    win = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
    names = {
        "serif_b": ["georgiab.ttf", "timesbd.ttf", "DejaVuSerif-Bold.ttf"],
        "serif": ["georgia.ttf", "times.ttf", "DejaVuSerif.ttf"],
        "serif_i": ["georgiai.ttf", "timesi.ttf", "DejaVuSerif-Italic.ttf"],
        "sans_b": ["bahnschrift.ttf", "segoeuib.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf"],
        "sans": ["segoeui.ttf", "arial.ttf", "DejaVuSans.ttf"],
    }[kind]
    for cand in names:
        for base in (win, Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "Windows" / "Fonts"):
            p = base / cand
            if p.exists():
                try:
                    return ImageFont.truetype(str(p), px)
                except Exception:
                    pass
    return ImageFont.load_default()


class MapCanvas:
    """Stylised antique war-room map canvas (supersampled 2x for crisp coastlines)."""

    def __init__(self, W: int, H: int, seed: int = 5, radius: int = 28):
        self.W, self.H, self.S = W, H, 2
        self.w, self.h = W * 2, H * 2
        self.radius = radius
        yy, xx = np.mgrid[0:self.h, 0:self.w].astype(np.float32)
        nx, ny = xx / (self.w - 1), yy / (self.h - 1)
        # sea / paper ink gradient
        top = np.array([6, 18, 26], np.float32)
        bot = np.array([12, 24, 28], np.float32)
        arr = top[None, None, :] * (1 - ny[..., None]) + bot[None, None, :] * ny[..., None]
        for cx, cy, rx, ry, col, strength in ((0.5, 0.46, 0.55, 0.55, "#8FB4C8", 0.10), (0.8, 0.16, 0.35, 0.35, "#E6B65C", 0.10)):
            d = ((nx - cx) / rx) ** 2 + ((ny - cy) / ry) ** 2
            m = np.exp(-d * 2.4) * strength
            c = np.array(hex_to_rgb(col), np.float32)
            arr += c[None, None, :] * m[..., None]
        arr += np.random.default_rng(seed).normal(0, 1.8, arr.shape).astype(np.float32)
        self.base = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB").convert("RGBA")
        self.layer = Image.new("RGBA", (self.w, self.h), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.layer)
        # graticule
        for i in range(1, 8):
            x = int(self.w * i / 8)
            self.d.line([(x, 0), (x, self.h)], fill=(198, 178, 128, 15), width=2)
        for j in range(1, 6):
            y = int(self.h * j / 6)
            self.d.line([(0, y), (self.w, y)], fill=(198, 178, 128, 15), width=2)

    # units: normalised 0..1 across the map image
    def p(self, x: float, y: float) -> tuple[float, float]:
        return (x * self.w, y * self.h)

    def poly(self, pts: Sequence[tuple[float, float]], fill: tuple[int, int, int, int] | None = None,
             outline: tuple[int, int, int, int] | None = None, width: float = 1.0, glow: bool = True) -> None:
        P = [self.p(x, y) for x, y in pts]
        if fill:
            self.d.polygon(P, fill=fill)
        if outline:
            if glow:
                gl = Image.new("RGBA", (self.w, self.h), (0, 0, 0, 0))
                gd = ImageDraw.Draw(gl)
                gd.line(P + [P[0]], fill=(outline[0], outline[1], outline[2], min(110, outline[3] // 2)), width=max(2, int(width * 2.6)))
                gl = gl.filter(ImageFilter.GaussianBlur(6))
                self.layer = Image.alpha_composite(self.layer, gl)
                self.d = ImageDraw.Draw(self.layer)
            self.d.line(P + [P[0]], fill=outline, width=max(1, int(round(width))), joint="curve")

    def line(self, pts: Sequence[tuple[float, float]], fill: tuple[int, int, int, int], width: float = 2.0,
             dash: tuple[int, int] | None = None) -> None:
        P = [self.p(x, y) for x, y in pts]
        if dash:
            # dashed polyline
            for i in range(len(P) - 1):
                x0, y0 = P[i]
                x1, y1 = P[i + 1]
                dist = math.hypot(x1 - x0, y1 - y0)
                n = max(1, int(dist // (dash[0] + dash[1])))
                for k in range(n + 1):
                    a = k * (dash[0] + dash[1]) / max(1, dist)
                    b = a + dash[0] / max(1, dist)
                    if a > 1:
                        break
                    b = min(1.0, b)
                    self.d.line([(x0 + (x1 - x0) * a, y0 + (y1 - y0) * a), (x0 + (x1 - x0) * b, y0 + (y1 - y0) * b)],
                                fill=fill, width=int(round(width)))
        else:
            self.d.line(P, fill=fill, width=max(1, int(round(width))), joint="curve")

    def dot(self, x: float, y: float, r: float = 5.0, fill: tuple[int, int, int, int] = (238, 206, 140, 235),
            outline: tuple[int, int, int, int] | None = None, width: float = 2.0) -> None:
        cx, cy = self.p(x, y)
        self.d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=fill, outline=outline, width=max(1, int(width)))

    def text(self, x: float, y: float, txt: str, *, kind: str = "sans", px: int = 20, fill: tuple[int, int, int, int] = (238, 225, 200, 230),
             anchor: str = "la", spacing: float = 0.0) -> None:
        f = _font(kind, px * self.S)
        cx, cy = self.p(x, y)
        if spacing:
            # manual letter spacing
            total = sum(self.d.textlength(ch, font=f) + spacing * self.S for ch in txt)
            if anchor[0] == "m":
                cx -= total / 2
            elif anchor[0] == "r":
                cx -= total
            for ch in txt:
                self.d.text((cx, cy), ch, font=f, fill=fill, anchor="l" + anchor[1])
                cx += self.d.textlength(ch, font=f) + spacing * self.S
        else:
            self.d.text((cx, cy), txt, font=f, fill=fill, anchor=anchor)

    def halo(self, x: float, y: float, r: float, col: tuple[int, int, int] = (230, 182, 92), alpha: int = 80) -> None:
        cx, cy = self.p(x, y)
        gl = Image.new("RGBA", (self.w, self.h), (0, 0, 0, 0))
        gd = ImageDraw.Draw(gl)
        gd.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(*col, alpha))
        gl = gl.filter(ImageFilter.GaussianBlur(r * 0.7))
        self.layer = Image.alpha_composite(self.layer, gl)
        self.d = ImageDraw.Draw(self.layer)

    def title(self, title: str, sub: str | None = None) -> None:
        self.text(0.045, 0.045, title, kind="serif_b", px=24, fill=(246, 224, 170, 238), spacing=0.8)
        if sub:
            self.text(0.047, 0.098, sub, kind="sans", px=13, fill=(180, 165, 136, 200), spacing=1.2)

    def legend(self, items: Sequence[tuple[str, tuple[int, int, int]]], x: float = 0.045, y: float = 0.935) -> None:
        cx = x
        for label, col in items:
            px, py = self.p(cx, y)
            self.d.line([(px, py), (px + 44, py)], fill=(*col, 235), width=7)
            self.d.ellipse([px + 16, py - 8, px + 32, py + 8], fill=(*col, 255))
            self.text(cx + 0.035, y - 0.014, label, kind="sans_b", px=14, fill=(228, 216, 194, 220), spacing=0.8)
            cx += 0.17 if len(label) < 8 else 0.21

    def finish(self) -> Image.Image:
        img = Image.alpha_composite(self.base, self.layer)
        img = img.resize((self.W, self.H), Image.LANCZOS)
        # rounded mask + gold border
        mask = Image.new("L", (self.W, self.H), 0)
        ImageDraw.Draw(mask).rounded_rectangle([0, 0, self.W - 1, self.H - 1], radius=self.radius, fill=255)
        out = Image.new("RGBA", (self.W, self.H), (0, 0, 0, 0))
        out.paste(img, (0, 0), mask)
        d = ImageDraw.Draw(out)
        d.rounded_rectangle([1, 1, self.W - 2, self.H - 2], radius=self.radius, outline=(230, 182, 92, 120), width=2)
        d.rounded_rectangle([6, 6, self.W - 7, self.H - 7], radius=max(1, self.radius - 5), outline=(255, 240, 210, 22), width=1)
        return out


# ---------------------------------------------------------------------------
# Map coordinates shared with native overlays in 03_napoleon.py
# ---------------------------------------------------------------------------
ITALY_NODES = {
    "genoa": (0.255, 0.385), "montenotte": (0.310, 0.335), "lodi": (0.408, 0.332),
    "milan": (0.385, 0.295), "mantua": (0.470, 0.365), "arcole": (0.566, 0.352),
    "rivoli": (0.478, 0.278), "bologna": (0.478, 0.435), "leoben": (0.672, 0.228),
    "campo": (0.700, 0.305),
}
ITALY_ROUTE_MAIN = ["genoa", "montenotte", "lodi", "milan", "mantua", "bologna", "leoben", "campo"]
ITALY_ROUTE_BRANCH = ["mantua", "arcole", "rivoli"]

AUSTERLITZ_PTS = {
    "pratzen": (0.505, 0.405), "telnitz": (0.365, 0.735), "sokolnitz": (0.452, 0.695),
    "kobelnitz": (0.415, 0.610), "puntowitz": (0.325, 0.470), "girzikowitz": (0.505, 0.565),
    "schlapanitz": (0.295, 0.255), "austerlitz": (0.825, 0.705), "kobelnitz_hill": (0.60, 0.31),
    "ally1_s": (0.505, 0.470), "ally1_e": (0.395, 0.675),
    "ally2_s": (0.548, 0.470), "ally2_e": (0.465, 0.650),
    "fr_main_s": (0.365, 0.630), "fr_main_e": (0.505, 0.420),
    "fr_break_s": (0.552, 0.415), "fr_break_e": (0.700, 0.458),
    "guard_s": (0.765, 0.352), "guard_e": (0.640, 0.405),
    "spark1": (0.505, 0.420), "spark2": (0.395, 0.670), "spark3": (0.638, 0.438),
}

EUROPE_DOTS = {
    "paris": (0.328, 0.468), "madrid": (0.195, 0.695), "lisbon": (0.088, 0.727),
    "london": (0.267, 0.322), "amsterdam": (0.372, 0.328), "berlin": (0.575, 0.305),
    "warsaw": (0.606, 0.402), "vienna": (0.632, 0.512), "rome": (0.502, 0.648),
    "moscow": (0.842, 0.350), "stpetersburg": (0.765, 0.150),
}

RUSSIA_NODES = {
    "kovno": (0.128, 0.438), "vilna": (0.205, 0.386), "vitebsk": (0.405, 0.295),
    "smolensk": (0.475, 0.405), "borodino": (0.635, 0.475), "moscow": (0.790, 0.430),
    "maloyaroslavets": (0.675, 0.565), "orsha": (0.370, 0.350), "berezina": (0.286, 0.318),
}
RUSSIA_ADVANCE = [("kovno", "vilna"), ("vilna", "vitebsk"), ("vitebsk", "smolensk"), ("smolensk", "borodino"), ("borodino", "moscow")]
RUSSIA_RETREAT = [(0.790, 0.452), (0.675, 0.586), (0.640, 0.505), (0.475, 0.432), (0.370, 0.372), (0.286, 0.335), (0.205, 0.416), (0.128, 0.466)]


# ---------------------------------------------------------------------------
# Map art: Italy
# ---------------------------------------------------------------------------
def make_map_italy(out_png: Path, W: int = 1200, H: int = 900) -> None:
    m = MapCanvas(W, H, seed=11)
    sea_line = (108, 160, 178, 80)
    # depth hatching in seas
    for k in range(18):
        y = 0.55 + k * 0.024
        m.line([(0.03, y), (0.20, y + 0.020), (0.34, y + 0.008)], fill=(120, 175, 195, 22), width=2)
    # land masses (stylised Italy)
    land_fill = (30, 38, 32, 232)
    coast = (228, 186, 108, 205)
    italy = [(0.10, 0.22), (0.18, 0.13), (0.30, 0.10), (0.44, 0.11), (0.58, 0.16), (0.72, 0.21), (0.84, 0.26), (0.88, 0.32),
             (0.80, 0.36), (0.70, 0.32), (0.62, 0.30), (0.54, 0.31), (0.48, 0.33),
             (0.55, 0.38), (0.61, 0.45), (0.64, 0.52), (0.66, 0.60), (0.73, 0.66), (0.84, 0.69), (0.88, 0.74), (0.84, 0.79),
             (0.73, 0.78), (0.64, 0.72), (0.57, 0.64), (0.50, 0.55), (0.44, 0.47), (0.36, 0.41), (0.28, 0.37), (0.18, 0.34), (0.10, 0.28)]
    m.poly(italy, fill=land_fill, outline=coast, width=4.0)
    m.poly([(0.46, 0.83), (0.56, 0.785), (0.63, 0.80), (0.57, 0.89), (0.48, 0.90)], fill=land_fill, outline=coast, width=3.0)
    m.poly([(0.25, 0.62), (0.29, 0.58), (0.32, 0.64), (0.30, 0.74), (0.26, 0.72)], fill=land_fill, outline=coast, width=3.0)
    m.poly([(0.27, 0.48), (0.30, 0.45), (0.325, 0.50), (0.305, 0.57), (0.28, 0.55)], fill=land_fill, outline=coast, width=3.0)
    balkans = [(0.73, 0.15), (0.93, 0.09), (0.97, 0.24), (0.95, 0.52), (0.86, 0.66), (0.78, 0.58), (0.70, 0.46), (0.66, 0.38),
               (0.72, 0.32), (0.80, 0.35), (0.88, 0.32), (0.86, 0.26), (0.76, 0.21)]
    m.poly(balkans, fill=(26, 34, 32, 216), outline=(180, 160, 112, 150), width=3.0)
    m.poly([(0.02, 0.92), (0.20, 0.88), (0.40, 0.92), (0.43, 0.985), (0.02, 0.985)], fill=(26, 32, 30, 210), outline=(180, 160, 112, 120), width=2.5)
    # mountains hachures in the Alps
    rng = random.Random(4)
    for _ in range(46):
        t = rng.random()
        x = 0.10 + t * 0.66
        y = 0.115 + 0.10 * abs(math.sin(t * math.pi * 1.15)) + rng.uniform(0.0, 0.035)
        m.line([(x, y), (x + 0.012, y - 0.018), (x + 0.022, y)], fill=(196, 175, 124, 110), width=2.2)
    # rivers
    riv = (96, 164, 206, 175)
    m.line([(0.24, 0.305), (0.32, 0.302), (0.40, 0.312), (0.50, 0.326), (0.61, 0.345)], riv, 3.2)
    m.line([(0.50, 0.51), (0.502, 0.555), (0.515, 0.60)], riv, 2.6)
    m.line([(0.53, 0.26), (0.548, 0.31), (0.61, 0.348)], riv, 2.6)
    # sea labels
    m.text(0.185, 0.455, "LIGURIAN SEA", kind="sans", px=15, fill=(118, 160, 178, 165), spacing=2.2)
    m.text(0.595, 0.455, "ADRIATIC SEA", kind="sans", px=15, fill=(118, 160, 178, 165), spacing=2.2)
    m.text(0.345, 0.60, "TYRRHENIAN SEA", kind="sans", px=14, fill=(118, 160, 178, 140), spacing=2.0)
    m.text(0.338, 0.148, "T H E   A L P S", kind="serif_i", px=19, fill=(224, 205, 164, 150))
    # cities
    for key, (x, y) in ITALY_NODES.items():
        if key in ("lodi", "arcole", "rivoli"):
            m.halo(x, y, 14, (230, 182, 92), 70)
            m.dot(x, y, 6, fill=(250, 222, 160, 255))
            continue
        m.dot(x, y, 4.2, fill=(240, 216, 164, 220))
    # baked city dots for non-battle places
    for x, y in ((0.500, 0.505), (0.520, 0.620), (0.610, 0.720), (0.615, 0.335), (0.862, 0.163)):
        m.dot(x, y, 3.8, fill=(228, 204, 154, 200))
    labels = [
        ("GENOA", 0.238, 0.402, "right"), ("MONTENOTTE", 0.305, 0.302, "center"), ("MILAN", 0.385, 0.262, "center"),
        ("MANTUA", 0.490, 0.374, "left"), ("BOLOGNA", 0.490, 0.452, "left"), ("FLORENCE", 0.520, 0.512, "left"),
        ("ROME", 0.540, 0.626, "left"), ("NAPLES", 0.632, 0.738, "left"), ("VENICE", 0.632, 0.322, "left"),
        ("LEOBEN", 0.684, 0.207, "left"), ("CAMPO FORMIO", 0.714, 0.300, "left"), ("VIENNA", 0.862, 0.176, "center"),
    ]
    for txt, x, y, anchor in labels:
        m.text(x, y, txt, kind="sans_b", px=15 if len(txt) < 9 else 13, fill=(238, 228, 208, 228),
               anchor=("m" if anchor == "center" else ("r" if anchor == "right" else "l")) + "a", spacing=0.6)
    m.text(0.862, 0.128, "★", kind="sans_b", px=19, fill=(255, 214, 128, 240), anchor="ma")
    m.title("THE ITALIAN CAMPAIGN · 1796–97", "BONAPARTE'S ARMY OF ITALY · SCHEMATIC")
    m.text(0.955, 0.958, "NOT TO SCALE", kind="sans", px=13, fill=(168, 154, 128, 190), anchor="ra", spacing=1.4)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    m.finish().save(out_png, optimize=True)


# ---------------------------------------------------------------------------
# Map art: Austerlitz tactical scheme
# ---------------------------------------------------------------------------
def make_map_austerlitz(out_png: Path, W: int = 1200, H: int = 678) -> None:
    m = MapCanvas(W, H, seed=23, radius=24)
    # gentle slope shading + forests
    m.poly([(0.63, 0.54), (0.71, 0.56), (0.75, 0.66), (0.69, 0.73), (0.61, 0.68), (0.59, 0.60)], fill=(20, 35, 27, 170),
           outline=(84, 122, 86, 90), width=2.0, glow=False)
    for k in range(14):
        cx = 0.61 + 0.10 * (k % 4) / 3 + 0.012 * (k // 4)
        cy = 0.59 + 0.095 * ((k % 4) / 3)
        m.dot(cx + 0.04, cy, 7, fill=(38, 68, 48, 120))
    # Goldbach stream
    stream = [(0.300, 0.105), (0.288, 0.23), (0.305, 0.36), (0.292, 0.49), (0.315, 0.61), (0.338, 0.74), (0.360, 0.88)]
    m.line(stream, (92, 162, 206, 205), 4.0)
    m.line([(0.360, 0.62), (0.322, 0.66), (0.315, 0.70)], (92, 162, 206, 165), 2.6)
    m.text(0.310, 0.196, "GOLDBACH", kind="serif_i", px=16, fill=(126, 174, 204, 190), spacing=1.0)
    # roads
    road = (222, 192, 128, 105)
    m.line([(0.06, 0.16), (0.22, 0.25), (0.36, 0.35), (0.50, 0.32), (0.64, 0.29), (0.82, 0.27), (0.97, 0.30)], road, 3.0, dash=(18, 12))
    m.line([(0.50, 0.315), (0.54, 0.48), (0.63, 0.60), (0.80, 0.70), (0.97, 0.76)], road, 3.0, dash=(18, 12))
    m.line([(0.295, 0.25), (0.31, 0.44), (0.37, 0.62), (0.40, 0.88)], road, 2.4, dash=(16, 14))
    # Pratzen heights
    pratzen = [(0.385, 0.425), (0.415, 0.355), (0.475, 0.315), (0.545, 0.300), (0.610, 0.330), (0.650, 0.395),
               (0.630, 0.462), (0.570, 0.497), (0.495, 0.495), (0.425, 0.470)]
    m.halo(0.512, 0.400, 90, (210, 158, 76), 36)
    m.poly(pratzen, fill=(80, 66, 38, 215), outline=(238, 192, 108, 215), width=4.0)
    # hachures around plateau
    for a in range(0, 360, 18):
        ax = 0.512 + math.cos(math.radians(a)) * 0.128
        ay = 0.402 + math.sin(math.radians(a)) * 0.092
        bx = 0.512 + math.cos(math.radians(a)) * 0.146
        by = 0.402 + math.sin(math.radians(a)) * 0.108
        m.line([(ax, ay), (bx, by)], (236, 190, 110, 105), 2.4)
    m.text(0.512, 0.376, "PRATZEN", kind="serif_b", px=22, fill=(255, 224, 158, 245), anchor="ma", spacing=2.2)
    m.text(0.512, 0.425, "HEIGHTS", kind="sans_b", px=13, fill=(242, 210, 150, 210), anchor="ma", spacing=2.6)
    # Santon
    m.poly([(0.18, 0.27), (0.24, 0.22), (0.29, 0.27), (0.26, 0.34), (0.20, 0.33)], fill=(54, 58, 42, 190), outline=(180, 166, 118, 120), width=2.2, glow=False)
    m.text(0.174, 0.286, "SANTON", kind="sans_b", px=12, fill=(206, 194, 164, 190), anchor="ra", spacing=1.6)
    # villages
    villages = [("SCHLAPANITZ", 0.295, 0.262, "la", 0.012, 0.020), ("PUNTOWITZ", 0.300, 0.470, "ra", -0.02, -0.02),
                ("KOBELNITZ", 0.398, 0.612, "ra", -0.02, 0.03), ("TELNITZ", 0.350, 0.755, "ra", -0.015, 0.04),
                ("SOKOLNITZ", 0.452, 0.722, "ma", 0.0, 0.055), ("GIRZIKOWITZ", 0.512, 0.575, "ma", 0.005, 0.045),
                ("AUSTERLITZ", 0.838, 0.735, "ma", 0.0, 0.055)]
    for name, x, y, anchor, dx, dy in villages:
        m.dot(x, y, 6, fill=(238, 222, 186, 245), outline=(30, 30, 28, 240), width=2.0)
        m.text(x + dx, y + dy, name, kind="sans_b", px=13, fill=(230, 219, 198, 225), anchor=anchor, spacing=0.7)
    m.text(0.735, 0.305, "RUSSIAN GUARD", kind="sans_b", px=12, fill=(186, 204, 232, 190), anchor="ma", spacing=1.3)
    # legend, title, scale note
    m.title("THE PRATZEN PLAN · 2 DECEMBER 1805", "SCHEMATIC · MOVEMENT ARROWS ARE LIVE ANIMATION")
    m.legend([("FRENCH", (230, 182, 92)), ("ALLIES", (142, 170, 208))], x=0.045, y=0.925)
    m.text(0.955, 0.945, "NOT TO SCALE", kind="sans", px=13, fill=(168, 154, 128, 185), anchor="ra", spacing=1.4)
    # compass rose top right
    cx, cy = 0.928 * m.w, 0.125 * m.h
    m.d.ellipse([cx - 46, cy - 46, cx + 46, cy + 46], outline=(230, 190, 112, 150), width=3)
    m.d.polygon([(cx, cy - 46), (cx + 12, cy - 8), (cx, cy), (cx - 12, cy - 8)], fill=(238, 202, 130, 220))
    m.d.polygon([(cx, cy + 46), (cx - 12, cy + 8), (cx, cy), (cx + 12, cy + 8)], fill=(110, 136, 166, 190))
    m.text(0.928, 0.048, "N", kind="serif_b", px=20, fill=(244, 218, 164, 230), anchor="ma")
    out_png.parent.mkdir(parents=True, exist_ok=True)
    m.finish().save(out_png, optimize=True)


# ---------------------------------------------------------------------------
# Map art: Europe 1810
# ---------------------------------------------------------------------------
def make_map_europe(out_png: Path, W: int = 1200, H: int = 900) -> None:
    m = MapCanvas(W, H, seed=37)
    ink_l = (30, 38, 36, 230)
    fr = (74, 58, 30, 230)
    fr_line = (238, 192, 104, 220)
    sat = (52, 44, 28, 225)
    sat_line = (216, 176, 106, 175)
    foe = (28, 42, 56, 228)
    foe_line = (136, 166, 206, 190)
    neu = (30, 34, 34, 214)
    neu_line = (156, 148, 126, 140)
    # British Isles (foe / steel)
    m.poly([(0.235, 0.285), (0.272, 0.258), (0.300, 0.285), (0.302, 0.355), (0.282, 0.425), (0.252, 0.412), (0.235, 0.345)], fill=foe, outline=foe_line, width=3.4)
    m.poly([(0.165, 0.305), (0.195, 0.285), (0.212, 0.325), (0.196, 0.365), (0.170, 0.350)], fill=foe, outline=foe_line, width=3.0)
    # Iberia: Spain (satellite, amber), Portugal (foe strip)
    m.poly([(0.115, 0.630), (0.190, 0.588), (0.265, 0.612), (0.305, 0.675), (0.290, 0.760), (0.235, 0.820), (0.165, 0.800), (0.118, 0.735)],
           fill=(72, 42, 32, 228), outline=(214, 108, 96, 210), width=3.4)
    m.poly([(0.080, 0.660), (0.112, 0.640), (0.132, 0.715), (0.112, 0.790), (0.083, 0.768)], fill=foe, outline=foe_line, width=2.6)
    # France + Low Countries + Rhineland + Italy + Illyria (direct empire)
    m.poly([(0.262, 0.452), (0.322, 0.392), (0.392, 0.394), (0.432, 0.445), (0.425, 0.535), (0.385, 0.620), (0.310, 0.632), (0.258, 0.575), (0.232, 0.510)],
           fill=fr, outline=fr_line, width=4.0)
    m.poly([(0.355, 0.322), (0.425, 0.300), (0.476, 0.336), (0.478, 0.412), (0.440, 0.452), (0.394, 0.410), (0.356, 0.384)],
           fill=fr, outline=fr_line, width=3.2)
    m.poly([(0.442, 0.560), (0.478, 0.538), (0.520, 0.565), (0.548, 0.630), (0.588, 0.688), (0.598, 0.742), (0.572, 0.776), (0.530, 0.722), (0.486, 0.658), (0.446, 0.614)],
           fill=fr, outline=fr_line, width=3.2)
    m.poly([(0.498, 0.512), (0.540, 0.494), (0.572, 0.528), (0.552, 0.588), (0.512, 0.585), (0.494, 0.550)],
           fill=fr, outline=fr_line, width=2.8)
    # Confederation of the Rhine / Switzerland / Bavaria satellites
    m.poly([(0.452, 0.300), (0.520, 0.288), (0.558, 0.335), (0.562, 0.430), (0.520, 0.520), (0.470, 0.512), (0.454, 0.440), (0.446, 0.370)],
           fill=sat, outline=sat_line, width=3.2)
    # Duchy of Warsaw
    m.poly([(0.556, 0.365), (0.625, 0.350), (0.664, 0.410), (0.604, 0.456), (0.560, 0.425)], fill=sat, outline=sat_line, width=2.8)
    # Naples (satellite)
    m.poly([(0.565, 0.730), (0.610, 0.722), (0.640, 0.765), (0.608, 0.800), (0.566, 0.790)], fill=sat, outline=sat_line, width=2.6)
    # Prussia (reduced)
    m.poly([(0.512, 0.262), (0.598, 0.232), (0.644, 0.285), (0.636, 0.346), (0.560, 0.368), (0.516, 0.330)], fill=foe, outline=(120, 146, 176, 150), width=2.8)
    # Austrian Empire
    m.poly([(0.560, 0.462), (0.646, 0.430), (0.716, 0.470), (0.712, 0.546), (0.650, 0.598), (0.586, 0.586), (0.548, 0.530)],
           fill=neu, outline=neu_line, width=2.8)
    # Russian Empire
    m.poly([(0.664, 0.102), (0.945, 0.066), (0.974, 0.260), (0.964, 0.540), (0.884, 0.648), (0.806, 0.632), (0.742, 0.572), (0.724, 0.472), (0.668, 0.392), (0.644, 0.300), (0.642, 0.200)],
           fill=foe, outline=(128, 158, 198, 185), width=3.4)
    # Scandinavia
    m.poly([(0.398, 0.120), (0.444, 0.072), (0.472, 0.145), (0.462, 0.245), (0.422, 0.236)], fill=neu, outline=neu_line, width=2.6)
    m.poly([(0.486, 0.062), (0.566, 0.054), (0.582, 0.168), (0.528, 0.222), (0.486, 0.172)], fill=neu, outline=neu_line, width=2.6)
    # Ottoman Empire / Balkans + Anatolia
    m.poly([(0.650, 0.688), (0.762, 0.652), (0.900, 0.662), (0.952, 0.768), (0.852, 0.848), (0.712, 0.840), (0.622, 0.764)],
           fill=(28, 32, 30, 210), outline=(146, 138, 118, 130), width=2.8)
    # North Africa
    m.poly([(0.150, 0.930), (0.360, 0.892), (0.610, 0.906), (0.730, 0.955), (0.690, 0.995), (0.120, 0.995)], fill=(28, 32, 30, 200), outline=(146, 138, 118, 115), width=2.5)
    # sea labels
    m.text(0.085, 0.470, "ATLANTIC", kind="sans", px=14, fill=(116, 156, 178, 155), spacing=2.2)
    m.text(0.394, 0.842, "MEDITERRANEAN SEA", kind="sans", px=14, fill=(116, 156, 178, 145), spacing=2.0)
    # labels
    labels = [
        ("FRENCH EMPIRE", 0.322, 0.520, "serif_b", 21, (255, 222, 150, 245)), ("SPAIN", 0.198, 0.700, "serif_b", 17, (246, 176, 128, 235)),
        ("PORTUGAL", 0.102, 0.824, "sans_b", 10, (170, 195, 226, 205)), ("BRITAIN", 0.266, 0.372, "sans_b", 12, (186, 206, 234, 225)),
        ("CONF. OF THE RHINE", 0.506, 0.438, "sans_b", 12, (238, 206, 146, 225)), ("PRUSSIA", 0.578, 0.302, "sans_b", 12, (190, 204, 224, 215)),
        ("WARSAW", 0.604, 0.416, "sans_b", 10, (236, 204, 148, 220)), ("AUSTRIA", 0.630, 0.520, "sans_b", 13, (222, 208, 178, 215)),
        ("RUSSIAN EMPIRE", 0.838, 0.318, "serif_b", 21, (180, 202, 232, 228)), ("OTTOMANS", 0.770, 0.756, "sans_b", 12, (196, 186, 160, 180)),
        ("DENMARK", 0.438, 0.172, "sans_b", 9, (210, 196, 166, 185)), ("SWEDEN", 0.532, 0.132, "sans_b", 9, (210, 196, 166, 185)),
        ("ITALY", 0.516, 0.620, "sans_b", 9, (246, 218, 158, 215)), ("NAPLES", 0.602, 0.762, "sans_b", 8, (236, 208, 150, 210)),
        ("ILLYRIA", 0.532, 0.562, "sans_b", 8, (238, 208, 150, 205)),
    ]
    for txt, x, y, kind, px, col in labels:
        m.text(x, y, txt, kind=kind, px=px, fill=col, anchor="ma", spacing=0.8 if kind.startswith("sans") else 0.5)
    for key, (x, y) in EUROPE_DOTS.items():
        m.dot(x, y, 5.5, fill=(255, 232, 178, 250), outline=(20, 20, 20, 235), width=2.0)
    m.title("EUROPE · c. 1810", "FRENCH EMPIRE, SATELLITES & ALLIANCES · SCHEMATIC")
    m.legend([("FRENCH EMPIRE", (230, 182, 92)), ("SATELLITES", (204, 162, 96)), ("COALITION / FOE", (136, 166, 206))], x=0.045, y=0.948)
    m.text(0.955, 0.952, "NOT TO SCALE", kind="sans", px=13, fill=(168, 154, 128, 185), anchor="ra", spacing=1.4)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    m.finish().save(out_png, optimize=True)


# ---------------------------------------------------------------------------
# Map art: Russia 1812
# ---------------------------------------------------------------------------
def make_map_russia(out_png: Path, W: int = 1200, H: int = 900) -> None:
    m = MapCanvas(W, H, seed=41)
    # land base (most of map) with sea cut-outs drawn as water on top
    land = (28, 36, 32, 234)
    coast = (216, 178, 110, 185)
    m.poly([(0.02, 0.03), (0.98, 0.03), (0.98, 0.90), (0.84, 0.90), (0.72, 0.82), (0.56, 0.86), (0.38, 0.82), (0.22, 0.86), (0.02, 0.80)],
           fill=land, outline=(188, 160, 108, 120), width=3.0)
    # Baltic Sea / Gulf of Finland
    m.poly([(0.04, 0.04), (0.26, 0.04), (0.30, 0.12), (0.25, 0.19), (0.18, 0.17), (0.13, 0.23), (0.06, 0.22), (0.03, 0.14)], fill=(7, 22, 31, 240), outline=(110, 160, 186, 170), width=3.0)
    # Black Sea + Sea of Azov
    m.poly([(0.14, 0.83), (0.30, 0.80), (0.44, 0.83), (0.52, 0.88), (0.44, 0.97), (0.20, 0.97), (0.12, 0.90)], fill=(7, 22, 31, 240), outline=(110, 160, 186, 150), width=2.6)
    m.poly([(0.50, 0.86), (0.60, 0.84), (0.64, 0.89), (0.56, 0.91)], fill=(7, 22, 31, 240), outline=(110, 160, 186, 130), width=2.2)
    # forests & marshes
    rng = random.Random(8)
    for _ in range(90):
        x, y = rng.uniform(0.10, 0.92), rng.uniform(0.16, 0.80)
        if 0.20 < y < 0.58 and x < 0.86:
            m.dot(x, y, rng.uniform(10, 25), fill=(18, 42, 30, rng.randint(35, 75)))
    # rivers
    riv = (92, 160, 204, 190)
    m.line([(0.105, 0.24), (0.115, 0.33), (0.125, 0.42), (0.105, 0.52)], riv, 3.6)
    m.line([(0.305, 0.08), (0.298, 0.19), (0.288, 0.30), (0.302, 0.41), (0.276, 0.55)], riv, 3.4)
    m.line([(0.555, 0.12), (0.505, 0.215), (0.425, 0.315), (0.365, 0.42), (0.325, 0.56), (0.296, 0.73), (0.270, 0.86)], riv, 3.6)
    m.line([(0.405, 0.11), (0.425, 0.20), (0.438, 0.28), (0.415, 0.36)], riv, 2.8)
    # St Petersburg marker (baked)
    m.dot(0.345, 0.108, 5.5, fill=(238, 212, 160, 235), outline=(20, 20, 18, 220), width=2.0)
    m.line([(0.735, 0.36), (0.790, 0.42), (0.845, 0.44), (0.900, 0.40)], riv, 2.8)
    # river labels
    m.text(0.056, 0.330, "NIEMEN", kind="serif_i", px=15, fill=(126, 172, 202, 195))
    m.text(0.230, 0.138, "BEREZINA", kind="serif_i", px=14, fill=(146, 184, 208, 200))
    m.text(0.328, 0.560, "DNIEPER", kind="serif_i", px=14, fill=(126, 172, 202, 180))
    m.text(0.462, 0.162, "DVINA", kind="serif_i", px=13, fill=(126, 172, 202, 170), anchor="ma")
    m.text(0.742, 0.565, "OKA", kind="serif_i", px=13, fill=(126, 172, 202, 170))
    # cities
    for key, (x, y) in RUSSIA_NODES.items():
        if key in ("moscow", "berezina", "borodino"):
            m.halo(x, y, 16 if key == "moscow" else 12, (230, 182, 92), 76)
            m.dot(x, y, 8 if key == "moscow" else 6, fill=(255, 224, 154, 255), outline=(30, 24, 14, 235), width=2.4)
        else:
            m.dot(x, y, 4.6, fill=(240, 216, 166, 228))
    labels = [
        ("KOVNO", 0.112, 0.414, "ra"), ("VILNA", 0.205, 0.354, "ma"), ("VITEBSK", 0.405, 0.262, "ma"),
        ("SMOLENSK", 0.502, 0.372, "la"), ("BORODINO", 0.660, 0.466, "la"), ("MOSCOW", 0.790, 0.384, "ma"),
        ("MALOYAROSLAVETS", 0.675, 0.610, "ma"), ("ORSHA", 0.376, 0.392, "la"), ("BEREZINA", 0.286, 0.282, "ma"),
        ("ST PETERSBURG", 0.366, 0.096, "la"), ("MINSK", 0.200, 0.510, "ma"),
    ]
    for txt, x, y, anchor in labels:
        big = txt in ("MOSCOW", "BORODINO", "BEREZINA")
        m.text(x, y, txt, kind="serif_b" if txt == "MOSCOW" else "sans_b", px=20 if txt == "MOSCOW" else (14 if big else (11 if txt == "ST PETERSBURG" else 12)),
               fill=(255, 228, 168, 242) if big else (232, 222, 202, 226), anchor=anchor, spacing=0.9 if big else 0.5)
    # seas labels
    m.text(0.095, 0.208, "BALTIC", kind="sans", px=13, fill=(112, 154, 178, 155), spacing=2.0)
    m.text(0.255, 0.915, "BLACK SEA", kind="sans", px=13, fill=(112, 154, 178, 155), spacing=2.0)
    m.title("THE RUSSIAN CAMPAIGN · 1812", "GOLD: ADVANCE · CRIMSON: RETREAT")
    m.legend([("ADVANCE", (230, 182, 92)), ("RETREAT", (214, 84, 78))], x=0.045, y=0.948)
    m.text(0.955, 0.952, "NOT TO SCALE", kind="sans", px=13, fill=(168, 154, 128, 185), anchor="ra", spacing=1.4)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    m.finish().save(out_png, optimize=True)


# ---------------------------------------------------------------------------
# Motion graphics (frame-accurate MP4)
# ---------------------------------------------------------------------------
def _render_aura(out_mp4: Path, variant: str = "hero", W: int = 960, H: int = 540, duration: float = 6.0, fps: int = 24) -> None:
    """Seamless looping imperial aura: rotating light rays, breathing gold glow, drifting embers."""
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    nx, ny = xx / (W - 1), yy / (H - 1)
    if variant == "hero":
        cx, cy = 0.755, 0.48
        ray_n, ray_strength = 9, 0.17
        glow_cols = [(cx, cy, 0.40, 0.58, "#E7B45A", 0.20), (0.16, 0.86, 0.36, 0.42, "#7C2B32", 0.12), (0.50, 0.0, 0.5, 0.3, "#152C46", 0.10)]
        ray_col = np.array([255, 203, 120], np.float32)
        top = np.array([4, 6, 11], np.float32)
        bot = np.array([10, 17, 27], np.float32)
        ember_cols = [(255, 214, 140), (255, 182, 92), (255, 238, 200)]
    else:
        cx, cy = 0.66, 0.46
        ray_n, ray_strength = 7, 0.15
        glow_cols = [(cx, cy, 0.42, 0.58, "#E7B45A", 0.18), (0.20, 0.9, 0.42, 0.45, "#8F2D34", 0.15), (0.85, 0.12, 0.34, 0.38, "#1B3350", 0.11)]
        ray_col = np.array([255, 196, 124], np.float32)
        top = np.array([5, 7, 13], np.float32)
        bot = np.array([17, 11, 15], np.float32)
        ember_cols = [(255, 212, 146), (236, 140, 96), (255, 236, 206)]
    g = (0.30 + 0.70 * (0.60 * ny + 0.40 * nx))[..., None]
    base = top[None, None, :] * (1 - g) + bot[None, None, :] * g
    for gx, gy, rx, ry, col, strength in glow_cols:
        d = ((nx - gx) / rx) ** 2 + ((ny - gy) / ry) ** 2
        m = np.exp(-d * 2.2) * strength
        c = np.array(hex_to_rgb(col), np.float32)
        base = base + c[None, None, :] * m[..., None]
    rng = np.random.default_rng(5 if variant == "hero" else 9)
    # static fine stars
    stars = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(stars)
    for _ in range(240):
        sx, sy = rng.integers(0, W), rng.integers(0, H)
        a = int(rng.integers(16, 62))
        rr = 0 if rng.random() < 0.8 else 1
        sd.ellipse([sx - rr, sy - rr, sx + rr, sy + rr], fill=(255, 228, 176, a) if rng.random() < 0.7 else (170, 198, 236, a))
    base_img = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8), "RGB").convert("RGBA")
    base_img = Image.alpha_composite(base_img, stars)
    # precompute angle and radius fields relative to glow centre
    dx = (nx - cx) * (W / H)
    dy = ny - cy
    rad = np.sqrt(dx * dx + dy * dy)
    ang = np.arctan2(dy, dx)
    glow_core = np.exp(-(rad / 0.30) ** 2)
    ray_fall = np.clip(1.0 - rad / 0.62, 0.0, 1.0) ** 1.5
    # embers
    n_emb = 74 if variant == "hero" else 64
    emb = []
    for i in range(n_emb):
        emb.append(dict(
            x0=float(rng.random()), y0=float(rng.random()), cycles=int(rng.integers(1, 3)),
            sway=float(rng.uniform(0.008, 0.040)), freq=int(rng.integers(1, 3)),
            ph=float(rng.uniform(0, 2 * math.pi)), size=float(rng.uniform(0.8, 2.6)),
            bright=float(rng.uniform(0.45, 1.0)), col=ember_cols[int(rng.integers(0, len(ember_cols)))],
        ))
    rng_v = np.random.default_rng(101 if variant == "hero" else 202)
    # periodic low-res smoke drift
    haze_phase = float(rng_v.uniform(0, 2 * math.pi))

    def draw(t: float) -> Image.Image:
        ph = (t / duration) % 1.0
        theta = 2.0 * math.pi * ph
        # rotating symmetric rays: full pattern rotates 2pi/ray_n per loop (seamless)
        rays = (0.5 + 0.5 * np.cos(ray_n * ang - theta)) ** 3.4
        rays2 = (0.5 + 0.5 * np.cos(ray_n * 2 * ang + 2 * theta + 0.8)) ** 5.0
        arr = np.asarray(base_img.convert("RGB")).astype(np.float32)
        add = (rays * ray_fall * (0.86 + 0.14 * math.sin(theta + 0.5)) * 1.0 + rays2 * ray_fall * 0.22) * ray_strength
        add += glow_core * (0.12 + 0.035 * math.sin(theta)) * (1.0 if variant == "hero" else 0.9)
        arr += ray_col[None, None, :] * add[..., None]
        img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB").convert("RGBA")
        # embers
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        od = ImageDraw.Draw(ov)
        halo = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        hd = ImageDraw.Draw(halo)
        for e in emb:
            x = (e["x0"] + e["sway"] * 4.0 * math.sin(2 * math.pi * e["freq"] * ph + e["ph"])) % 1.0
            y = (e["y0"] - e["cycles"] * ph) % 1.0
            if variant == "finale":
                y = (e["y0"] - e["cycles"] * ph * 0.75) % 1.0
            pulse = 0.55 + 0.45 * math.sin(theta * (1 + e["cycles"]) + e["ph"])
            a = int(255 * e["bright"] * (0.35 + 0.65 * pulse))
            px, py = x * W, y * H
            r = e["size"]
            col = e["col"]
            od.ellipse([px - r, py - r, px + r, py + r], fill=(*col, a))
            hd.ellipse([px - r * 4.2, py - r * 4.2, px + r * 4.2, py + r * 4.2], fill=(*col, int(a * 0.30)))
        halo = halo.filter(ImageFilter.GaussianBlur(4.5))
        img = Image.alpha_composite(img, halo)
        img = Image.alpha_composite(img, ov)
        # soft periodic haze band
        hz = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        zd = ImageDraw.Draw(hz)
        for k in range(3):
            cxk = (0.25 + 0.26 * k + 0.03 * math.sin(theta + k)) * W
            cyk = (0.55 + 0.10 * k + 0.02 * math.cos(theta + k * 1.7)) * H
            zd.ellipse([cxk - 230, cyk - 80, cxk + 230, cyk + 80], fill=(120, 104, 92, 12) if variant == "hero" else (150, 96, 86, 15))
        hz = hz.filter(ImageFilter.GaussianBlur(34))
        img = Image.alpha_composite(img, hz)
        # vignette + fine noise
        arr2 = np.asarray(img.convert("RGB")).astype(np.float32)
        vx, vy = (nx - 0.5) * 2, (ny - 0.5) * 2
        arr2 *= np.clip(1.07 - 0.30 * (vx * vx + vy * vy), 0, 1.1)[..., None]
        noise = rng_v.normal(0, 2.2, (H, W, 1)).astype(np.float32)
        arr2 += noise
        return Image.fromarray(np.clip(arr2, 0, 255).astype(np.uint8), "RGB")

    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    render_video(out_mp4, draw, duration, size=(W, H), fps=fps, crf=20, preset="fast")


def _render_waterloo_loop(out_mp4: Path, W: int = 960, H: int = 540, duration: float = 6.0, fps: int = 24) -> None:
    """Ken-burns breathing painting + rain streaks, drifting smoke, distant muzzle glow, dark left third."""
    raw = Image.open(_raw_file("waterloo")).convert("RGB")
    # high-quality cover crop with margin for breathing zoom
    SW, SH = 1056, 594
    src = _cover_crop(raw, SW, SH, (0.50, 0.48), 1.03)
    src = _grade(src, brightness=1.10, sat=1.04, contrast=1.08, warm=1.04, accent=GOLD, accent_gain=0.06, vignette=0.30, bottom=0.0)
    src_arr = np.asarray(src).astype(np.float32)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    nx, ny = xx / (W - 1), yy / (H - 1)
    # left/bottom cinematic gradient overlay (for type contrast)
    bg0 = np.array(hex_to_rgb("#04060B"), np.float32)
    a_left = np.clip((0.66 - nx) / 0.46, 0.0, 1.0) ** 1.25 * 0.93
    a_bot = np.clip((ny - 0.62) / 0.38, 0.0, 1.0) ** 1.3 * 0.66
    a_top = np.clip((0.12 - ny) / 0.12, 0.0, 1.0) ** 1.4 * 0.40
    overlay_a = np.clip(1.0 - (1.0 - a_left) * (1.0 - a_bot) * (1.0 - a_top), 0.0, 0.97)
    # rain
    rng = random.Random(1815)
    rain = [dict(x=float(rng.random()), y=float(rng.random()), cycles=int(rng.choice((2, 3, 3, 4))),
                 ln=float(rng.uniform(0.035, 0.075)), a=int(rng.uniform(35, 78)), slant=float(rng.uniform(0.012, 0.022)))
            for _ in range(74)]
    # precompute smoke sprites (quarter res)
    sw, sh = W // 4, H // 4
    def blob_sprite(rx: float, ry: float, col: tuple[int, int, int], alpha: int) -> Image.Image:
        sprite = Image.new("RGBA", (int(rx * 2) + 2, int(ry * 2) + 2), (0, 0, 0, 0))
        sd = ImageDraw.Draw(sprite)
        sd.ellipse([0, 0, rx * 2, ry * 2], fill=(*col, alpha))
        return sprite.filter(ImageFilter.GaussianBlur(max(4.0, min(rx, ry) * 0.55)))
    smoke_day = blob_sprite(160, 58, (190, 180, 160), 24)
    smoke_night = blob_sprite(150, 50, (96, 110, 128), 22)
    flash_ph = 0.62

    def draw(t: float) -> Image.Image:
        ph = (t / duration) % 1.0
        th = 2 * math.pi * ph
        # breathing crop window
        ox = 48 + 20 * math.sin(th)
        oy = 27 + 8 * math.sin(2 * th + 0.7)
        frame = src.crop((int(round(ox)), int(round(oy)), int(round(ox)) + W, int(round(oy)) + H))
        arr = np.asarray(frame).astype(np.float32)
        # distant muzzle/sky flash (periodic soft double pulse)
        pulse = (0.5 + 0.5 * math.sin(2 * th + flash_ph)) ** 7 + 0.5 * (0.5 + 0.5 * math.sin(3 * th + 1.1)) ** 9
        fx, fy = (0.66 * W, 0.33 * H)
        fall = np.exp(-(((xx - fx) / (0.24 * W)) ** 2 + ((yy - fy) / (0.20 * H)) ** 2))
        arr += (fall * (0.05 + 0.16 * pulse))[..., None] * np.array([255, 190, 110], np.float32)
        img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB").convert("RGBA")
        # drifting low smoke (quarter-res, soft)
        sm = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
        for k in range(2):
            cxk = int((0.30 + 0.38 * k + 0.08 * math.sin(th + k * 1.3)) * sw)
            cyk = int((0.64 + 0.05 * k + 0.025 * math.cos(th + k)) * sh)
            sp = smoke_day if k == 0 else smoke_night
            sm.alpha_composite(sp, (max(0, min(sw - sp.width, cxk - sp.width // 2)), max(0, min(sh - sp.height, cyk - sp.height // 2))))
        sm = sm.resize((W, H), Image.BILINEAR)
        img = Image.alpha_composite(img, sm)
        # rain streaks
        rn = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        rd = ImageDraw.Draw(rn)
        for r in rain:
            x = (r["x"] - 0.04 + r["cycles"] * ph * 0.045) % 1.08 - 0.04
            y = (r["y"] + r["cycles"] * ph) % 1.06 - 0.03
            x2 = x - r["slant"]
            y2 = y - r["ln"]
            rd.line([(x * W, y * H), (x2 * W, y2 * H)], fill=(196, 214, 232, r["a"]), width=1)
        img = Image.alpha_composite(img, rn)
        # type-contrast overlay + vignette
        arr2 = np.asarray(img.convert("RGB")).astype(np.float32)
        arr2 = arr2 * (1.0 - overlay_a[..., None]) + bg0[None, None, :] * overlay_a[..., None]
        vx, vy = (nx - 0.5) * 2, (ny - 0.5) * 2
        arr2 *= np.clip(1.06 - 0.20 * (vx * vx + vy * vy), 0, 1.08)[..., None]
        return Image.fromarray(np.clip(arr2, 0, 255).astype(np.uint8), "RGB")

    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    render_video(out_mp4, draw, duration, size=(W, H), fps=fps, crf=21, preset="fast")


# ---------------------------------------------------------------------------
# Orchestration
# ---------------------------------------------------------------------------
BG_FILES = ["hero", "prologue", "italy", "egypt", "brumaire", "marengo", "code", "austerlitz", "jena", "tilsit",
            "spain", "wagram", "borodino", "berezina", "leipzig", "france", "waterloo", "legacy"]


def art_png(name: str) -> Path:
    return ART / f"{name}.png"


def art_dims(name: str) -> tuple[int, int]:
    with Image.open(art_png(name)) as im:
        return im.size


def ensure_assets(force: bool = False) -> None:
    for d in (ASSETS, ART, MAPS, MOTION, SND):
        d.mkdir(parents=True, exist_ok=True)
    # backgrounds
    for mode in BG_FILES:
        p = ASSETS / f"bg_{mode}.jpg"
        if force or not p.exists():
            make_bg(p, mode)
    # art cards
    for name, spec in ART_SPECS.items():
        p = art_png(name)
        if force or not p.exists():
            make_art_card(spec, p)
    # painted full-height panel for slide 4 (Nile)
    p_nile = ASSETS / "panel_nile.jpg"
    if force or not p_nile.exists():
        make_panel_asset("nile", p_nile, 1100, 1217, (0.50, 0.47), 1.04, fade_left=0.27, fade_bottom=0.16, accent=GOLD, brightness=1.02, warm=1.03)
    # maps
    for fn, name, kw in ((make_map_italy, "map_italy.png", {}), (make_map_austerlitz, "map_austerlitz.png", {}),
                         (make_map_europe, "map_europe.png", {}), (make_map_russia, "map_russia.png", {})):
        p = MAPS / name
        if force or not p.exists():
            fn(p, **kw)
    # motion loops
    for fn, name, kw in ((_render_aura, "hero_aura.mp4", dict(variant="hero")),
                         (_render_aura, "finale_glow.mp4", dict(variant="finale")),
                         (_render_waterloo_loop, "waterloo_storm.mp4", {})):
        p = MOTION / name
        if force or not p.exists():
            fn(p, **kw)


if __name__ == "__main__":
    ensure_assets(force="--force" in sys.argv)
    print("Napoleon assets are ready in", ASSETS)
