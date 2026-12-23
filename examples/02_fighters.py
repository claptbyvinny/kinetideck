"""KinetiDeck cinematic showcase 02 — F-22 Raptor vs F-35 Lightning II vs Eurofighter Typhoon.

"THREE FIGHTERS. THREE PHILOSOPHIES."

A 12-slide editorial design deck built entirely with KinetiDeck:

* custom-generated background art (gradients, grid, glows, radar arcs)
* original stylised top-view aircraft silhouette illustrations (generated PNG)
* a generated radar-sweep motion graphic (motion.py -> MP4, autoplay/loop)
* native PowerPoint animations (wipes, fly, zoom, paths, pulses, scale,
  colour, paragraph-wide text effects, stagger, morph transitions)
* synthesized soundtrack per slide, cued from timeline labels + SFX

Run:
    .venv\\Scripts\\kd.exe build examples\\02_fighters.py --out out\\fighters.pptx --review
    .venv\\Scripts\\kd.exe review out\\fighters.pptx --out out\\fighters_review

Figures are approximate public estimates (see speaker notes on each slide).
"""
from __future__ import annotations

import math
import os
import random
from pathlib import Path
from typing import Any, Iterable, Sequence

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from kinetideck import Deck, Theme, path_arc, path_polyline
from kinetideck.constants import hex_to_rgb, mix, norm_hex
from kinetideck.motion import (
    advance, burst, draw_particles, ease_in_out_cubic, ease_out_cubic, keyframes,
    lerp, load_font, remap, render_motion_graphic, render_video,
)
from kinetideck.synth import SoundCue, make_soundtrack

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "out" / "fighters_assets"
ASSETS.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------------------
# Palette / theme
# ---------------------------------------------------------------------------
BG0, BG1 = "#050912", "#0B1728"
SURF, SURF2 = "#0D1B2E", "#13243C"
TEXT, MUTED = "#F2F7FF", "#8FA6C4"
CY, AM, RO = "#45E6FF", "#FFB547", "#FF6B9E"
VIOLET = "#9A8CFF"
ON_ACCENT = "#04101C"

TH = Theme(
    name="airpower", bg=BG0, bg2=BG1, surface=SURF, surface2=SURF2,
    text=TEXT, muted=MUTED, accents=(CY, AM, RO, VIOLET, "#B8FF6A"),
    font="Segoe UI", font_display="Bahnschrift", font_mono="Cascadia Mono",
    on_accent=ON_ACCENT, dark=True,
)
COL = {"f22": CY, "f35": AM, "tpy": RO}


# ===========================================================================
# ASSET GENERATION
# ===========================================================================
def _save_jpeg(arr: np.ndarray, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB").save(path, quality=92, subsampling=1, optimize=True)


def make_bg(path: Path, mode: str = "standard", W: int = 1600, H: int = 900) -> None:
    """Generate a subtle editorial background: gradient, glows, grid, arcs, noise."""
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    nx, ny = xx / (W - 1), yy / (H - 1)
    c0, c1 = np.array(hex_to_rgb(BG0), np.float32), np.array(hex_to_rgb(BG1), np.float32)
    g = (0.35 + 0.65 * (0.62 * ny + 0.38 * nx))[..., None]
    arr = c0 * (1 - g) + c1 * g

    def glow(cx: float, cy: float, rx: float, ry: float, color: str, strength: float) -> None:
        nonlocal arr
        d = ((nx - cx) / rx) ** 2 + ((ny - cy) / ry) ** 2
        m = np.exp(-d * 2.4) * strength
        col = np.array(hex_to_rgb(color), np.float32)
        arr = arr + col[None, None, :] * m[..., None]

    # mode-specific glows
    if mode in ("hero", "bets", "verdict", "dna", "compare"):
        glow(0.80, 0.36, 0.42, 0.60, CY, 0.085 if mode != "hero" else 0.11)
        glow(0.90, 0.70, 0.36, 0.46, RO, 0.075)
        glow(0.60, 0.80, 0.42, 0.40, AM, 0.07)
    if mode in ("f22", "f35", "tpy"):
        col = {"f22": CY, "f35": AM, "tpy": RO}[mode]
        if mode in ("f22", "tpy"):
            glow(0.79, 0.50, 0.34, 0.64, col, 0.16)
            glow(0.10, 0.95, 0.36, 0.38, col, 0.05)
        else:
            glow(0.22, 0.50, 0.36, 0.66, col, 0.16)
            glow(0.92, 0.94, 0.32, 0.36, col, 0.05)
    if mode == "lineup":
        glow(0.16, 0.48, 0.22, 0.55, CY, 0.10)
        glow(0.50, 0.48, 0.22, 0.55, AM, 0.09)
        glow(0.84, 0.48, 0.22, 0.55, RO, 0.10)
    if mode == "modes":
        glow(0.28, 0.50, 0.34, 0.62, CY, 0.11)
        glow(0.28, 0.82, 0.34, 0.34, AM, 0.07)
        glow(0.76, 0.50, 0.32, 0.62, RO, 0.12)
    if mode == "timeline":
        glow(0.50, 0.55, 0.62, 0.24, CY, 0.06)
        glow(0.20, 0.55, 0.22, 0.40, CY, 0.055)
        glow(0.95, 0.80, 0.22, 0.30, RO, 0.06)
        glow(0.52, 0.92, 0.30, 0.22, AM, 0.05)
    if mode == "outro":
        glow(0.50, 0.20, 0.55, 0.45, VIOLET, 0.08)
        glow(0.25, 0.86, 0.30, 0.36, CY, 0.10)
        glow(0.50, 0.92, 0.28, 0.34, AM, 0.085)
        glow(0.78, 0.86, 0.30, 0.36, RO, 0.10)

    base = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB").convert("RGBA")
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)

    # fine technical grid
    step = 48
    for x in range(0, W + 1, step):
        a = 20 if x % (step * 4) else 34
        d.line([(x, 0), (x, H)], fill=(150, 190, 235, a), width=1)
    for y in range(0, H + 1, step):
        a = 20 if y % (step * 4) else 34
        d.line([(0, y), (W, y)], fill=(150, 190, 235, a), width=1)

    # radar rings / arcs
    if mode in ("hero", "f22", "f35", "tpy", "outro", "modes"):
        cx = W * (0.79 if mode in ("hero", "f22", "tpy") else 0.21 if mode == "f35" else 0.5)
        cy = H * 0.5
        for r in (170, 270, 380, 500, 640):
            d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(140, 205, 255, 26), width=2)
        d.line([(cx - 660, cy), (cx + 660, cy)], fill=(140, 205, 255, 22), width=1)
        d.line([(cx, cy - 430), (cx, cy + 430)], fill=(140, 205, 255, 22), width=1)
    if mode in ("dna", "compare", "lineup"):
        for cxr in (0.17, 0.5, 0.83):
            cx, cy = W * cxr, H * 0.52
            for r in (150, 260, 390):
                d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(150, 195, 245, 18), width=2)

    # diagonal hatch accents in corners
    if mode in ("hero", "bets", "verdict", "outro"):
        for k in range(26):
            x0 = W - 260 + k * 14
            d.line([(x0, 0), (x0 + 180, 180)], fill=(170, 215, 255, 14), width=1)
        for k in range(18):
            y0 = H - 180 + k * 12
            d.line([(0, y0), (160, y0 + 160)], fill=(170, 215, 255, 12), width=1)

    # horizontal hairline at 1/3 and 2/3 faint
    for yy_frac in (0.333, 0.667):
        d.line([(0, int(H * yy_frac)), (W, int(H * yy_frac))], fill=(170, 210, 255, 16), width=1)

    base = Image.alpha_composite(base, ov).convert("RGB")
    out = np.asarray(base).astype(np.float32)

    # noise + vignette
    rng = np.random.default_rng(7)
    out += rng.normal(0, 2.1, out.shape).astype(np.float32)
    vx, vy = (nx - 0.5) * 2, (ny - 0.5) * 2
    vig = np.clip(1.08 - 0.24 * (vx * vx + vy * vy), 0.0, 1.1)[..., None]
    out *= vig
    _save_jpeg(out, path)


# ---------------------------------------------------------------------------
# Aircraft silhouettes (original stylised top-view technical illustrations)
# ---------------------------------------------------------------------------
# Coordinates: x = half-width in units of aircraft length, y = 0 (nose) .. 1 (tail)
SPECS: dict[str, dict[str, Any]] = {
    "f22": {
        "half": [(0.0, 0.004), (0.028, 0.014), (0.080, 0.032), (0.166, 0.050), (0.252, 0.078),
                 (0.305, 0.125), (0.336, 0.165), (0.352, 0.205), (0.700, 0.359), (0.746, 0.354),
                 (0.840, 0.180), (0.905, 0.158), (0.975, 0.132), (1.000, 0.108), (0.990, 0.040),
                 (0.940, 0.030), (0.930, 0.022), (0.930, 0.0)],
        "tails": [[(0.105, 0.640), (0.205, 0.860), (0.168, 0.878), (0.078, 0.680)]],
        "stabs": [],
        "canards": [],
        "fins": [],
        "nozzles": [[(0.028, 0.925), (0.132, 0.938), (0.112, 1.000), (0.018, 0.988)]],
        "nozzle_glow": [((0.036, 0.955), (0.114, 0.965), (0.100, 0.994), (0.030, 0.984))],
        "canopy": [(0.0, 0.172), (0.020, 0.196), (0.034, 0.256), (0.030, 0.326), (0.014, 0.386), (0.0, 0.398)],
        "line_hi": [((0.352, 0.205), (0.700, 0.359)), ((0.746, 0.354), (0.840, 0.180))],
        "lines": [[(0.300, 0.140), (0.242, 0.200), (0.255, 0.310), (0.300, 0.365)],
                  [(0.175, 0.600), (0.150, 0.820)], [(0.230, 0.520), (0.520, 0.520)]],
        "spine": [(0.0, 0.40), (0.0, 0.93)],
        "center_nozzle": False,
    },
    "f35": {
        "half": [(0.0, 0.004), (0.030, 0.015), (0.080, 0.033), (0.165, 0.056), (0.255, 0.086),
                 (0.315, 0.126), (0.352, 0.172), (0.368, 0.215), (0.520, 0.335), (0.615, 0.340),
                 (0.705, 0.245), (0.740, 0.195), (0.840, 0.175), (0.935, 0.140), (0.990, 0.105),
                 (1.000, 0.078), (0.990, 0.040), (0.955, 0.020), (0.930, 0.0)],
        "tails": [[(0.100, 0.555), (0.192, 0.800), (0.155, 0.822), (0.072, 0.600)]],
        "stabs": [[(0.128, 0.705), (0.300, 0.815), (0.282, 0.872), (0.105, 0.800)]],
        "canards": [],
        "fins": [],
        "nozzles": [],
        "nozzle_glow": [],
        "center_nozzle": True,
        "nozzle_poly": [(-0.078, 0.938), (0.078, 0.938), (0.070, 1.000), (-0.070, 1.000)],
        "nozzle_inner": [(-0.054, 0.960), (0.054, 0.960), (0.048, 0.994), (-0.048, 0.994)],
        "canopy": [(0.0, 0.190), (0.024, 0.214), (0.038, 0.280), (0.032, 0.346), (0.014, 0.386), (0.0, 0.397)],
        "line_hi": [((0.368, 0.215), (0.520, 0.335)), ((0.615, 0.340), (0.705, 0.245))],
        "lines": [[(0.312, 0.150), (0.270, 0.220), (0.288, 0.330)],
                  [(0.160, 0.440), (0.185, 0.625)], [(0.235, 0.480), (0.430, 0.520)]],
        "spine": [(0.0, 0.40), (0.0, 0.93)],
    },
    "tpy": {
        "half": [(0.0, 0.004), (0.025, 0.013), (0.050, 0.032), (0.085, 0.048), (0.165, 0.055),
                 (0.250, 0.062), (0.340, 0.074), (0.420, 0.100), (0.775, 0.342), (0.855, 0.342),
                 (0.900, 0.180), (0.935, 0.140), (0.985, 0.112), (1.000, 0.080), (0.985, 0.035),
                 (0.960, 0.015), (0.945, 0.0)],
        "tails": [],
        "stabs": [],
        "canards": [[(0.048, 0.265), (0.155, 0.338), (0.160, 0.368), (0.050, 0.372)]],
        "fins": [[(0.0, 0.600), (0.020, 0.622), (0.027, 0.870), (0.018, 0.930), (0.0, 0.930)]],
        "nozzles": [[(0.018, 0.925), (0.112, 0.938), (0.098, 1.000), (0.018, 0.990)]],
        "nozzle_glow": [((0.030, 0.955), (0.098, 0.965), (0.088, 0.994), (0.026, 0.986))],
        "canopy": [(0.0, 0.152), (0.020, 0.174), (0.030, 0.240), (0.026, 0.310), (0.012, 0.356), (0.0, 0.366)],
        "line_hi": [((0.420, 0.100), (0.775, 0.342)), ((0.855, 0.342), (0.900, 0.180))],
        "lines": [[(0.320, 0.115), (0.245, 0.175), (0.255, 0.260)],
                  [(0.170, 0.400), (0.190, 0.600)], [(0.250, 0.480), (0.560, 0.540)]],
        "spine": [(0.0, 0.38), (0.0, 0.93)],
        "center_nozzle": False,
    },
}


def _mir(half: Sequence[tuple[float, float]], P) -> list[tuple[float, float]]:
    right = [P(x, y, 1) for x, y in half]
    left = [P(x, y, -1) for x, y in reversed(half)]
    return right + left


def _mirrored_seq(pts: Sequence[tuple[float, float]], P) -> list[tuple[float, float]]:
    return [P(x, y, 1) for x, y in pts] + [P(x, y, -1) for x, y in reversed(pts)]


def make_silhouette(kind: str, accent: str, out_png: Path, *, ghost: bool = False,
                    W: int = 800, H: int = 1100) -> None:
    """Generate a stylised top-view aircraft silhouette PNG (transparent)."""
    spec = SPECS[kind]
    SS = 2
    Ws, Hs = W * SS, H * SS
    L = 0.84 * Hs
    top = 0.08 * Hs
    cx = Ws / 2

    def P(x: float, y: float, side: int = 1) -> tuple[float, float]:
        return (cx + side * x * L, top + y * L)

    canvas = Image.new("RGBA", (Ws, Hs), (0, 0, 0, 0))
    main_poly = _mir([(x, y) for (y, x) in spec["half"]], P)

    # body mask + gradient
    body_mask = Image.new("L", (Ws, Hs), 0)
    ImageDraw.Draw(body_mask).polygon(main_poly, fill=255)

    # gradient body
    yyr = np.linspace(0, 1, Hs)[:, None, None]
    top_c = np.array(hex_to_rgb(mix("#1E3754", accent, 0.20 if not ghost else 0.10)), np.float32)
    bot_c = np.array(hex_to_rgb(mix("#07111D", accent, 0.04)), np.float32)
    grad = (top_c * (1 - yyr) + bot_c * yyr) * np.ones((Hs, Ws, 1), np.float32)
    grad_img = Image.fromarray(np.clip(grad, 0, 255).astype(np.uint8), "RGB").convert("RGBA")

    if ghost:
        # faint line-art version for background texture
        ghost_body = Image.new("RGBA", (Ws, Hs), (0, 0, 0, 0))
        gcol = hex_to_rgb(accent)
        ghost_body.paste(Image.new("RGBA", (Ws, Hs), (*gcol, 22)), (0, 0), body_mask)
        canvas = Image.alpha_composite(canvas, ghost_body)
        d = ImageDraw.Draw(canvas)
        d.line(main_poly + [main_poly[0]], fill=(*gcol, 86), width=4 * SS, joint="curve")
        for key in ("tails", "stabs", "canards", "fins"):
            for poly in spec.get(key, []):
                mp = _mir(poly, P)
                d.line(mp + [mp[0]], fill=(*gcol, 70), width=3 * SS, joint="curve")
        for glow in spec.get("nozzle_glow", []):
            mp = _mirrored_seq(glow, P)
            d.polygon(mp, fill=(*gcol, 40))
        canvas = canvas.resize((W, H), Image.LANCZOS)
        out_png.parent.mkdir(parents=True, exist_ok=True)
        canvas.save(out_png, optimize=True)
        return

    # outer glow from body mask
    acc_rgb = hex_to_rgb(accent)
    blur_r = int(16 * SS)
    glow_mask = body_mask.filter(ImageFilter.GaussianBlur(blur_r)).point(lambda v: int(v * 0.50))
    glow_layer = Image.new("RGBA", (Ws, Hs), (*acc_rgb, 255))
    glow_layer.putalpha(glow_mask)
    canvas = Image.alpha_composite(canvas, glow_layer)

    # body fill
    body = grad_img.copy()
    body.putalpha(body_mask)
    canvas = Image.alpha_composite(canvas, body)

    d = ImageDraw.Draw(canvas)
    accent_line = (*acc_rgb, 235)
    accent_soft = (*acc_rgb, 95)
    dark_line = (6, 14, 24, 210)

    def fill_poly(poly_pts: list[tuple[float, float]], fill: tuple[int, int, int, int],
                  outline: tuple[int, int, int, int] | None = None, width: int = 2) -> None:
        d.polygon(poly_pts, fill=fill)
        if outline is not None:
            d.line(poly_pts + [poly_pts[0]], fill=outline, width=width, joint="curve")

    # secondary surfaces (tailplanes / stabs / canards / tail fins)
    for key in ("stabs", "canards"):
        for poly in spec.get(key, []):
            mp = _mir(poly, P)
            fill_poly(mp, (*hex_to_rgb(mix("#172C45", accent, 0.14)), 255), (*acc_rgb, 200), 2 * SS)
    for poly in spec.get("tails", []):
        mp = _mir(poly, P)
        fill_poly(mp, (*hex_to_rgb(mix("#0A1625", accent, 0.10)), 255), (*acc_rgb, 220), 2 * SS)
    for poly in spec.get("fins", []):
        mp = _mir(poly, P)
        fill_poly(mp, (*hex_to_rgb(mix("#0B192A", accent, 0.12)), 255), (*acc_rgb, 225), 2 * SS)

    # nozzles
    for poly in spec.get("nozzles", []):
        fill_poly(_mir(poly, P), (8, 15, 25, 255), (*acc_rgb, 210), 2 * SS)
    for glow in spec.get("nozzle_glow", []):
        fill_poly(_mirrored_seq(glow, P), (*acc_rgb, 130))
    if spec.get("center_nozzle"):
        nz = [P(x, y, 1) for x, y in spec["nozzle_poly"]]
        fill_poly(nz, (8, 15, 25, 255), (*acc_rgb, 220), 2 * SS)
        inner = [P(x, y, 1) for x, y in spec["nozzle_inner"]]
        fill_poly(inner, (*acc_rgb, 120))

    # body outline
    d.line(main_poly + [main_poly[0]], fill=accent_line, width=3 * SS, joint="curve")

    # leading-edge highlights
    for a, b in spec.get("line_hi", []):
        d.line([P(*a, side=1), P(*b, side=1)], fill=accent_line, width=3 * SS)
        d.line([P(*a, side=-1), P(*b, side=-1)], fill=accent_line, width=3 * SS)

    # panel lines
    for pts in spec.get("lines", []):
        for side in (1, -1):
            d.line([P(x, y, side) for x, y in pts], fill=accent_soft, width=2 * SS, joint="curve")

    # spine
    spine_pts = spec.get("spine", [])
    if len(spine_pts) >= 2:
        a, b = spine_pts[0], spine_pts[1]
        d.line([P(a[0], a[1], 1), P(b[0], b[1], 1)], fill=(230, 245, 255, 46), width=2 * SS)

    # canopy (glass gradient)
    can = _mir(spec["canopy"], P)
    can_mask = Image.new("L", (Ws, Hs), 0)
    ImageDraw.Draw(can_mask).polygon(can, fill=255)
    glass_top = np.array(hex_to_rgb(mix("#DDF8FF", accent, 0.35)), np.float32)
    glass_bot = np.array(hex_to_rgb(mix("#1C4E70", accent, 0.25)), np.float32)
    glass = (glass_top * (1 - yyr) + glass_bot * yyr) * np.ones((Hs, Ws, 1), np.float32)
    glass_img = Image.fromarray(np.clip(glass, 0, 255).astype(np.uint8), "RGB").convert("RGBA")
    glass_img.putalpha(can_mask.point(lambda v: int(v * 0.92)))
    canvas = Image.alpha_composite(canvas, glass_img)
    d = ImageDraw.Draw(canvas)
    d.line(can + [can[0]], fill=(235, 250, 255, 220), width=2 * SS, joint="curve")

    canvas = canvas.resize((W, H), Image.LANCZOS)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_png, optimize=True)


def make_radar_video(out_mp4: Path, *, size: int = 600, duration: float = 6.0, fps: int = 30) -> None:
    """Generate a looping radar-scope motion graphic (3 blips = three fighters)."""
    W = H = size
    cx, cy = W / 2, H / 2
    R = W * 0.44
    bg = (7, 16, 28)
    base = Image.new("RGB", (W, H), bg).convert("RGBA")

    # static rings / ticks / grid drawn onto a base layer
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    for rr in (R, R * 0.72, R * 0.46, R * 0.22):
        d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], outline=(120, 200, 240, 70), width=2)
    d.line([(cx - R, cy), (cx + R, cy)], fill=(120, 200, 240, 40), width=1)
    d.line([(cx, cy - R), (cx, cy + R)], fill=(120, 200, 240, 40), width=1)
    for k in range(36):
        ang = k * 10
        r0 = R * (1.0 if k % 3 == 0 else 0.965)
        a = math.radians(ang)
        d.line([(cx + math.cos(a) * r0, cy + math.sin(a) * r0),
                (cx + math.cos(a) * R * 1.02, cy + math.sin(a) * R * 1.02)],
               fill=(140, 210, 245, 90 if k % 3 == 0 else 55), width=2 if k % 3 == 0 else 1)
    # faint inner circle
    base = Image.alpha_composite(base, ov)
    # three blips (angles deg) + colors
    blips = [(28, 0.63, CY), (150, 0.42, AM), (245, 0.78, RO)]
    start_angle = -90.0  # start at top
    sweep_speed = 360.0 / duration

    def draw(t: float) -> Image.Image:
        img = base.copy()
        beam = (start_angle + sweep_speed * t) % 360.0
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ld = ImageDraw.Draw(layer)
        # trail wedges
        nseg = 28
        trail_span = 110.0
        for i in range(nseg):
            a0 = beam - trail_span * (i + 1) / nseg
            a1 = beam - trail_span * i / nseg
            alpha = int(95 * ((1 - i / nseg) ** 2.1))
            ld.pieslice([cx - R, cy - R, cx + R, cy + R], a0, a1, fill=(62, 225, 255, alpha))
        # bright beam edge
        ba = math.radians(beam)
        ld.line([(cx, cy), (cx + math.cos(ba) * R, cy + math.sin(ba) * R)], fill=(170, 250, 255, 230), width=3)
        # blips
        for deg, rf, col in blips:
            a = math.radians(deg)
            bx, by = cx + math.cos(a) * R * rf, cy + math.sin(a) * R * rf
            diff = (beam - deg) % 360.0
            glow = max(0.0, 1.0 - diff / 150.0)
            rr = 5 + 3 * glow + 1.2 * math.sin(t * 4 + deg)
            r, g, b = hex_to_rgb(col)
            # halo
            for k, m in enumerate((1.0, 0.55, 0.25)):
                halo = Image.new("RGBA", (W, H), (0, 0, 0, 0))
                hd = ImageDraw.Draw(halo)
                hd.ellipse([bx - rr * 3 * m, by - rr * 3 * m, bx + rr * 3 * m, by + rr * 3 * m],
                           fill=(r, g, b, int((45 + 100 * glow) * (1 - k * 0.3))))
                img = Image.alpha_composite(img, halo.filter(ImageFilter.GaussianBlur(5 + 4 * m)))
            img = Image.alpha_composite(img, layer)
            dd = ImageDraw.Draw(img)
            dd.ellipse([bx - rr, by - rr, bx + rr, by + rr], fill=(r, g, b, 255))
            dd.ellipse([bx - rr * 0.4, by - rr * 0.4, bx + rr * 0.4, by + rr * 0.4], fill=(255, 255, 255, 235))
            if glow > 0.55:
                ring = rr + 7 + 9 * (1 - glow)
                dd.arc([bx - ring, by - ring, bx + ring, by + ring], 0, 300, fill=(r, g, b, int(150 * glow)), width=2)
            layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            ld = ImageDraw.Draw(layer)
        img = Image.alpha_composite(img, layer)
        # soft vignette / edge fade
        return img.convert("RGB")

    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    render_video(out_mp4, draw, duration, size=(W, H), fps=fps, crf=20, preset="medium")


# ---------------------------------------------------------------------------
# Real photography (Wikimedia Commons) → graded, rounded, framed PNG assets
# ---------------------------------------------------------------------------
PHOTO_DIR = ASSETS / "photos"
RAW_DIR = ROOT / "examples" / "assets" / "fighters" / "photos_raw"

# raw file -> (credit line, license, license url, commons page)
PHOTO_CREDITS: dict[str, dict[str, str]] = {
    "f22_1": {"title": "180305-Z-FF470-154", "author": "U.S. DoD / Staff Sgt. Colton Elliott", "license": "Public domain",
              "page": "https://commons.wikimedia.org/wiki/File:180305-Z-FF470-154_(38978273700).jpg"},
    "f22_17": {"title": "154th Wing Hawaii ANG F-22 during RIMPAC 2018", "author": "U.S. Air Force / Tech. Sgt. Samantha Mathison",
               "license": "Public domain",
               "page": "https://commons.wikimedia.org/wiki/File:154th_Wing_Hawaii_Air_National_Guard_F-22_Raptor_during_the_RIMPAC_2018.jpg"},
    "f22_10": {"title": "Lockheed Martin F-22 Raptor (20082469931)", "author": "wallycacsabre", "license": "CC BY 2.0",
               "license_url": "https://creativecommons.org/licenses/by/2.0/",
               "page": "https://commons.wikimedia.org/wiki/File:Lockheed_Martin_F-22_Raptor_(20082469931).jpg"},
    "f22_5": {"title": "100217-F-4684-266", "author": "U.S. DoD Current Photos", "license": "Public domain",
              "page": "https://commons.wikimedia.org/wiki/File:100217-F-4684-266_(4367744565).jpg"},
    "f22_7": {"title": "130302-F-MQ656-280", "author": "U.S. Pacific Air Forces", "license": "CC BY 2.0",
              "license_url": "https://creativecommons.org/licenses/by/2.0/",
              "page": "https://commons.wikimedia.org/wiki/File:130302-F-MQ656-280_(8526191000).jpg"},
    "f35_7": {"title": "F-35 first flight & tanking, Feb 2021", "author": "Senior Airman Mary Begy, USAF", "license": "Public domain",
              "page": "https://commons.wikimedia.org/wiki/File:An_F-35_Lightning_II_from_the_Defense_Contract_Maintenance_Agency_conducts_its_first_flight_and_first_tanking_with_a_KC-135R_Stratotanker_from_the_465th_Air_Refueling_Squadron,_Tinker_Air_Force_Base,_Okla.,_Feb._24,_2021.jpg"},
    "f35_12": {"title": "230322-F-UT528-1038 (Red Flag-Nellis 23-2)", "author": "William Lewis", "license": "Public domain",
               "page": "https://commons.wikimedia.org/wiki/File:230322-F-UT528-1038_-_Red_Flag-Nellis_23-2,_22-24_Mar,_2023.jpg"},
    "f35_19": {"title": "201121-F-TY205-9251C", "author": "U.S. Air Force / Capt. Kippun Sumner", "license": "Public domain",
               "page": "https://commons.wikimedia.org/wiki/File:201121-F-TY205-9251C.jpg"},
    "f35_0": {"title": "F35s stay vigilant in CENTCOM AOR", "author": "U.S. Air Force / SrA Adriana Jordan Alcaniz", "license": "Public domain",
              "page": "https://commons.wikimedia.org/wiki/File:F35s_stay_vigilant_in_CENTCOM_AOR_(9965881).jpg"},
    "f35_6": {"title": "230323-F-UT528-1004 (Red Flag-Nellis 23-2)", "author": "William Lewis", "license": "Public domain",
              "page": "https://commons.wikimedia.org/wiki/File:230323-F-UT528-1004_-_Red_Flag-Nellis_23-2,_22-23_Mar,_2023.jpg"},
    "f35_4": {"title": "Danger Zone", "author": "U.S. Marine Corps", "license": "Public domain",
              "page": "https://commons.wikimedia.org/wiki/File:Danger_Zone_-_Flickr_-_United_States_Marine_Corps_Official_Page.jpg"},
    "tpy_0": {"title": "RAF Typhoon FGR.4 ZK344, RIAT 2025", "author": "Julian Herzog", "license": "CC BY 4.0",
              "license_url": "https://creativecommons.org/licenses/by/4.0/",
              "page": "https://commons.wikimedia.org/wiki/File:Royal_Air_Force_Eurofighter_Typhoon_FGR.4_ZK344_Royal_International_Air_Tattoo_2025_01.jpg"},
    "tpy_14": {"title": "Typhoon 04 (3757074651)", "author": "Ronnie Macdonald", "license": "CC BY 2.0",
               "license_url": "https://creativecommons.org/licenses/by/2.0/",
               "page": "https://commons.wikimedia.org/wiki/File:Typhoon_04_(3757074651).jpg"},
    "tpy_1": {"title": "Darwin Pitch Black 2022 5WAL0925", "author": "wallycacsabre", "license": "CC BY 2.0",
              "license_url": "https://creativecommons.org/licenses/by/2.0/",
              "page": "https://commons.wikimedia.org/wiki/File:Darwin_Pitch_Black_2022_5WAL0925_(52337938913).jpg"},
    "tpy_11": {"title": "Aircraft 3585", "author": "GerardvdSchaaf", "license": "CC BY 2.0",
               "license_url": "https://creativecommons.org/licenses/by/2.0/",
               "page": "https://commons.wikimedia.org/wiki/File:Aircraft_3585_(6950545356).jpg"},
    "tpy_13": {"title": "Typhoon 03 (3757871568)", "author": "Ronnie Macdonald", "license": "CC BY 2.0",
               "license_url": "https://creativecommons.org/licenses/by/2.0/",
               "page": "https://commons.wikimedia.org/wiki/File:Typhoon_03_(3757871568).jpg"},
    "tpy_19": {"title": "30+68 German Air Force EF2000, ILA Berlin 2016", "author": "Julian Herzog", "license": "CC BY 4.0",
               "license_url": "https://creativecommons.org/licenses/by/4.0/",
               "page": "https://commons.wikimedia.org/wiki/File:30%2B68_German_Air_Force_Eurofighter_Typhoon_EF2000_ILA_Berlin_2016_06.jpg"},
}

# name -> (raw, size, focal, zoom, accent, kwargs)
PHOTO_SPECS: dict[str, tuple[str, tuple[int, int], tuple[float, float], float, str, dict[str, Any]]] = {
    "hero_f22": ("f22_10.jpg", (900, 1180), (0.57, 0.47), 1.12, CY, dict(radius=34, glow=14, vignette=0.45, brightness=1.04)),
    "hero_f35": ("f35_19.jpg", (900, 1180), (0.50, 0.47), 1.05, AM, dict(radius=34, glow=14, vignette=0.4, brightness=1.06)),
    "hero_tpy": ("tpy_1.jpg", (900, 1180), (0.47, 0.50), 1.14, RO, dict(radius=34, glow=14, vignette=0.45)),
    "spot_f22": ("f22_17.jpg", (1040, 1300), (0.53, 0.49), 1.08, CY, dict(radius=40, glow=18, vignette=0.45, brightness=1.04)),
    "spot_f35": ("f35_12.jpg", (1040, 1300), (0.55, 0.48), 1.30, AM, dict(radius=40, glow=18, vignette=0.45, brightness=1.26)),
    "spot_tpy": ("tpy_14.jpg", (1040, 1300), (0.52, 0.50), 1.12, RO, dict(radius=40, glow=18, vignette=0.45, brightness=1.03)),
    "line_f22": ("f22_1.jpg", (1040, 730), (0.50, 0.52), 1.03, CY, dict(radius=30, glow=12, vignette=0.4)),
    "line_f35": ("f35_7.jpg", (1040, 730), (0.50, 0.50), 1.03, AM, dict(radius=30, glow=12, vignette=0.4)),
    "line_tpy": ("tpy_0.jpg", (1040, 730), (0.53, 0.50), 1.05, RO, dict(radius=30, glow=12, vignette=0.4)),
    "band_f22": ("f22_5.jpg", (1050, 330), (0.55, 0.45), 1.18, CY, dict(radius=20, glow=0, border=0, vignette=0.35, pad=0)),
    "band_f35": ("f35_6.jpg", (1050, 330), (0.50, 0.47), 1.15, AM, dict(radius=20, glow=0, border=0, vignette=0.35, pad=0)),
    "band_tpy": ("tpy_11.jpg", (1050, 330), (0.50, 0.47), 1.08, RO, dict(radius=20, glow=0, border=0, vignette=0.35, pad=0)),
    "chip_f22": ("f22_10.jpg", (300, 400), (0.58, 0.47), 1.55, CY, dict(radius=22, glow=8, vignette=0.4)),
    "chip_f35": ("f35_4.jpg", (300, 400), (0.50, 0.53), 1.22, AM, dict(radius=22, glow=8, vignette=0.4)),
    "chip_tpy": ("tpy_13.jpg", (300, 400), (0.55, 0.55), 1.30, RO, dict(radius=22, glow=8, vignette=0.4)),
    "outro_f22": ("f22_7.jpg", (840, 560), (0.50, 0.45), 1.10, CY, dict(radius=28, glow=10, vignette=0.4)),
    "outro_f35": ("f35_0.jpg", (840, 560), (0.55, 0.48), 1.05, AM, dict(radius=28, glow=10, vignette=0.4)),
    "outro_tpy": ("tpy_19.jpg", (840, 560), (0.50, 0.50), 1.06, RO, dict(radius=28, glow=10, vignette=0.4)),
}


def make_photo_asset(raw_path: Path, out_png: Path, size: tuple[int, int], focal: tuple[float, float],
                     zoom: float, accent: str, *, radius: int = 32, border: int = 4, glow: int = 12,
                     vignette: float = 0.42, pad: int | None = None, brightness: float = 1.0) -> None:
    """Crop, cinematic-grade, round, border and glow a photo into a transparent PNG card."""
    W, H = size
    im = Image.open(raw_path).convert("RGB")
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
    im = im.crop((left, top, left + cw, top + ch)).resize((W, H), Image.LANCZOS)

    arr = np.asarray(im).astype(np.float32) / 255.0
    lum = arr @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    arr = lum[..., None] + (arr - lum[..., None]) * 0.80
    arr = np.clip((arr - 0.5) * 1.08 + 0.5, 0.0, 1.0)
    acc = np.array(hex_to_rgb(accent), np.float32) / 255.0
    navy = np.array(hex_to_rgb("#0A1B2E"), np.float32) / 255.0
    sh = (1.0 - lum)[..., None]
    hi = lum[..., None]
    arr = arr * 0.88 + navy[None, None, :] * 0.12 * (sh + 0.25) + acc[None, None, :] * 0.10 * hi
    if brightness != 1.0:
        arr = np.clip(arr * brightness, 0.0, 1.0)

    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    nx, ny = xx / max(1, W - 1), yy / max(1, H - 1)
    # accent wash from upper-left, subtle alternate wash bottom-right
    wash = np.exp(-(((nx - 0.12) ** 2 + (ny - 0.08) ** 2) * 3.0)) * 0.17
    wash2 = np.exp(-(((nx - 0.95) ** 2 + (ny - 1.0) ** 2) * 4.0)) * 0.08
    arr = arr + acc[None, None, :] * wash[..., None] + acc[None, None, :] * wash2[..., None]
    # bottom darkening for optional overlay text / icon
    fade = np.clip((ny - 0.72) / 0.28, 0.0, 1.0) ** 1.7 * 0.38
    dark = np.array(hex_to_rgb("#030A14"), np.float32) / 255.0
    arr = arr * (1 - fade[..., None]) + dark[None, None, :] * fade[..., None]
    # vignette
    vx, vy = (nx - 0.5) * 2, (ny - 0.5) * 2
    vig = np.clip(1.0 - vignette * 0.48 * (vx * vx + vy * vy), 0.0, 1.06)
    arr = np.clip(arr * vig[..., None], 0.0, 1.0)
    im = Image.fromarray((arr * 255).astype(np.uint8), "RGB").convert("RGBA")

    if pad is None:
        pad = (glow + 4) if glow else 0
    out = Image.new("RGBA", (W + 2 * pad, H + 2 * pad), (0, 0, 0, 0))
    mask = Image.new("L", (W + 2 * pad, H + 2 * pad), 0)
    ImageDraw.Draw(mask).rounded_rectangle([pad, pad, pad + W - 1, pad + H - 1], radius=radius, fill=255)
    if glow:
        gm = mask.filter(ImageFilter.GaussianBlur(glow))
        gl = Image.new("RGBA", out.size, (*hex_to_rgb(accent), 255))
        gl.putalpha(gm.point(lambda v: int(v * 0.55)))
        out = Image.alpha_composite(out, gl)
    inner_mask = mask.crop((pad, pad, pad + W, pad + H))
    card = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    card.paste(im, (0, 0), inner_mask)
    out.alpha_composite(card, (pad, pad))
    if border:
        bd = ImageDraw.Draw(out)
        bd.rounded_rectangle([pad, pad, pad + W - 1, pad + H - 1], radius=radius,
                             outline=(*hex_to_rgb(accent), 225), width=border)
        bd.rounded_rectangle([pad + border + 1, pad + border + 1, pad + W - border - 2, pad + H - border - 2],
                             radius=max(1, radius - border), outline=(255, 255, 255, 26), width=1)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    out.save(out_png, optimize=True)


def ensure_photos(force: bool = False) -> None:
    """Process raw Commons photos (examples/assets/fighters/photos_raw) into framed assets."""
    PHOTO_DIR.mkdir(parents=True, exist_ok=True)
    missing = []
    for name, (raw, size, focal, zoom, accent, kw) in PHOTO_SPECS.items():
        out = PHOTO_DIR / f"{name}.png"
        if force or not out.exists():
            rp = RAW_DIR / raw
            if not rp.exists():
                missing.append(str(rp))
                continue
            make_photo_asset(rp, out, size, focal, zoom, accent, **kw)
    if missing:
        raise FileNotFoundError("Missing raw photos in examples/assets/fighters/photos_raw: " + "; ".join(missing[:4]))


def credit_for(key: str) -> str:
    c = PHOTO_CREDITS[key]
    lic = c["license"] + (f" ({c.get('license_url')})" if c.get("license_url") else "")
    return f"{c['title']} - {c['author']} - {lic} - {c['page']} (cropped, colour-graded and framed)"


def photo_credit_notes() -> str:
    lines = ["Photo credits — Wikimedia Commons (cropped, colour-graded and framed for this deck):"]
    seen = set()
    for _name, (raw, *_rest) in PHOTO_SPECS.items():
        if raw in seen:
            continue
        seen.add(raw)
        key = raw[:-4]
        c = PHOTO_CREDITS.get(key)
        if not c:
            continue
        extra = f" ({c.get('license_url')})" if c.get("license_url") else ""
        lines.append(f"- {c['title']} — {c['author']} — {c['license']}{extra} — {c.get('page','')}")
    return "\n".join(lines)


def ensure_assets(force: bool = False) -> None:
    ASSETS.mkdir(parents=True, exist_ok=True)
    # backgrounds
    bgs = {
        "bg_hero": "hero", "bg_bets": "bets", "bg_lineup": "lineup",
        "bg_f22": "f22", "bg_f35": "f35", "bg_tpy": "tpy",
        "bg_compare": "compare", "bg_dna": "dna", "bg_modes": "modes",
        "bg_timeline": "timeline", "bg_verdict": "verdict", "bg_outro": "outro",
    }
    for name, mode in bgs.items():
        p = ASSETS / f"{name}.jpg"
        if force or not p.exists():
            make_bg(p, mode)
    # silhouettes
    for kind, accent in (("f22", CY), ("f35", AM), ("tpy", RO)):
        for ghost in (False, True):
            p = ASSETS / (f"{kind}_ghost.png" if ghost else f"{kind}.png")
            if force or not p.exists():
                make_silhouette(kind, accent, p, ghost=ghost)
    radar = ASSETS / "radar_sweep.mp4"
    if force or not radar.exists():
        make_radar_video(radar)
    ensure_photos(force=False)


# ===========================================================================
# DESIGN HELPERS
# ===========================================================================
def add_bg(s, name: str) -> None:
    s.image(ASSETS / f"{name}.jpg", 0, 0, 13.3334, 7.5, name="bg")


def add_photo(s, asset: str, x: float, y: float, w: float, name: str, *, h: float | None = None) -> float:
    p = PHOTO_DIR / f"{asset}.png"
    if h is None:
        with Image.open(p) as im:
            h = w * im.height / im.width
    s.image(p, x, y, w, h, name=name)
    return h


def kicker(s, text: str, accent: str, *, y: float = 0.5, x: float = 0.85, w: float = 8.0, name: str = "kicker"):
    s.text(text, x, y, w, 0.32, size=11.5, bold=True, font=TH.font_mono, color=accent,
           char_spacing=2.8, name=name)


def footer(s, left: str, page: str, accent: str, *, y: float = 7.06) -> None:
    s.line(0.85, y - 0.14, 12.48, y - 0.14, color=TEXT, width=0.8, alpha=0.16, name="foot_rule")
    s.text(left, 0.85, y, 10.2, 0.28, size=10.5, color=MUTED, font=TH.font_mono, char_spacing=1.2, name="foot_left")
    s.text(page, 11.7, y, 0.78, 0.28, size=10.5, color=accent, font=TH.font_mono, bold=True, align="right", name="foot_page")


def sound(s, tl, cues: list[SoundCue], name: str, root: float, hold_ms: int, *,
          volume: float = 0.86, pad_gain: float = 0.12, pad_chord=(1.0, 1.5, 2.0, 2.5)) -> None:
    """Render a slide-length soundtrack with a pad bed and embed it."""
    slide_ms = float(tl.total_ms) + float(hold_ms)
    pad = SoundCue("pad", 0.0, gain=pad_gain, params={"root": root, "dur": slide_ms / 1000.0 + 0.05, "chord": pad_chord})
    wav = ASSETS / f"{name}.wav"
    make_soundtrack(wav, [pad, *cues], total_ms=slide_ms, tail_ms=60.0)
    s.audio(wav, autoplay=True, volume=volume)


def cue(tl, label: str, offset: float = 0.0, floor: float = 0.0) -> float:
    return max(floor, float(tl.cue_time(label)) + offset)


# ===========================================================================
# SLIDE 1 — HERO
# ===========================================================================
def slide_hero(deck: Deck) -> None:
    s = deck.add_slide()
    add_bg(s, "bg_hero")
    # orbit rings + glow orbs (behind photo cards)
    s.ellipse(7.60, 0.92, 5.15, 5.15, fill=None, line=CY, line_width=1.2, line_alpha=0.16, name="ring_a")
    s.ellipse(8.55, 1.85, 3.25, 3.25, fill=None, line=RO, line_width=1.1, line_alpha=0.22, name="ring_b")
    s.ellipse(7.70, 3.95, 0.10, 0.10, fill=CY, name="sat_a", glow={"radius": 14, "color": CY, "alpha": 0.8})
    s.ellipse(12.64, 1.72, 0.08, 0.08, fill=RO, name="sat_b", glow={"radius": 12, "color": RO, "alpha": 0.8})

    # real photo triptych (processed from Wikimedia Commons)
    add_photo(s, "hero_f22", 7.66, 1.08, 2.32, "card_f22")
    add_photo(s, "hero_f35", 10.66, 1.70, 1.98, "card_f35")
    add_photo(s, "hero_tpy", 8.92, 2.92, 2.16, "card_tpy")
    for nm, x, y, w, txt, col in (
            ("cap_f22", 7.82, 1.24, 1.42, "F-22 RAPTOR", CY),
            ("cap_f35", 10.82, 1.86, 1.42, "F-35 LIGHTNING II", AM),
            ("cap_tpy", 9.08, 5.42, 1.82, "EUROFIGHTER TYPHOON", RO)):
        s.rect(x, y, w, 0.28, fill=BG0, alpha=0.84, line=col, line_alpha=0.85, radius=0.14, text=txt,
               size=8.6, bold=True, font=TH.font_mono, color=col, margins=(0.02, 0.0, 0.02, 0.0), name=nm)

    # left copy block
    s.ellipse(0.90, 0.58, 0.09, 0.09, fill=CY, name="dot_a")
    s.ellipse(1.07, 0.58, 0.09, 0.09, fill=AM, name="dot_b")
    s.ellipse(1.24, 0.58, 0.09, 0.09, fill=RO, name="dot_c")
    kicker(s, "AIRPOWER  /  COMPARATIVE STUDY", CY, y=0.50, x=1.50, w=5.0, name="kicker")
    s.text("THREE FIGHTERS.", 0.80, 1.26, 7.2, 0.95, size=60, bold=True, font=TH.font_display, color=TEXT, name="title1")
    s.text("THREE PHILOSOPHIES.", 0.80, 2.10, 7.2, 0.72, size=43, bold=True, font=TH.font_display, color=CY, name="title2")
    s.rect(0.86, 2.96, 0.10, 0.86, fill=CY, radius=0.05, name="title_bar", glow={"radius": 10, "color": CY, "alpha": 0.55})
    s.text("F-22 Raptor · F-35 Lightning II · Eurofighter Typhoon.\nHow three engineering bets answer the same question: who owns the sky?",
           1.16, 2.98, 6.25, 0.95, size=16.5, color=MUTED, line_spacing=1.22, name="subtitle")
    chips = [("F-22 RAPTOR", 0.86, 2.05, CY, "chip_f22"),
             ("F-35 LIGHTNING II", 3.06, 2.35, AM, "chip_f35"),
             ("EUROFIGHTER TYPHOON", 5.56, 2.95, RO, "chip_tpy")]
    for label, x, w, col, nm in chips:
        s.rect(x, 4.72, w, 0.56, fill=SURF, line=col, line_alpha=0.85, radius=0.28, name=nm)
        s.ellipse(x + 0.20, 4.94, 0.11, 0.11, fill=col, name=f"{nm}_dot")
        s.text(label, x + 0.42, 4.90, w - 0.50, 0.24, size=10.5, bold=True, font=TH.font_mono,
               color=col, char_spacing=0.4, name=f"{nm}_lbl")
    s.text("EDITORIAL VISUALISATION  ·  PUBLIC-DATA ESTIMATES", 0.86, 5.68, 6.6, 0.3, size=10.5,
           font=TH.font_mono, color=MUTED, char_spacing=1.8, name="note_meta")
    # small side readout
    s.text("03 AIRFRAMES", 10.40, 6.28, 2.08, 0.26, size=11, font=TH.font_mono, color=TEXT, char_spacing=1.6, align="right", name="readout1")
    s.text("1944 → PRESENT ERA", 10.40, 6.56, 2.08, 0.26, size=10, font=TH.font_mono, color=MUTED, char_spacing=1.4, align="right", name="readout2")
    s.line(0.85, 6.26, 12.48, 6.26, color=TEXT, width=0.8, alpha=0.16, name="hero_rule")
    s.text("STEALTH   ·   SUPERCRUISE   ·   SENSOR FUSION   ·   AGILITY", 0.85, 6.42, 8.0, 0.3, size=10.5,
           font=TH.font_mono, color=MUTED, char_spacing=1.8, name="footer_tags")

    tl = s.animate(auto=True)
    tl.click("dot_a", "zoom", duration=260, label="dots")
    tl.with_prev("dot_b", "zoom", duration=260, delay=70)
    tl.with_prev("dot_c", "zoom", duration=260, delay=140)
    tl.with_prev("kicker", "fade", duration=450, ease="out")
    tl.with_prev("title1", "wipe", direction="up", duration=720, ease="out", label="title1")
    tl.with_prev("title2", "wipe", direction="up", duration=720, delay=110, ease="out", label="title2")
    tl.with_prev("title_bar", "wipe", direction="up", duration=500, delay=180, ease="out")
    tl.with_prev("note_meta", "fade", duration=450, delay=300)
    tl.after_prev("subtitle", "fade", duration=650, ease="out", label="sub")
    tl.after_prev(["chip_f22", "chip_f35", "chip_tpy"], "fly", direction="bottom", duration=480,
                  ease="out", stagger=110, label="chips")
    tl.with_prev(["chip_f22_dot", "chip_f35_dot", "chip_tpy_dot"], "zoom", duration=300, delay=160)
    tl.after_prev("ring_a", "fade", duration=700, label="rings")
    tl.with_prev("ring_b", "fade", duration=700, delay=120)
    tl.with_prev("sat_a", "zoom", duration=300, delay=150)
    tl.with_prev("sat_b", "zoom", duration=300, delay=220)
    tl.after_prev(["card_f22", "card_f35", "card_tpy"], "fly", direction="bottom", duration=900,
                  ease="out", stagger=160, label="jets")
    tl.with_prev(["card_f22", "card_f35", "card_tpy"], "path", dy=-0.012, duration=900, ease="inout")
    tl.with_prev(["cap_f22", "cap_f35", "cap_tpy"], "fade", duration=300, delay=560)
    tl.after_prev("hero_rule", "wipe", direction="right", duration=650, ease="out", label="rule")
    tl.with_prev(["footer_tags", "readout1", "readout2"], "fade", duration=400, delay=120)

    cues = [
        SoundCue("riser", 0, gain=0.24, params={"dur": 1.25, "f0": 130, "f1": 900}),
        SoundCue("impact", max(0.0, cue(tl, "title1") - 10), gain=0.55, params={"dur": 0.7}),
        SoundCue("whoosh", cue(tl, "title2") - 60, gain=0.3, params={"dur": 0.45}),
        SoundCue("ping", cue(tl, "sub") + 80, gain=0.25, params={"freq": 1760}),
        SoundCue("whoosh", cue(tl, "chips") - 90, gain=0.34, params={"dur": 0.42}),
        SoundCue("pop", cue(tl, "chips") + 60, gain=0.45, params={"freq": 400}),
        SoundCue("pop", cue(tl, "chips") + 230, gain=0.42, params={"freq": 520}),
        SoundCue("pop", cue(tl, "chips") + 410, gain=0.42, params={"freq": 660}),
        SoundCue("sparkle", cue(tl, "rings"), gain=0.34, params={"dur": 1.1}),
        SoundCue("whoosh", cue(tl, "jets") - 100, gain=0.42, params={"dur": 0.7, "f0": 180, "f1": 1900}),
        SoundCue("thud", cue(tl, "jets") + 720, gain=0.4, params={"dur": 0.4, "freq": 70}),
        SoundCue("chime", cue(tl, "rule"), gain=0.32, params={"freq": 783.99, "dur": 1.2}),
    ]
    hold = 1400
    sound(s, tl, cues, "f1_hero", 87.31, hold, pad_gain=0.13)
    s.transition("fade", duration_ms=500, advance_after=hold)
    s.notes(
        "Three fighters, three philosophies. Hero slide: native wipe/fly/zoom reveals + drifting path motion "
        "on three original top-view silhouettes. Synth bed root F2 (87.31 Hz). Public data only; figures in "
        "later slides are approximate estimates from USAF, Lockheed Martin, RAF/Eurofighter and public sources.\n\n"
        + photo_credit_notes()
    )


# ===========================================================================
# SLIDE 2 — THREE BETS
# ===========================================================================
def slide_bets(deck: Deck) -> None:
    s = deck.add_slide()
    add_bg(s, "bg_bets")
    kicker(s, "THE THESIS  /  01", CY, name="kicker")
    s.text("Same sky. Three different bets.", 0.82, 0.86, 9.4, 0.86, size=42, bold=True,
           font=TH.font_display, color=TEXT, name="heading")
    s.text("Each airframe optimises a different answer to contested airspace.", 0.85, 1.74, 9.2, 0.42,
           size=16, color=MUTED, name="sub")
    # radar motion graphic panel (generated MP4, autoplay loop)
    s.rect(10.46, 0.34, 2.20, 2.20, fill=SURF, line=CY, line_alpha=0.35, radius=0.26, name="radar_frame")
    s.video(ASSETS / "radar_sweep.mp4", 10.56, 0.44, 2.00, 2.00, autoplay=True, loop=True, volume=0.0, name="radar")
    s.text("RADAR  ·  3 CONTACTS", 10.50, 2.60, 2.12, 0.24, size=9.5, font=TH.font_mono, color=MUTED,
           char_spacing=1.4, align="center", name="radar_cap")

    cards = [
        ("f22", "01", "AIR DOMINANCE", "F-22 RAPTOR", "Stealth + supercruise,\nbuilt to kill first.",
         "A 1990s answer to Soviet airpower: see first, stay unseen, cruise supersonic, and own the high-end fight.", CY),
        ("f35", "02", "SENSOR FUSION", "F-35 LIGHTNING II", "One pilot, a fused\npicture of everything.",
         "A 2000s answer to coalition warfare: one airframe, three variants, and a flying sensor network.", AM),
        ("tpy", "03", "KINETIC EDGE", "EUROFIGHTER TYPHOON", "Speed and agility,\nwithout stealth shaping.",
         "A European answer to air defence: canard-delta agility, supercruise and a deep upgrade spiral.", RO),
    ]
    names = []
    card_y, card_h = 2.86, 3.68
    for i, (key, num, tag, title, thesis, body, col) in enumerate(cards):
        x = 0.85 + i * 3.93
        card = s.rect(x, card_y, 3.72, card_h, fill=SURF, line=col, line_alpha=0.55, radius=0.26,
                      gradient=[(0.0, mix(SURF, col, 0.06)), (1.0, "#091423")],
                      shadow={"blur": 24, "dist": 10, "dir": 90, "alpha": 0.45}, name=f"card{i+1}")
        s.rect(x + 0.20, card_y + 0.13, 3.32, 1.02, fill="#0A1524", radius=0.16, name=f"photoback{i+1}")
        add_photo(s, f"band_{key}", x + 0.20, card_y + 0.13, 3.32, f"band{i+1}")
        top = s.rect(x + 0.26, card_y + 1.29, 0.58, 0.055, fill=col, radius=0.027, name=f"top{i+1}",
                     glow={"radius": 8, "color": col, "alpha": 0.6})
        s.text(f"{num}  /  {tag}", x + 0.26, card_y + 1.41, 3.15, 0.24, size=10, bold=True, font=TH.font_mono,
               color=col, char_spacing=1.6, name=f"tag{i+1}")
        s.text(title, x + 0.26, card_y + 1.66, 3.25, 0.42, size=21.5, bold=True, font=TH.font_display,
               color=TEXT, name=f"ctitle{i+1}")
        s.text(thesis, x + 0.26, card_y + 2.11, 3.2, 0.64, size=16.5, bold=True, font=TH.font_display,
               color=col, line_spacing=1.05, name=f"thesis{i+1}")
        s.text(body, x + 0.26, card_y + 2.80, 3.2, 0.78, size=12.2, color=MUTED, line_spacing=1.16, name=f"body{i+1}")
        names.append((card, top, f"tag{i+1}", f"ctitle{i+1}", f"thesis{i+1}", f"body{i+1}", f"band{i+1}"))
    footer(s, "EDITORIAL THESIS  ·  PUBLIC-DATA ESTIMATES", "02", CY)

    tl = s.animate(auto=True)
    tl.click("kicker", "fade", duration=350, label="kicker")
    tl.with_prev("heading", "wipe", direction="up", duration=650, ease="out", label="heading")
    tl.with_prev("sub", "fade", duration=500, delay=140, label="sub")
    tl.after_prev("radar_frame", "zoom", duration=420, ease="out", label="radar")
    tl.with_prev("radar", "fade", duration=500, delay=120)
    tl.with_prev("radar_cap", "fade", duration=350, delay=220)
    for i, (card, top, tag, ct, th, bd, band) in enumerate(names):
        tl.after_prev(card, "fly", direction="bottom", duration=520, ease="out", label=f"card{i+1}")
        tl.with_prev(top, "wipe", direction="right", duration=300, delay=140)
        tl.with_prev(band, "wipe", direction="right", duration=560, ease="out", delay=80)
        tl.with_prev(tag, "fade", duration=240, delay=200)
        tl.with_prev(ct, "fade", duration=280, delay=240)
        tl.after_prev(th, "fade", duration=340, ease="out")
        tl.with_prev(bd, "fade", duration=340, delay=110)

    cues = [
        SoundCue("whoosh", cue(tl, "heading") - 70, gain=0.28, params={"dur": 0.46}),
        SoundCue("ping", cue(tl, "radar") + 60, gain=0.24, params={"freq": 1318.5}),
        *[SoundCue("whoosh", cue(tl, f"card{i+1}") - 70, gain=0.26, params={"dur": 0.38, "seed": i + 3}) for i in range(3)],
        *[SoundCue("pop", cue(tl, f"card{i+1}") + 150, gain=0.36, params={"freq": 330 + i * 120}) for i in range(3)],
        SoundCue("chime", cue(tl, "card3") + 620, gain=0.26, params={"freq": 987.77, "dur": 1.2}),
    ]
    hold = 1100
    sound(s, tl, cues, "f2_bets", 98.0, hold, pad_gain=0.115, pad_chord=(1.0, 1.5, 2.0, 2.5))
    s.transition("fade", duration_ms=450, advance_after=hold)
    s.notes("Three design philosophies. F-22: air dominance via stealth + supercruise (IOC 2005). "
            "F-35: sensor fusion + network-centric multirole, variants A/B/C (IOC 2016 for F-35A). "
            "Typhoon: canard-delta agility + supercruise, 4.5-gen upgrade spiral. Radar scope is a generated "
            "looping MP4 (motion.py), autoplaying in the corner.")


# ===========================================================================
# SLIDE 3 — DESIGN LANGUAGE LINEUP
# ===========================================================================
def slide_lineup(deck: Deck) -> None:
    s = deck.add_slide()
    add_bg(s, "bg_lineup")
    kicker(s, "DESIGN LANGUAGE  /  02", AM, name="kicker")
    s.text("Form follows doctrine.", 0.82, 0.82, 8.2, 0.86, size=42, bold=True, font=TH.font_display, color=TEXT, name="heading")
    s.text("Three silhouettes, readable from above — each shape is a thesis about how to fight.", 0.85, 1.68, 10.6, 0.4,
           size=15.5, color=MUTED, name="sub")

    data = [
        ("f22", CY, "F-22 RAPTOR", 1.02,
         ["Diamond wing + canted twin tails", "2D thrust-vectoring nozzles", "Internal bays keep the shape clean"]),
        ("f35", AM, "F-35 LIGHTNING II", 4.92,
         ["Compact fuselage · single F135", "Twin tails, aligned edges", "Sensor apertures around the nose"]),
        ("tpy", RO, "EUROFIGHTER TYPHOON", 8.82,
         ["Canard foreplanes + delta wing", "Twin EJ200s · single fin", "Built for agility, not low RCS"]),
    ]
    layouts = []
    photo_w, photo_y = 3.50, 2.02
    for i, (key, col, title, img_x, bullets) in enumerate(data):
        ph = add_photo(s, f"line_{key}", img_x, photo_y, photo_w, f"jet{i+1}")
        # glowing scan line that travels down during the wipe reveal
        s.rect(img_x - 0.02, photo_y - 0.05, photo_w + 0.04, 0.04, fill=col, alpha=0.9, radius=0.02,
               name=f"scan{i+1}", glow={"radius": 9, "color": col, "alpha": 0.8})
        s.text(title, img_x - 0.35, photo_y + ph + 0.10, photo_w + 0.7, 0.4, size=20.5, bold=True, font=TH.font_display,
               color=col, align="center", name=f"name{i+1}")
        rule_y = photo_y + ph + 0.54
        s.line(img_x + 0.18, rule_y, img_x + photo_w - 0.18, rule_y, color=col, width=1.0, alpha=0.55, name=f"rule{i+1}")
        for b_i, b in enumerate(bullets):
            by = rule_y + 0.16 + b_i * 0.36
            s.ellipse(img_x + 0.10, by + 0.07, 0.065, 0.065, fill=col, name=f"b{i+1}_{b_i+1}")
            s.text(b, img_x + 0.26, by + 0.01, photo_w + 0.2, 0.3, size=12, color=MUTED if b_i else TEXT,
                   name=f"bt{i+1}_{b_i+1}")
        layouts.append((ph, rule_y))
    footer(s, "DESIGN LANGUAGE  ·  PHOTOGRAPHY: WIKIMEDIA COMMONS", "03", AM)

    tl = s.animate(auto=True)
    tl.click("kicker", "fade", duration=320, label="kicker")
    tl.with_prev("heading", "wipe", direction="up", duration=600, ease="out", label="heading")
    tl.with_prev("sub", "fade", duration=450, delay=120)
    for i in range(3):
        ph, _rule_y = layouts[i]
        travel = (ph + 0.06) / 7.5
        tl.after_prev(f"scan{i+1}", "path", dy=travel, duration=800, ease="inout", label=f"jet{i+1}")
        tl.with_prev(f"jet{i+1}", "wipe", direction="down", duration=800, ease="inout")
        tl.with_prev(f"scan{i+1}", "fade_out", duration=180, delay=650)
        tl.after_prev(f"name{i+1}", "wipe", direction="up", duration=380, ease="out", label=f"name{i+1}")
        tl.with_prev(f"rule{i+1}", "wipe", direction="right", duration=420, delay=80)
        for b_i in range(len(data[i][4])):
            tl.after_prev(f"b{i+1}_{b_i+1}", "zoom", duration=170, ease="out")
            tl.with_prev(f"bt{i+1}_{b_i+1}", "fade", duration=260)

    cues = [
        SoundCue("whoosh", cue(tl, "heading") - 60, gain=0.26, params={"dur": 0.42}),
        *[SoundCue("whoosh", cue(tl, f"jet{i+1}") - 40, gain=0.34, params={"dur": 0.68, "f0": 240 + i * 60, "f1": 1800 + i * 200, "seed": i + 5}) for i in range(3)],
        *[SoundCue("chime", cue(tl, f"name{i+1}") + 80, gain=0.28, params={"freq": f, "dur": 1.1}) for i, f in enumerate((783.99, 880.0, 987.77))],
        SoundCue("ping", cue(tl, "name3") + 600, gain=0.22, params={"freq": 1568}),
    ]
    hold = 1200
    sound(s, tl, cues, "f3_lineup", 110.0, hold, pad_gain=0.115)
    s.transition("fade", duration_ms=450, advance_after=hold)
    s.notes("Top-view design language. F-22: diamond planform, canted twin tails, rectangular 2D TVC nozzles. "
            "F-35: compact single-engine stealth fighter, twin canted tails, single F135. Typhoon: canard-delta, "
            "twin EJ200s, single vertical fin, no stealth shaping. Silhouettes are original stylised illustrations "
            "(not to exact scale).")


# ===========================================================================
# SLIDES 4-6 — AIRCRAFT SPOTLIGHTS
# ===========================================================================
SPOTLIGHTS = [
    {
        "key": "f22", "num": "01", "accent": CY, "name": "F-22 RAPTOR", "role": "AIR SUPERIORITY  ·  5TH GEN",
        "side": "right", "image": "f22.png", "ghost": "f22_ghost.png",
        "tagline": "First look. First shot.\nNo compromise.",
        "body": "The first operational fighter to combine stealth, supercruise, sensor fusion and super-maneuverability in one airframe. Built to open a contested sky.",
        "stats": [("2.25", "MAX SPEED", "Mach · est."), ("~1.8", "SUPERCRUISE", "Mach · dry"),
                  ("2 × F119", "ENGINES", "35,000 lbf each"), ("1997", "FIRST FLIGHT", "IOC Dec 2005")],
        "calls": ["AN/APG-77 AESA radar", "2D thrust-vectoring nozzles", "Internal weapons bays"],
        "note": "195 built (incl. test); final delivery 2012 · empty wt ≈ 43,340 lb · +9 g",
        "root": 110.0, "notes": "F-22A Raptor. First flight 7 Sep 1997; IOC Dec 2005; 195 built incl. test aircraft; "
        "final delivery May 2012. Two Pratt & Whitney F119-PW-100 engines rated ~35,000 lbf each with afterburner "
        "(2D thrust vectoring). Publicly cited max speed ≈ Mach 2.25, supercruise ≈ Mach 1.8. Empty weight ≈ 43,340 lb; "
        "+9.0 g. Internal air-to-air load commonly 6× AIM-120 + 2× AIM-9. Radar AN/APG-77 AESA.",
    },
    {
        "key": "f35", "num": "02", "accent": AM, "name": "F-35 LIGHTNING II", "role": "MULTIROLE  ·  5TH GEN",
        "side": "left", "image": "f35.png", "ghost": "f35_ghost.png",
        "tagline": "One pilot.\nA fused picture of everything.",
        "body": "A single-engine, three-variant family designed less around raw speed than around what the pilot can see, share and act on — a flying node in the coalition network.",
        "stats": [("1.6", "MAX SPEED", "Mach · est."), ("1 × F135", "ENGINE", "43,000 lbf AB"),
                  ("≈29.3k", "EMPTY WEIGHT", "lb · F-35A"), ("2006", "FIRST FLIGHT", "IOC 2016 · A")],
        "calls": ["AN/APG-81 AESA + EO sensors", "DAS 360° IR · EOTS · HMD", "Sensor fusion + datalinks"],
        "note": "1,000+ delivered (family) · A / B / C variants · internal payload ≈ 18,000 lb",
        "root": 92.5, "notes": "F-35A Lightning II (figures primarily F-35A). First flight of production-representative "
        "aircraft 15 Dec 2006; USAF F-35A IOC Aug 2016. One Pratt & Whitney F135-PW-100: ~28,000 lbf dry / 43,000 lbf "
        "with afterburner. Max speed Mach 1.6; not a supercruising aircraft (limited dry supersonic dash, not "
        "sustained). Empty weight ≈ 29,300 lb (A); +9.0 g (A). Sensors: AN/APG-81 AESA radar, AN/AAQ-37 DAS, EOTS, "
        "HMD; variants A (CTOL), B (STOVL), C (carrier). Deliveries >1,000 across the family.",
    },
    {
        "key": "tpy", "num": "03", "accent": RO, "name": "EUROFIGHTER TYPHOON", "role": "AIR DEFENCE  ·  MULTIROLE",
        "side": "right", "image": "tpy.png", "ghost": "tpy_ghost.png",
        "tagline": "Climb. Turn.\nArrive first.",
        "body": "A canard-delta built for energy and agility in the close fight — then layered with IRST, AESA radar and electronic warfare instead of stealth shaping.",
        "stats": [("2.0+", "MAX SPEED", "Mach · est."), ("~1.5", "SUPERCRUISE", "Mach · est."),
                  ("2 × EJ200", "ENGINES", "20,000 lbf each"), ("1994", "FIRST FLIGHT", "Service entry 2003")],
        "calls": ["PIRATE IRST + CAPTOR-E AESA", "DASS electronic warfare", "Canard-delta + twin EJ200s"],
        "note": "600+ delivered (est.) · empty wt ≈ 24,700 lb · +9 g · 13 hardpoints",
        "root": 123.47, "notes": "Eurofighter Typhoon (consortium: Airbus, BAE Systems, Leonardo). First flight 27 Mar "
        "1994; service entry 2003. Two EuroJet EJ200 engines (~13,500 lbf dry / ~20,000 lbf with afterburner each). "
        "Max speed publicly cited Mach 2.0+; supercruise capability ~Mach 1.5. Empty weight ≈ 24,700 lb; +9 g; 13 "
        "hardpoints. Sensor/EW fit: PIRATE IRST, CAPTOR-M mechanically scanned radar on earlier Tranches and "
        "CAPTOR-E AESA on Tranche 4; DASS defensive aids; Meteor BVRAAM, IRIS-T/ASRAAM. Not a stealth aircraft by "
        "design (reduced RCS features + EW). Deliveries 600+ (estimate).",
    },
]


def slide_spotlight(deck: Deck, spec: dict[str, Any], *, transition: str = "fade") -> None:
    col = spec["accent"]
    s = deck.add_slide()
    add_bg(s, f"bg_{spec['key']}")
    side = spec["side"]
    right = side == "right"

    # giant ghost numeral + halo / rail (matched !! shapes for morph continuity)
    num_x = 9.35 if right else 0.42
    s.text(spec["num"], num_x, 3.66, 3.4, 3.1, size=250, bold=True, font=TH.font_display,
           color=mix(col, BG0, 0.86), align="right" if right else "left", name=f"ghost_num_{spec['key']}")
    halo_x = 9.12 if right else 0.22
    s.ellipse(halo_x, 0.92, 4.15, 4.15, fill=None, line=col, line_width=1.3, line_alpha=0.25,
              glow={"radius": 10, "color": col, "alpha": 0.35}, name="!!halo")
    s.rect(10.95 if right else 1.05, 0.80, 1.22, 0.07, fill=col, radius=0.035, name="!!rail",
           glow={"radius": 8, "color": col, "alpha": 0.6})

    # real photo artwork (graded + framed by ensure_photos)
    img_x, img_y, img_w = (9.05 if right else 0.82), 0.92, 3.45
    s.image(ASSETS / spec["ghost"], (8.62 if right else 0.02), 0.72, 4.55, 5.95, name=f"ghost_art_{spec['key']}")
    add_photo(s, f"spot_{spec['key']}", img_x, img_y, img_w, "jet_art")

    # numbered markers over the artwork + matching callout labels below it
    marker_pos = ([(10.10, 1.78), (11.52, 2.86), (10.18, 4.18)] if right
                  else [(1.94, 1.78), (3.32, 2.86), (2.00, 4.18)])
    markers = []
    for i, (mx, my) in enumerate(marker_pos):
        s.ellipse(mx, my, 0.34, 0.34, fill=BG0, line=col, line_width=1.4, text=str(i + 1), size=11.5,
                  bold=True, font=TH.font_mono, color=col, glow={"radius": 7, "color": col, "alpha": 0.5},
                  name=f"marker{i+1}")
        markers.append(f"marker{i+1}")

    # copy block (left when art is right; right when art is left)
    tx = 0.85 if right else 4.45
    tw = 6.2 if right else 8.05
    kicker(s, f"FIGHTER {spec['num']} / 03   ·   {spec['role']}", col, y=0.52, x=tx,
           w=(7.55 if right else tw), name="kicker")
    name_size = {"f22": 54.0, "f35": 50.0, "tpy": 44.0}[spec["key"]]
    name_w = (tw + 1.55) if right else (tw + 0.2)
    s.text(spec["name"], tx - 0.03, 0.90, name_w, 0.82, size=name_size, bold=True, font=TH.font_display, color=TEXT, name="name")
    s.text(spec["tagline"], tx, 1.80, tw - 0.3, 1.0, size=27, bold=True, font=TH.font_display,
           color=col, line_spacing=1.05, name="tagline")
    s.text(spec["body"], tx, 2.94, tw - 0.6 if right else 6.7, 0.92, size=14.8, color=MUTED,
           line_spacing=1.24, name="body")

    # stat tiles (2x2 grid)
    tile_w, tile_h = (2.74 if right else 2.86), 0.98
    for i, (val, lab, sub) in enumerate(spec["stats"]):
        cx = tx + (i % 2) * (tile_w + 0.18)
        cy = 4.00 + (i // 2) * (tile_h + 0.14)
        s.rect(cx, cy, tile_w, tile_h, fill=SURF, line=col, line_alpha=0.34, radius=0.16, name=f"tile{i+1}",
               gradient=[(0.0, mix(SURF, col, 0.07)), (1.0, "#091523")])
        s.rect(cx, cy + 0.16, 0.055, tile_h - 0.32, fill=col, radius=0.027, name=f"tilebar{i+1}")
        s.text(val, cx + 0.20, cy + 0.08, tile_w - 0.3, 0.46, size=27.5, bold=True, font=TH.font_display,
               color=TEXT, name=f"val{i+1}")
        s.text(lab, cx + 0.20, cy + 0.56, tile_w - 0.3, 0.2, size=9.5, bold=True, font=TH.font_mono,
               color=col, char_spacing=1.5, name=f"lab{i+1}")
        s.text(sub, cx + 0.20, cy + 0.74, tile_w - 0.3, 0.2, size=9, font=TH.font_mono, color=MUTED, name=f"sub{i+1}")

    # separator + note under tiles
    s.line(tx, 6.34, tx + tw - 0.45, 6.34, color=col, width=0.9, alpha=0.35, name="call_rule")
    s.text(spec["note"], tx, 6.49, tw + (0.0 if right else 2.0), 0.26, size=9.5, font=TH.font_mono,
           color=MUTED, char_spacing=0.7, name="note")
    # callout labels under the artwork
    bx = 9.05 if right else 0.85
    bw = 3.45
    for i, txt in enumerate(spec["calls"]):
        y = 5.30 + i * 0.40
        s.ellipse(bx, y + 0.02, 0.25, 0.25, fill=BG0, line=col, line_width=1.2, text=str(i + 1), size=9.5,
                  bold=True, font=TH.font_mono, color=col, name=f"callnum{i+1}")
        s.text(txt, bx + 0.36, y - 0.02, bw, 0.3, size=13, color=TEXT, name=f"call{i+1}")
    footer(s, f"FIGHTER {spec['num']} / 03  ·  PUBLIC-DATA ESTIMATE", f"{int(spec['num']) + 3:02d}", col)

    tl = s.animate(auto=True)
    tl.click("kicker", "fade", duration=340, label="kicker")
    tl.with_prev("ghost_num_" + spec["key"], "fade", duration=600, delay=80)
    tl.with_prev("name", "wipe", direction="up", duration=650, ease="out", label="name")
    tl.with_prev("!!rail", "wipe", direction="right" if right else "left", duration=520, delay=100, label="rail")
    tl.with_prev("tagline", "fade", duration=480, delay=140, ease="out", label="tag")
    tl.with_prev("body", "fade", duration=420, delay=180)
    tl.after_prev("!!halo", "zoom", duration=700, ease="out", label="halo")
    tl.after_prev("ghost_art_" + spec["key"], "fade", duration=600, ease="out", label="ghost")
    tl.with_prev("jet_art", "wipe", direction="down", duration=900, ease="inout", label="jet")
    tl.with_prev("jet_art", "path", dy=-0.012, duration=900, ease="inout")
    for i, mk in enumerate(markers):
        tl.with_prev(mk, "zoom", duration=260, ease="out", delay=420 + i * 80)
    tl.after_prev(["tile1", "tile2", "tile3", "tile4"], "fly", direction="bottom", duration=440,
                  ease="out", stagger=90, label="tiles")
    for i in range(1, 5):
        tl.with_prev(f"tilebar{i}", "fade", duration=260, delay=90 + (i - 1) * 60)
        tl.with_prev(f"val{i}", "fade", duration=320, delay=120 + (i - 1) * 60)
    tl.after_prev("call_rule", "wipe", direction="right", duration=360, ease="out", label="callrule")
    for i in range(1, 4):
        tl.after_prev(f"callnum{i}", "zoom", duration=200, ease="out")
        tl.with_prev(f"call{i}", "wipe", direction="right", duration=300, delay=30)
    tl.after_prev("note", "fade", duration=300, label="note")
    tl.after_prev("foot_rule", "wipe", direction="right", duration=480, ease="out", label="foot")
    tl.with_prev("foot_left", "fade", duration=260, delay=60)
    tl.with_prev("foot_page", "fade", duration=260, delay=100)

    t0 = tl.cue_time("name")
    cues = [
        SoundCue("whoosh", max(0.0, cue(tl, "kicker") - 50), gain=0.24, params={"dur": 0.38}),
        SoundCue("impact", max(0.0, t0 - 10), gain=0.34, params={"dur": 0.55}),
        SoundCue("whoosh", t0 + 120, gain=0.28, params={"dur": 0.5, "f0": 220, "f1": 1700}),
        SoundCue("chime", t0 + 200, gain=0.3, params={"freq": {"f22": 659.25, "f35": 698.46, "tpy": 739.99}[spec["key"]], "dur": 1.3}),
        SoundCue("whoosh", cue(tl, "jet") - 60, gain=0.36, params={"dur": 0.7, "f0": 190, "f1": 1600}),
        SoundCue("pop", cue(tl, "tiles"), gain=0.34, params={"freq": 420}),
        SoundCue("ping", cue(tl, "tiles") + 180, gain=0.26, params={"freq": 1174.7}),
        SoundCue("ping", cue(tl, "tiles") + 360, gain=0.26, params={"freq": 1318.5}),
        SoundCue("ping", cue(tl, "callrule") + 120, gain=0.2, params={"freq": 1568.0}),
        SoundCue("sparkle", cue(tl, "note"), gain=0.24, params={"dur": 0.9, "seed": {"f22": 4, "f35": 9, "tpy": 14}[spec["key"]]}),
        SoundCue("chime", cue(tl, "foot"), gain=0.24, params={"freq": 880.0, "dur": 1.0}),
    ]
    hold = 1200
    sound(s, tl, cues, f"f{int(spec['num']) + 3}_{spec['key']}", spec["root"], hold, pad_gain=0.115)
    s.transition(transition, duration_ms=(1300 if transition == "morph" else 450), advance_after=hold)
    raw_key = {"f22": "f22_17", "f35": "f35_12", "tpy": "tpy_14"}[spec["key"]]
    s.notes(spec["notes"] + "\n\nPhoto: " + credit_for(raw_key))


# ===========================================================================
# SLIDE 7 — HEAD TO HEAD NUMBERS
# ===========================================================================
def slide_numbers(deck: Deck) -> None:
    s = deck.add_slide()
    add_bg(s, "bg_compare")
    kicker(s, "HEAD TO HEAD  /  NUMBERS", CY, name="kicker")
    s.text("The scoreboard is never one number.", 0.82, 0.86, 9.4, 0.76, size=34, bold=True, font=TH.font_display, color=TEXT, name="heading")
    s.text("Public estimates — configurations and test conditions differ. Read the shape, not the decimal.", 0.85, 1.58, 9.8, 0.4,
           size=14.5, color=MUTED, name="sub")
    # legend
    lx = 9.55
    for i, (nm, col) in enumerate((("F-22", CY), ("F-35", AM), ("TYPHOON", RO))):
        s.ellipse(lx, 1.02, 0.14, 0.14, fill=col, name=f"leg_dot{i+1}")
        s.text(nm, lx + 0.20, 0.955, 1.0, 0.24, size=10.5, bold=True, font=TH.font_mono, color=col, name=f"leg{i+1}")
        lx += 1.02 if i < 2 else 0.0

    metrics = [
        ("MAX SPEED", "MACH", [("F-22", 2.25, "2.25", CY, "f22"), ("F-35", 1.60, "1.60", AM, "f35"), ("TYPHOON", 2.00, "2.00+", RO, "tpy")], 2.40),
        ("SUPERCRUISE", "MACH · DRY", [("F-22", 1.80, "~1.8", CY, "f22"), ("F-35", 0.0, "none", AM, "f35"), ("TYPHOON", 1.50, "~1.5", RO, "tpy")], 2.00),
        ("AB THRUST", "×1,000 LBF", [("F-22", 70.0, "70", CY, "f22"), ("F-35", 43.0, "43", AM, "f35"), ("TYPHOON", 40.0, "40", RO, "tpy")], 76.0),
        ("EMPTY WEIGHT", "×1,000 LB", [("F-22", 43.34, "43.3", CY, "f22"), ("F-35", 29.30, "29.3", AM, "f35"), ("TYPHOON", 24.70, "24.7", RO, "tpy")], 46.0),
    ]
    x_label, x_bar, bar_w = 0.86, 2.72, 7.55
    y0, row_h = 2.28, 1.12
    for mi, (title, unit, rows, vmax) in enumerate(metrics):
        y = y0 + mi * row_h
        s.text(title, x_label, y + 0.04, 1.85, 0.3, size=12, bold=True, font=TH.font_mono, color=TEXT, char_spacing=1.2, name=f"m{mi+1}_title")
        s.text(unit, x_label, y + 0.30, 1.75, 0.22, size=8.5, font=TH.font_mono, color=MUTED, char_spacing=1.0, name=f"m{mi+1}_unit")
        s.line(0.85, y + 0.93, 12.48, y + 0.93, color=TEXT, width=0.7, alpha=0.10, name=f"m{mi+1}_rule")
        for bi, (nm, val, txt, col, key) in enumerate(rows):
            by = y + 0.02 + bi * 0.27
            s.text(nm, 2.10, by - 0.015, 0.60, 0.2, size=7.5, bold=True, font=TH.font_mono, color=col, align="right", name=f"m{mi+1}_n{bi+1}")
            s.rect(x_bar, by, bar_w, 0.17, fill="#0B192B", alpha=0.9, radius=0.085, line=col, line_alpha=0.18, line_width=0.6, name=f"m{mi+1}_track{bi+1}")
            w_val = max(0.0, bar_w * val / vmax) if val > 0 else 0.0
            if w_val > 0.02:
                s.rect(x_bar, by, w_val, 0.17, fill=col, radius=0.085, alpha=0.9, name=f"m{mi+1}_bar{bi+1}",
                       glow={"radius": 6, "color": col, "alpha": 0.35})
            s.text(txt, x_bar + bar_w + 0.14, by - 0.04, 1.2, 0.26, size=14, bold=True, font=TH.font_mono,
                   color=col if val > 0 else MUTED, name=f"m{mi+1}_val{bi+1}")
    s.text("Bars scaled within each row; no single row decides a fight. Supercruise = sustained supersonic without afterburner; F-35 is not a supercruiser.",
           0.86, 6.74, 11.6, 0.3, size=9.8, font=TH.font_mono, color=MUTED, name="fineprint")
    footer(s, "PUBLIC-DATA ESTIMATES  ·  CONFIGURATION DEPENDENT", "07", CY)

    tl = s.animate(auto=True)
    tl.click("kicker", "fade", duration=300, label="kicker")
    tl.with_prev("heading", "wipe", direction="up", duration=600, ease="out", label="heading")
    tl.with_prev("sub", "fade", duration=420, delay=120)
    for i in range(3):
        tl.with_prev(f"leg_dot{i+1}", "zoom", duration=220, delay=140 + i * 60)
        tl.with_prev(f"leg{i+1}", "fade", duration=240, delay=160 + i * 60)
    for mi, (title, unit, rows, vmax) in enumerate(metrics, start=1):
        tl.after_prev(f"m{mi}_title", "wipe", direction="right", duration=300, ease="out", label=f"m{mi}")
        tl.with_prev(f"m{mi}_unit", "fade", duration=240, delay=40)
        tl.with_prev(f"m{mi}_rule", "wipe", direction="right", duration=380, delay=20)
        for bi in range(1, 4):
            tl.with_prev(f"m{mi}_n{bi}", "fade", duration=200, delay=60 + (bi - 1) * 30)
        for bi in range(1, 4):
            tl.with_prev(f"m{mi}_track{bi}", "fade", duration=220, delay=40 + (bi - 1) * 25)
        labels = [f"m{mi}_bar{bi}" for bi, (_, val, _t, _c, _k) in enumerate(rows, start=1) if val > 0]
        none_labels = [f"m{mi}_val{bi}" for bi, (_, val, _t, _c, _k) in enumerate(rows, start=1) if val <= 0]
        tl.after_prev(labels, "wipe", direction="right", duration=560, ease="out", stagger=120, label=f"b{mi}")
        tl.with_prev([f"m{mi}_val{bi}" for bi in range(1, 4)], "fade", duration=240, delay=260)
        if none_labels:
            for nm in none_labels:
                tl.with_prev(nm, "fade", duration=240, delay=120)
    tl.after_prev("fineprint", "fade", duration=380, label="fine")
    tl.after_prev("foot_rule", "wipe", direction="right", duration=420, ease="out")
    tl.with_prev("foot_left", "fade", duration=260, delay=60)
    tl.with_prev("foot_page", "fade", duration=260, delay=100)

    cues = []
    for mi in range(1, 5):
        t = cue(tl, f"m{mi}")
        cues += [
            SoundCue("whoosh", max(0.0, t - 40), gain=0.22, params={"dur": 0.32, "f0": 400, "f1": 1800, "seed": mi}),
            SoundCue("ping", t + 40, gain=0.2, params={"freq": 880 + mi * 90}),
            SoundCue("pop", cue(tl, f"b{mi}") + 40, gain=0.28, params={"freq": 380 + mi * 60}),
            SoundCue("click", cue(tl, f"b{mi}") + 560, gain=0.16, params={"freq": 1400 + mi * 100}),
        ]
    cues += [
        SoundCue("chime", cue(tl, "fine"), gain=0.3, params={"freq": 783.99, "dur": 1.2}),
        SoundCue("sparkle", cue(tl, "fine") + 160, gain=0.2, params={"dur": 0.8, "seed": 6}),
    ]
    hold = 1200
    sound(s, tl, cues, "f7_numbers", 87.31, hold, pad_gain=0.105)
    s.transition("fade", duration_ms=450, advance_after=hold)
    s.notes("Bar comparison, all rows scaled within themselves: max speed (Mach, public estimates): F-22 2.25, "
            "F-35 1.6, Typhoon 2.0+; supercruise: F-22 ~1.8, Typhoon ~1.5, F-35 none; afterburner thrust (1,000 lbf): "
            "F-22 70 (2x35k), F-35 43 (1x43k), Typhoon 40 (2x20k); empty weight (1,000 lb): F-22 43.3, F-35A 29.3, "
            "Typhoon 24.7. Figures vary by source, configuration and test conditions.")


# ===========================================================================
# SLIDE 8 — EDITORIAL EMPHASIS MATRIX
# ===========================================================================
def slide_matrix(deck: Deck) -> None:
    s = deck.add_slide()
    add_bg(s, "bg_dna")
    kicker(s, "DESIGN EMPHASIS  /  03", RO, name="kicker")
    s.text("Built for different fights.", 0.82, 0.84, 9.0, 0.86, size=41, bold=True, font=TH.font_display, color=TEXT, name="heading")
    s.text("An editorial read of where each design spends its trade-offs — not a numerical scorecard.", 0.85, 1.70, 11.2, 0.4,
           size=15, color=MUTED, name="sub")
    traits = ["STEALTH SHAPING", "SPEED / SUPERCRUISE", "CLOSE-IN AGILITY", "SENSOR FUSION", "MULTIROLE BREADTH"]
    cols = [("F-22 RAPTOR", CY, [5, 5, 4, 4, 2]), ("F-35 LIGHTNING II", AM, [5, 2, 3, 5, 5]), ("EUROFIGHTER TYPHOON", RO, [2, 4, 5, 3, 4])]
    for ci, (name, col, scores) in enumerate(cols):
        x = 0.85 + ci * 3.96
        s.rect(x, 2.28, 3.76, 4.28, fill=SURF, line=col, line_alpha=0.42, radius=0.24, name=f"card{ci+1}",
               gradient=[(0.0, mix(SURF, col, 0.07)), (1.0, "#091423")], shadow={"blur": 20, "dist": 8, "dir": 90, "alpha": 0.4})
        s.rect(x + 0.26, 2.50, 0.58, 0.07, fill=col, radius=0.035, name=f"ctop{ci+1}", glow={"radius": 7, "color": col, "alpha": 0.6})
        s.text(name, x + 0.26, 2.66, 3.2, 0.4, size=20.5, bold=True, font=TH.font_display, color=col, name=f"cname{ci+1}")
        s.line(x + 0.26, 3.13, x + 3.48, 3.13, color=col, width=0.8, alpha=0.32, name=f"crule{ci+1}")
        for ti, (trait, score) in enumerate(zip(traits, scores)):
            y = 3.30 + ti * 0.63
            s.text(trait, x + 0.26, y, 2.6, 0.22, size=7.8, bold=True, font=TH.font_mono, color=MUTED if score < 4 else TEXT, char_spacing=0.9, name=f"t{ci+1}_{ti+1}")
            for di in range(5):
                dx = x + 0.26 + di * 0.29
                filled = di < score
                s.ellipse(dx, y + 0.27, 0.15, 0.15, fill=col if filled else "#0B1A2C",
                          line=col if filled else MUTED, line_width=0.7, line_alpha=0.95 if filled else 0.28,
                          alpha=1.0 if filled else 0.9, name=f"d{ci+1}_{ti+1}_{di+1}",
                          glow={"radius": 5, "color": col, "alpha": 0.5} if filled else None)
            s.text(str(score), x + 2.78, y + 0.18, 0.75, 0.28, size=14, bold=True, font=TH.font_mono, color=col, align="right", name=f"s{ci+1}_{ti+1}")
    s.text("Filled dots = relative emphasis (editorial, 1–5). Typhoon's reduced-RCS features and EW are real but it is not a stealth-shaped design.",
           0.86, 6.74, 11.7, 0.3, size=9.8, font=TH.font_mono, color=MUTED, name="fineprint")
    footer(s, "EDITORIAL FRAMEWORK  ·  NOT A SCORECARD", "08", RO)

    tl = s.animate(auto=True)
    tl.click("kicker", "fade", duration=300, label="kicker")
    tl.with_prev("heading", "wipe", direction="up", duration=600, ease="out", label="heading")
    tl.with_prev("sub", "fade", duration=420, delay=120)
    for ci in range(3):
        tl.after_prev(f"card{ci+1}", "fly", direction="bottom", duration=480, ease="out", label=f"card{ci+1}")
        tl.with_prev(f"ctop{ci+1}", "wipe", direction="right", duration=300, delay=100)
        tl.with_prev(f"cname{ci+1}", "fade", duration=320, delay=140)
        tl.with_prev(f"crule{ci+1}", "wipe", direction="right", duration=380, delay=100)
        for ti in range(5):
            # one short block per row: label + all five dots (staggered) + score
            tl.after_prev(f"t{ci+1}_{ti+1}", "fade", duration=200, ease="out", label=f"row{ci+1}_{ti+1}")
            for di in range(5):
                tl.with_prev(f"d{ci+1}_{ti+1}_{di+1}", "zoom", duration=150, ease="out", delay=25 + di * 35)
            tl.with_prev(f"s{ci+1}_{ti+1}", "fade", duration=200, delay=80)
    tl.after_prev("fineprint", "fade", duration=360, label="fine")
    tl.after_prev("foot_rule", "wipe", direction="right", duration=450, ease="out")
    tl.with_prev("foot_left", "fade", duration=260)
    tl.with_prev("foot_page", "fade", duration=260)

    cues = [
        SoundCue("whoosh", max(0.0, cue(tl, "heading") - 50), gain=0.24, params={"dur": 0.4}),
    ]
    for ci in range(3):
        t0 = cue(tl, f"card{ci+1}")
        cues.append(SoundCue("whoosh", max(0.0, t0 - 50), gain=0.24, params={"dur": 0.36, "seed": ci + 6}))
        cues.append(SoundCue("chime", t0 + 160, gain=0.26, params={"freq": (659.25, 698.46, 739.99)[ci], "dur": 1.1}))
        for ti in range(5):
            tr = cue(tl, f"row{ci+1}_{ti+1}")
            cues.append(SoundCue("ping", tr + 40, gain=0.16, params={"freq": 740 + ti * 110 + ci * 45}))
    cues += [
        SoundCue("ping", cue(tl, "fine"), gain=0.24, params={"freq": 1567.98}),
        SoundCue("sparkle", cue(tl, "fine") + 120, gain=0.24, params={"dur": 0.9, "seed": 11}),
    ]
    hold = 1200
    sound(s, tl, cues, "f8_matrix", 98.0, hold, pad_gain=0.105)
    s.transition("fade", duration_ms=450, advance_after=hold)
    s.notes("Editorial emphasis matrix (1-5), not a scorecard. Stealth: F-22/F-35 5, Typhoon 2. Speed/supercruise: "
            "F-22 5, Typhoon 4, F-35 2. Close-in agility: Typhoon 5, F-22 4, F-35 3. Sensor fusion: F-35 5, F-22 4, "
            "Typhoon 3. Multirole breadth: F-35 5, Typhoon 4, F-22 2.")


# ===========================================================================
# SLIDE 9 — TWO WAYS TO SURVIVE
# ===========================================================================
def slide_modes(deck: Deck) -> None:
    s = deck.add_slide()
    add_bg(s, "bg_modes")
    kicker(s, "SURVIVABILITY  /  04", AM, name="kicker")
    s.text("Two ways to survive the first exchange.", 0.82, 0.84, 11.6, 0.86, size=40, bold=True, font=TH.font_display, color=TEXT, name="heading")
    s.text("Stealth is an architecture. Speed and electronic warfare are a posture. Both aim at the same thing: decision advantage.", 0.85, 1.70, 11.2, 0.4,
           size=15, color=MUTED, name="sub")

    # left card
    s.rect(0.85, 2.30, 5.62, 3.42, fill=SURF, line=CY, line_alpha=0.5, radius=0.26, name="left_card",
           gradient=[(0.0, "#0D2035"), (1.0, "#081422")], shadow={"blur": 22, "dist": 9, "dir": 90, "alpha": 0.42})
    s.rect(0.85, 2.30, 0.09, 3.42, fill=CY, radius=0.045, name="left_strip")
    s.text("LOW OBSERVABILITY FIRST", 1.18, 2.58, 4.9, 0.3, size=11.5, bold=True, font=TH.font_mono, color=CY, char_spacing=2.1, name="left_tag")
    add_photo(s, "chip_f22", 5.05, 2.48, 0.62, "left_chip1")
    add_photo(s, "chip_f35", 5.50, 2.56, 0.62, "left_chip2")
    s.text("Be hard to see.\nHit from nowhere.", 1.18, 2.95, 3.8, 0.80, size=23.5, bold=True, font=TH.font_display,
           color=TEXT, line_spacing=1.02, name="left_h")
    s.text("F-22 · F-35  —  fifth-gen shaping hides airframe, weapons and signature; fused sensors let the pilot fight before the enemy knows anyone is there.",
           1.18, 3.82, 4.92, 0.86, size=12.8, color=MUTED, line_spacing=1.18, name="left_body")
    left_b = ["Shaping + radar-absorbent materials", "Internal weapons bays", "AESA + EW suite + fused cockpit"]
    for i, txt in enumerate(left_b):
        s.ellipse(1.20, 4.83 + i * 0.27, 0.09, 0.09, fill=CY, name=f"lb_dot{i+1}")
        s.text(txt, 1.40, 4.77 + i * 0.27, 4.5, 0.25, size=12.5, color=TEXT, name=f"lb{i+1}")

    # right card
    s.rect(6.86, 2.30, 5.62, 3.42, fill=SURF, line=RO, line_alpha=0.5, radius=0.26, name="right_card",
           gradient=[(0.0, "#20182B"), (1.0, "#0C1320")], shadow={"blur": 22, "dist": 9, "dir": 90, "alpha": 0.42})
    s.rect(12.39, 2.30, 0.09, 3.42, fill=RO, radius=0.045, name="right_strip")
    s.text("KINETIC + ELECTRONIC EDGE", 7.19, 2.58, 4.9, 0.3, size=11.5, bold=True, font=TH.font_mono, color=RO, char_spacing=2.1, name="right_tag")
    add_photo(s, "chip_tpy", 11.48, 2.48, 0.68, "right_chip")
    s.text("See first. Fly faster. Disrupt.", 7.19, 2.95, 4.1, 0.50, size=23.5, bold=True, font=TH.font_display, color=TEXT, name="right_h")
    s.text("Eurofighter Typhoon  —  a 4.5-generation canard-delta that aims to arrive with more energy, find targets passively with IRST, and bend the electronic spectrum with DASS.",
           7.19, 3.84, 4.92, 0.84, size=13.2, color=MUTED, line_spacing=1.18, name="right_body")
    right_b = ["Canard-delta agility + supercruise", "PIRATE IRST · CAPTOR-E AESA", "DASS electronic warfare · Meteor BVR"]
    for i, txt in enumerate(right_b):
        s.ellipse(7.21, 4.83 + i * 0.27, 0.09, 0.09, fill=RO, name=f"rb_dot{i+1}")
        s.text(txt, 7.41, 4.77 + i * 0.27, 4.6, 0.25, size=12.5, color=TEXT, name=f"rb{i+1}")

    # VS medallion
    s.ellipse(6.18, 3.52, 0.98, 0.98, fill=BG0, line=TEXT, line_width=1.2, line_alpha=0.55, text="VS", size=24,
              bold=True, font=TH.font_display, color=TEXT, glow={"radius": 12, "color": VIOLET, "alpha": 0.4}, name="vs")

    # kill chain
    chain = [("SEE FIRST", CY, 0.85, 2.55), ("DECIDE FIRST", TEXT, 3.95, 2.75), ("SHOOT FIRST", RO, 7.25, 2.75)]
    for i, (txt, col, x, w) in enumerate(chain):
        s.rect(x, 6.03, w, 0.44, fill=SURF2, line=col, line_alpha=0.65, radius=0.22, text=txt, size=11.5, bold=True,
               font=TH.font_mono, color=col, margins=(0.04, 0.01, 0.04, 0.01), name=f"chain{i+1}")
        if i < 2:
            s.line(x + w + 0.08, 6.25, x + w + 0.40, 6.25, color=col, width=1.4, alpha=0.8, arrow=True, name=f"chain_arrow{i+1}")
    s.text("Same kill chain · three different routes", 10.25, 6.14, 2.25, 0.24, size=9.5, font=TH.font_mono, color=MUTED,
           align="right", char_spacing=0.9, name="chain_note")
    footer(s, "EDITORIAL ANALYSIS  ·  PUBLIC-DATA ESTIMATES", "09", AM)

    tl = s.animate(auto=True)
    tl.click("kicker", "fade", duration=300, label="kicker")
    tl.with_prev("heading", "wipe", direction="up", duration=600, ease="out", label="heading")
    tl.with_prev("sub", "fade", duration=420, delay=120)
    tl.after_prev("left_card", "fly", direction="left", duration=560, ease="out", label="left")
    tl.with_prev("left_strip", "wipe", direction="down", duration=380, delay=120)
    tl.with_prev("left_tag", "fade", duration=280, delay=160)
    tl.with_prev(["left_chip1", "left_chip2"], "zoom", duration=360, delay=220, ease="out")
    tl.with_prev("left_h", "fade", duration=400, delay=220, ease="out")
    tl.with_prev("left_body", "fade", duration=380, delay=300)
    for i in range(1, 4):
        tl.after_prev(f"lb_dot{i}", "zoom", duration=180, ease="out")
        tl.with_prev(f"lb{i}", "wipe", direction="right", duration=300, delay=30)
    tl.after_prev("right_card", "fly", direction="right", duration=560, ease="out", label="right")
    tl.with_prev("right_strip", "wipe", direction="down", duration=380, delay=120)
    tl.with_prev("right_tag", "fade", duration=280, delay=160)
    tl.with_prev("right_chip", "zoom", duration=360, delay=220, ease="out")
    tl.with_prev("right_h", "fade", duration=400, delay=220, ease="out")
    tl.with_prev("right_body", "fade", duration=380, delay=300)
    for i in range(1, 4):
        tl.after_prev(f"rb_dot{i}", "zoom", duration=180, ease="out")
        tl.with_prev(f"rb{i}", "wipe", direction="right", duration=300, delay=30)
    tl.after_prev("vs", "zoom", duration=440, ease="out", label="vs")
    tl.with_prev("vs", "spin", by=360, duration=700, ease="inout")
    tl.after_prev("chain1", "wipe", direction="right", duration=360, ease="out", label="chain")
    tl.with_prev("chain_arrow1", "wipe", direction="right", duration=240, delay=80)
    tl.after_prev("chain2", "wipe", direction="right", duration=360, ease="out")
    tl.with_prev("chain_arrow2", "wipe", direction="right", duration=240, delay=80)
    tl.after_prev("chain3", "wipe", direction="right", duration=360, ease="out")
    tl.with_prev("chain3", "pulse", duration=220, delay=320)
    tl.with_prev("chain_note", "fade", duration=340, delay=180)

    cues = [
        SoundCue("whoosh", cue(tl, "left") - 70, gain=0.34, params={"dur": 0.5, "f0": 240, "f1": 1500}),
        SoundCue("chime", cue(tl, "left") + 240, gain=0.26, params={"freq": 659.25, "dur": 1.2}),
        *[SoundCue("pop", cue(tl, "left") + 620 + i * 140, gain=0.28, params={"freq": 420 + i * 90}) for i in range(3)],
        SoundCue("whoosh", cue(tl, "right") - 70, gain=0.34, params={"dur": 0.5, "f0": 300, "f1": 1700, "seed": 5}),
        SoundCue("chime", cue(tl, "right") + 240, gain=0.26, params={"freq": 739.99, "dur": 1.2}),
        *[SoundCue("pop", cue(tl, "right") + 620 + i * 140, gain=0.28, params={"freq": 460 + i * 90}) for i in range(3)],
        SoundCue("impact", cue(tl, "vs") - 20, gain=0.5, params={"dur": 0.6}),
        SoundCue("riser", cue(tl, "chain") - 120, gain=0.2, params={"dur": max(0.5, (cue(tl, "chain") + 700 - cue(tl, "chain") + 120) / 1000.0), "f0": 200, "f1": 1100}),
        SoundCue("ping", cue(tl, "chain"), gain=0.3, params={"freq": 1318.5}),
        SoundCue("ping", cue(tl, "chain") + 420, gain=0.3, params={"freq": 1568.0}),
        SoundCue("impact", cue(tl, "chain") + 840, gain=0.42, params={"dur": 0.5}),
    ]
    hold = 1200
    sound(s, tl, cues, "f9_modes", 103.83, hold, pad_gain=0.11, pad_chord=(1.0, 1.5, 2.0, 3.0))
    s.transition("fade", duration_ms=450, advance_after=hold)
    s.notes("Survivability approaches. F-22 and F-35: low-observable shaping + internal carriage + fused sensors. "
            "Typhoon: 4.5-gen kinetic performance + IRST (PIRATE) + AESA upgrade (CAPTOR-E) + DASS EW + Meteor BVRAAM; "
            "reduced RCS features exist but it is not a stealth-shaped type. Kill chain chain: see first, decide first, shoot first.")


# ===========================================================================
# SLIDE 10 — TIMELINE
# ===========================================================================
def slide_timeline(deck: Deck) -> None:
    s = deck.add_slide()
    add_bg(s, "bg_timeline")
    kicker(s, "THREE ERAS  /  ONE MISSION", CY, name="kicker")
    s.text("From first flight to today.", 0.82, 0.84, 9.0, 0.86, size=41, bold=True, font=TH.font_display, color=TEXT, name="heading")
    s.text("Three programs, three eras of the same argument about how air superiority is won.", 0.85, 1.70, 11.2, 0.4,
           size=15, color=MUTED, name="sub")

    X0, X1 = 3.25, 12.45
    Y_AXIS = 2.30

    def X(year: float) -> float:
        return X0 + (year - 1992.0) / (2026.0 - 1992.0) * (X1 - X0)

    # axis line + ticks
    s.line(X0, Y_AXIS, X1, Y_AXIS, color=TEXT, width=1.2, alpha=0.5, name="axis")
    tick_labels = []
    for yr in (1995, 2000, 2005, 2010, 2015, 2020, 2025):
        tx = X(yr)
        s.line(tx, Y_AXIS - 0.07, tx, Y_AXIS + 0.07, color=TEXT, width=1.0, alpha=0.45, name=f"tick_{yr}")
        s.text(str(yr), tx - 0.3, Y_AXIS - 0.31, 0.6, 0.24, size=10, font=TH.font_mono, color=MUTED, align="center", name=f"yr_{yr}")
        tick_labels.append(f"yr_{yr}")
    # TODAY marker
    xt = X(2026)
    s.line(xt, 1.98, xt, 6.20, color=CY, width=1.0, alpha=0.38, dash="dash", name="today_line")
    s.text("TODAY", xt - 0.62, 6.24, 0.62, 0.22, size=9, bold=True, font=TH.font_mono, color=CY, align="right", char_spacing=1.2, name="today_lbl")

    lanes = [
        ("F-22 RAPTOR", "AIR DOMINANCE", CY, 3.12,
         1997, 2012,
         [(1997, "1997", "First flight", "up"), (2005, "2005", "IOC · Dec", "down"), (2012, "2012", "Final delivery", "up")]),
        ("F-35 LIGHTNING II", "SENSOR FUSION", AM, 4.42,
         2006, 2025,
         [(2006, "2006", "First flight", "up"), (2016, "2016", "IOC · F-35A", "down"), (2025, "2025", "1,000+ delivered", "up")]),
        ("TYPHOON", "AIR DEFENCE", RO, 5.72,
         1994, 2025,
         [(1994, "1994", "First flight", "up"), (2003, "2003", "Service entry", "down"), (2025, "2025", "T4 · AESA era", "up")]),
    ]
    for li, (name, sub, col, y, y0, y1, events) in enumerate(lanes):
        # left label column
        s.rect(0.85, y - 0.18, 0.055, 0.38, fill=col, radius=0.027, name=f"lane_bar{li+1}")
        s.text(name, 1.02, y - 0.24, 2.2, 0.30, size=15.5, bold=True, font=TH.font_display, color=col, name=f"lane_name{li+1}")
        s.text(sub, 1.02, y + 0.07, 2.2, 0.22, size=9.5, bold=True, font=TH.font_mono, color=MUTED, char_spacing=1.6, name=f"lane_sub{li+1}")
        # track
        s.rect(X(X0_BAR := y0), y - 0.035, X(y1) - X(y0), 0.07, fill=col, alpha=0.28, radius=0.035, name=f"lane_track{li+1}")
        s.rect(X(y0), y - 0.05, X(y1) - X(y0), 0.10, fill=col, alpha=0.85, radius=0.05, name=f"lane_fill{li+1}",
               glow={"radius": 5, "color": col, "alpha": 0.35})
        for ei, (yr, ytxt, evt, pos) in enumerate(events):
            ex = X(yr)
            if pos == "up":
                ly = y - 0.64
                s.line(ex, y - 0.12, ex, y - 0.24, color=col, width=0.9, alpha=0.5, name=f"stem{li+1}_{ei+1}")
            else:
                ly = y + 0.27
                s.line(ex, y + 0.12, ex, y + 0.24, color=col, width=0.9, alpha=0.5, name=f"stem{li+1}_{ei+1}")
            s.ellipse(ex - 0.115, y - 0.115, 0.23, 0.23, fill=BG0, line=col, line_width=1.8,
                      glow={"radius": 7, "color": col, "alpha": 0.55}, name=f"dot{li+1}_{ei+1}")
            s.ellipse(ex - 0.045, y - 0.045, 0.09, 0.09, fill=col, name=f"dotc{li+1}_{ei+1}")
            s.text(ytxt, ex - 0.72, ly, 1.44, 0.22, size=10.5, bold=True, font=TH.font_mono, color=col, align="center", name=f"evy{li+1}_{ei+1}")
            s.text(evt, ex - 0.82, ly + 0.20, 1.64, 0.22, size=10.5, color=TEXT, align="center", name=f"evt{li+1}_{ei+1}")

    s.text("Dates: first flight, IOC / service entry and selected public milestones. Deliveries and upgrade timing are approximate public estimates.",
           0.86, 6.74, 11.7, 0.3, size=9.8, font=TH.font_mono, color=MUTED, name="fineprint")
    footer(s, "PROGRAM MILESTONES  ·  PUBLIC-DATA ESTIMATES", "10", CY)

    tl = s.animate(auto=True)
    tl.click("kicker", "fade", duration=300, label="kicker")
    tl.with_prev("heading", "wipe", direction="up", duration=600, ease="out", label="heading")
    tl.with_prev("sub", "fade", duration=400, delay=120)
    tl.after_prev("axis", "wipe", direction="right", duration=950, ease="out", label="axis")
    for yr in tick_labels:
        tl.with_prev(yr, "fade", duration=180, delay=40)
    tl.with_prev("today_line", "wipe", direction="down", duration=650, delay=120)
    tl.with_prev("today_lbl", "fade", duration=300, delay=200)
    for li in range(3):
        tl.after_prev(f"lane_bar{li+1}", "wipe", direction="up", duration=300, ease="out", label=f"lane{li+1}")
        tl.with_prev(f"lane_name{li+1}", "wipe", direction="right", duration=380, delay=30)
        tl.with_prev(f"lane_sub{li+1}", "fade", duration=260, delay=80)
        tl.with_prev(f"lane_track{li+1}", "fade", duration=300)
        tl.after_prev(f"lane_fill{li+1}", "wipe", direction="right", duration=620, ease="out", label=f"fill{li+1}")
        for ei in range(3):
            tl.after_prev(f"dot{li+1}_{ei+1}", "zoom", duration=240, ease="out")
            tl.with_prev(f"dotc{li+1}_{ei+1}", "zoom", duration=180, delay=40)
            tl.with_prev(f"stem{li+1}_{ei+1}", "wipe", direction=("down" if ei == 1 else "up"), duration=160)
            tl.with_prev(f"evy{li+1}_{ei+1}", "fade", duration=220, delay=40)
            tl.with_prev(f"evt{li+1}_{ei+1}", "fade", duration=240, delay=90)
    tl.after_prev("fineprint", "fade", duration=360, label="fine")
    tl.after_prev("foot_rule", "wipe", direction="right", duration=450, ease="out")
    tl.with_prev("foot_left", "fade", duration=260)
    tl.with_prev("foot_page", "fade", duration=260)

    cues = [
        SoundCue("whoosh", cue(tl, "axis") - 60, gain=0.26, params={"dur": 0.5, "f0": 200, "f1": 1500}),
    ]
    for li, (_, _, col, *_rest) in enumerate(lanes, start=1):
        t = cue(tl, f"lane{li}")
        cues.append(SoundCue("whoosh", max(0.0, t - 50), gain=0.24, params={"dur": 0.36, "seed": li + 8}))
        cues.append(SoundCue("ping", cue(tl, f"fill{li}") + 100, gain=0.28, params={"freq": (987.77, 880.0, 783.99)[li - 1]}))
        # milestone plucks
        for k in range(3):
            cues.append(SoundCue("pop", cue(tl, f"fill{li}") + 300 + k * 280, gain=0.24, params={"freq": 420 + li * 70 + k * 110}))
    cues += [
        SoundCue("chime", cue(tl, "fine"), gain=0.3, params={"freq": 1046.5, "dur": 1.3}),
        SoundCue("sparkle", cue(tl, "fine") + 160, gain=0.22, params={"dur": 0.9, "seed": 13}),
    ]
    hold = 1300
    sound(s, tl, cues, "f10_timeline", 82.41, hold, pad_gain=0.11)
    s.transition("fade", duration_ms=450, advance_after=hold)
    s.notes("Timeline: F-22 first flight 1997, IOC Dec 2005, final delivery 2012 (195 built incl. test). F-35 first "
            "flight 2006, F-35A IOC 2016, 1,000+ delivered across the family (2025 marker approximate). Typhoon first "
            "flight 1994, service entry 2003, Tranche 4 / AESA era in the 2020s (2025 marker approximate).")


# ===========================================================================
# SLIDE 11 — VERDICT
# ===========================================================================
def slide_verdict(deck: Deck) -> None:
    s = deck.add_slide()
    add_bg(s, "bg_verdict")
    kicker(s, "THE VERDICT  /  CHOOSE YOUR DOCTRINE", RO, name="kicker")
    s.text("Different bets. Same sky.", 0.82, 0.84, 9.0, 0.86, size=42, bold=True, font=TH.font_display, color=TEXT, name="heading")
    s.text("There is no overall winner — only the right trade-off for a given mission, budget and alliance.", 0.85, 1.70, 11.2, 0.4,
           size=15, color=MUTED, name="sub")
    cards = [
        ("F-22 RAPTOR", CY, "f22", "BEST WHEN…", "You must own the\ncontested sky.", "High-end air superiority: stealth, supercruise, altitude and speed in one package."),
        ("F-35 LIGHTNING II", AM, "f35", "BEST WHEN…", "You need the network's\neyes and sword.", "Sensor fusion, connectivity and multirole reach across three variants and allied fleets."),
        ("EUROFIGHTER TYPHOON", RO, "tpy", "BEST WHEN…", "You need speed, agility\nand quick reaction.", "Air policing, QRA and high-tempo BVR combat — with a deep sensor/EW upgrade spiral."),
    ]
    for i, (name, col, key, lab, statement, body) in enumerate(cards):
        x = 0.85 + i * 3.96
        s.rect(x, 2.32, 3.66, 2.98, fill=SURF, line=col, line_alpha=0.52, radius=0.24, name=f"vcard{i+1}",
               gradient=[(0.0, mix(SURF, col, 0.08)), (1.0, "#081422")], shadow={"blur": 22, "dist": 9, "dir": 90, "alpha": 0.45})
        s.rect(x + 0.26, 2.54, 0.56, 0.065, fill=col, radius=0.032, name=f"vtop{i+1}", glow={"radius": 7, "color": col, "alpha": 0.6})
        nsize = 18.0 if i < 2 else 14.2
        s.text(name, x + 0.26, 2.70, 2.6, 0.34, size=nsize, bold=True, font=TH.font_display, color=col, name=f"vname{i+1}")
        s.text(lab, x + 0.26, 3.10, 2.4, 0.2, size=9, bold=True, font=TH.font_mono, color=MUTED, char_spacing=1.8, name=f"vlab{i+1}")
        s.text(statement, x + 0.26, 3.38, 3.15, 0.86, size=20, bold=True, font=TH.font_display, color=TEXT, line_spacing=1.08, name=f"vstmt{i+1}")
        s.text(body, x + 0.26, 4.36, 3.1, 0.74, size=12.2, color=MUTED, line_spacing=1.18, name=f"vbody{i+1}")
        add_photo(s, f"chip_{key}", x + 2.82, 2.44, 0.66, f"vicon{i+1}")

    s.text("“No single number wins. Doctrine decides which trade-off matters.”", 0.85, 5.72, 11.65, 0.58, size=24.5,
           font=TH.font_display, color=TEXT, align="center", name="quote")
    s.rect(4.70, 6.36, 3.94, 0.075, fill=RO, radius=0.037, name="quote_line", glow={"radius": 8, "color": RO, "alpha": 0.55})
    s.text("Editorial synthesis · based on public specifications and program descriptions", 0.85, 6.62, 11.65, 0.26, size=10.5,
           font=TH.font_mono, color=MUTED, align="center", char_spacing=1.0, name="fineprint")
    footer(s, "VERDICT  ·  EDITORIAL ANALYSIS", "11", RO)

    tl = s.animate(auto=True)
    tl.click("kicker", "fade", duration=300, label="kicker")
    tl.with_prev("heading", "wipe", direction="up", duration=600, ease="out", label="heading")
    tl.with_prev("sub", "fade", duration=420, delay=120)
    for i in range(1, 4):
        tl.after_prev(f"vcard{i}", "fly", direction="bottom", duration=500, ease="out", label=f"vcard{i}")
        tl.with_prev(f"vtop{i}", "wipe", direction="right", duration=280, delay=100)
        tl.with_prev(f"vname{i}", "fade", duration=260, delay=140)
        tl.with_prev(f"vlab{i}", "fade", duration=220, delay=180)
        tl.with_prev(f"vstmt{i}", "wipe", direction="up", duration=380, delay=220, ease="out")
        tl.with_prev(f"vbody{i}", "fade", duration=360, delay=280)
        tl.with_prev(f"vicon{i}", "zoom", duration=360, delay=200, ease="out")
    tl.after_prev("quote", "wipe", direction="up", duration=620, ease="out", label="quote")
    tl.after_prev("quote_line", "wipe", direction="right", duration=520, ease="out", label="line")
    tl.with_prev("quote_line", "pulse", duration=260, delay=450)
    tl.after_prev("fineprint", "fade", duration=360, label="fine")
    tl.after_prev("foot_rule", "wipe", direction="right", duration=420, ease="out")
    tl.with_prev("foot_left", "fade", duration=250)
    tl.with_prev("foot_page", "fade", duration=250)

    cues = [
        SoundCue("whoosh", max(0.0, cue(tl, "heading") - 50), gain=0.24, params={"dur": 0.4}),
        *[SoundCue("whoosh", cue(tl, f"vcard{i}") - 60, gain=0.24, params={"dur": 0.38, "seed": i + 12}) for i in range(1, 4)],
        *[SoundCue("chime", cue(tl, f"vcard{i}") + 180, gain=0.27, params={"freq": (659.25, 698.46, 739.99)[i - 1], "dur": 1.2}) for i in range(1, 4)],
        SoundCue("riser", max(0.0, cue(tl, "quote") - 350), gain=0.18, params={"dur": 0.45, "f0": 180, "f1": 900}),
        SoundCue("impact", cue(tl, "quote") - 20, gain=0.44, params={"dur": 0.6}),
        SoundCue("chime", cue(tl, "line") + 80, gain=0.32, params={"freq": 880.0, "dur": 1.4}),
        SoundCue("sparkle", cue(tl, "fine"), gain=0.24, params={"dur": 0.9, "seed": 15}),
    ]
    hold = 1600
    sound(s, tl, cues, "f11_verdict", 98.0, hold, pad_gain=0.115)
    s.transition("fade", duration_ms=450, advance_after=hold)
    s.notes("Verdict: no overall winner. F-22: best pure high-end air superiority (production ended; upgrades sustain "
            "the fleet). F-35: best as the networked, multirole, allied fleet backbone. Typhoon: best as a fast, "
            "agile air-defence / QRA fighter with an evolving AESA/EW/weapons spiral. Doctrine decides which "
            "trade-off matters.")


# ===========================================================================
# SLIDE 12 — OUTRO
# ===========================================================================
def slide_outro(deck: Deck) -> None:
    s = deck.add_slide()
    add_bg(s, "bg_outro")
    s.ellipse(5.55, 0.85, 2.25, 2.25, fill=None, line=CY, line_width=1.0, line_alpha=0.18, name="orbit1")
    s.ellipse(5.15, 1.25, 3.05, 3.05, fill=None, line=RO, line_width=0.9, line_alpha=0.15, name="orbit2")
    kicker(s, "THREE FIGHTERS  ·  THREE PHILOSOPHIES", AM, y=0.70, x=0.85, w=11.6, name="kicker")
    # center aligned kicker text (overwrite alignment via text shape)
    s.text("THREE FIGHTERS.", 0.85, 1.28, 11.65, 1.05, size=68, bold=True, font=TH.font_display,
           color=TEXT, align="center", name="out1")
    s.text("ONE SKY.", 0.85, 2.26, 11.65, 0.98, size=60, bold=True, font=TH.font_display, color=CY,
           align="center", name="out2")
    s.text("Different bets. Same mission. The doctrine decides.", 0.85, 3.36, 11.65, 0.42, size=18, color=MUTED,
           align="center", name="outsub")
    # real photo trio at the close
    for i, (asset, x, w) in enumerate((("outro_f22", 3.90, 1.70), ("outro_f35", 5.83, 1.70), ("outro_tpy", 7.76, 1.70))):
        add_photo(s, asset, x, 4.00, w, f"outjet{i+1}")
    s.line(3.30, 6.12, 10.03, 6.12, color=TEXT, width=0.8, alpha=0.22, name="outrule")
    s.text("Built with KinetiDeck  ·  native OOXML animation  +  generated motion  +  synced sound",
           0.85, 6.30, 11.65, 0.28, size=11, font=TH.font_mono, color=MUTED, align="center", char_spacing=1.2, name="outcredit")
    s.text("Public-data editorial visualisation — not an official assessment. Photography: Wikimedia Commons (credits on next slide).",
           0.85, 6.60, 11.65, 0.26, size=10, font=TH.font_mono, color=MUTED, align="center", char_spacing=0.6, name="outfine")

    tl = s.animate(auto=True)
    tl.click("orbit1", "zoom", duration=750, ease="out", label="orbits")
    tl.with_prev("orbit2", "zoom", duration=750, delay=120, ease="out")
    tl.with_prev("kicker", "fade", duration=500, delay=160)
    tl.after_prev("out1", "wipe", direction="up", duration=700, ease="out", label="out1")
    tl.with_prev("out2", "wipe", direction="up", duration=700, delay=110, ease="out", label="out2")
    tl.after_prev("outsub", "fade", duration=520, ease="out", label="sub")
    tl.after_prev(["outjet1", "outjet2", "outjet3"], "fly", direction="bottom", duration=820, ease="out",
                  stagger=150, label="jets")
    tl.with_prev(["outjet1", "outjet2", "outjet3"], "path", dy=-0.012, duration=820, ease="inout")
    tl.after_prev("outrule", "wipe", direction="right", duration=620, ease="out", label="rule")
    tl.with_prev("outcredit", "fade", duration=420, delay=100)
    tl.with_prev("outfine", "fade", duration=420, delay=180)

    cues = [
        SoundCue("riser", 0, gain=0.18, params={"dur": 1.1, "f0": 140, "f1": 800}),
        SoundCue("chime", cue(tl, "out1") + 40, gain=0.42, params={"freq": 523.25, "dur": 1.8}),
        SoundCue("chime", cue(tl, "out2") + 60, gain=0.32, params={"freq": 783.99, "dur": 1.8}),
        SoundCue("whoosh", cue(tl, "jets") - 80, gain=0.34, params={"dur": 0.7, "f0": 180, "f1": 1700}),
        SoundCue("sparkle", cue(tl, "jets") + 420, gain=0.32, params={"dur": 1.2, "seed": 21}),
        SoundCue("chime", cue(tl, "rule"), gain=0.3, params={"freq": 1046.5, "dur": 1.4}),
        SoundCue("sparkle", cue(tl, "rule") + 200, gain=0.22, params={"dur": 1.0, "seed": 22}),
    ]
    hold = 2200
    sound(s, tl, cues, "f12_outro", 65.41, hold, pad_gain=0.125, pad_chord=(1.0, 1.5, 2.0, 3.0))
    s.transition("fade", duration_ms=500, advance_after=hold)
    s.notes("Closing card. Built with KinetiDeck: all animation is native editable PowerPoint timing XML; radar "
            "scope and silhouettes are generated artwork; soundtrack is synthesized with NumPy and mixed at "
            "timeline-derived cue offsets. Public-data editorial visualisation; not an official assessment.\n\n"
            + photo_credit_notes())


# ===========================================================================
# SLIDE 13 — SOURCES & IMAGE CREDITS
# ===========================================================================
def slide_credits(deck: Deck) -> None:
    s = deck.add_slide()
    add_bg(s, "bg_compare")
    kicker(s, "APPENDIX  /  SOURCES & IMAGE CREDITS", CY, name="kicker")
    s.text("Sources & credits", 0.82, 0.84, 9.0, 0.8, size=38, bold=True, font=TH.font_display, color=TEXT, name="heading")
    s.text("Photography from Wikimedia Commons — cropped, colour-graded and framed for this deck. Full page links and licence URLs are in the speaker notes.",
           0.85, 1.66, 11.6, 0.4, size=13.5, color=MUTED, name="sub")

    # data panel
    s.rect(0.85, 2.18, 4.12, 4.36, fill=SURF, line=CY, line_alpha=0.38, radius=0.22, name="datapanel",
           gradient=[(0.0, "#0D1E33"), (1.0, "#091423")], shadow={"blur": 18, "dist": 8, "dir": 90, "alpha": 0.35})
    s.rect(1.10, 2.42, 0.46, 0.06, fill=CY, radius=0.03, name="dbar", glow={"radius": 6, "color": CY, "alpha": 0.5})
    s.text("DATA & ANALYSIS", 1.10, 2.56, 3.5, 0.26, size=10.5, bold=True, font=TH.font_mono, color=CY, char_spacing=1.8, name="dtitle")
    data_lines = [
        "Public specifications & program descriptions: U.S. Air Force fact sheets (F-22A, F-35A); Lockheed Martin F-35 Program status & Fast Facts; Eurofighter / NETMA, BAE Systems and RAF public materials; Wikipedia aircraft articles (accessed 2026).",
        "Performance, weight, thrust, speed and supercruise figures are approximate public estimates and vary with configuration, loadout and test conditions. Delivery totals are indicative.",
        "The emphasis dots on slide 8 are an editorial reading of each design's stated priorities — not a numerical score or an official assessment.",
        "No endorsement by any manufacturer, air arm or photographer is implied. Visualisations are original artwork and AI-generated editorial design.",
    ]
    yy = 2.94
    for i, para in enumerate(data_lines):
        h = 0.95 if i == 0 else 0.72 if i == 1 else 0.78
        s.text(para, 1.10, yy, 3.62, h, size=9.6, color=MUTED, line_spacing=1.14, name=f"dtext{i+1}")
        yy += h + 0.06

    groups = [
        ("F-22 RAPTOR", CY, ["f22_10", "f22_17", "f22_1", "f22_5", "f22_7"], 5.20),
        ("F-35 LIGHTNING II", AM, ["f35_19", "f35_12", "f35_7", "f35_4", "f35_0", "f35_6"], 7.73),
        ("EUROFIGHTER TYPHOON", RO, ["tpy_1", "tpy_14", "tpy_0", "tpy_11", "tpy_13", "tpy_19"], 10.26),
    ]
    for gi, (gname, col, keys, x) in enumerate(groups):
        s.rect(x, 2.18, 2.34, 4.36, fill=SURF, line=col, line_alpha=0.36, radius=0.2, name=f"cpanel{gi+1}",
               gradient=[(0.0, mix(SURF, col, 0.06)), (1.0, "#081321")])
        s.text(gname, x + 0.16, 2.40, 2.05, 0.22, size=9.4, bold=True, font=TH.font_mono, color=col, char_spacing=1.0, name=f"cname{gi+1}")
        s.text("PHOTO CREDITS  ·  WIKIMEDIA COMMONS", x + 0.16, 2.62, 2.05, 0.2, size=7.0, font=TH.font_mono, color=MUTED, char_spacing=0.6, name=f"csub{gi+1}")
        ey = 2.86
        for ki, key in enumerate(keys):
            c = PHOTO_CREDITS[key]
            s.text(f"{c['title']}\n{c['author']}  ·  {c['license']}", x + 0.16, ey, 2.04, 0.55,
                   size=7.4, color=TEXT if ki == 0 else MUTED, line_spacing=1.08, name=f"cred{gi+1}_{ki+1}")
            ey += 0.59
    s.text("Licences: CC BY 2.0 — creativecommons.org/licenses/by/2.0  ·  CC BY 4.0 — creativecommons.org/licenses/by/4.0  ·  Public-domain works: U.S. government / DoD.",
           0.86, 6.68, 11.8, 0.24, size=8.0, font=TH.font_mono, color=MUTED, name="licnote")
    footer(s, "APPENDIX  ·  CREDITS & SOURCES  ·  FIGURES ARE APPROXIMATE PUBLIC ESTIMATES", "13", CY)

    tl = s.animate(auto=True)
    tl.click("kicker", "fade", duration=260, label="kicker")
    tl.with_prev("heading", "wipe", direction="up", duration=520, ease="out", label="heading")
    tl.with_prev("sub", "fade", duration=380, delay=100)
    tl.after_prev("datapanel", "fly", direction="left", duration=500, ease="out", label="data")
    tl.with_prev("dbar", "wipe", direction="right", duration=260, delay=120)
    tl.with_prev("dtitle", "fade", duration=260, delay=140)
    for i in range(1, 5):
        tl.with_prev(f"dtext{i}", "fade", duration=280, delay=200 + i * 60)
    for gi, (gname, col, keys, x) in enumerate(groups, start=1):
        tl.after_prev([f"cpanel{gi}", f"cname{gi}", f"csub{gi}"], "fade", duration=380, delay=40)
        for ki in range(1, len(keys) + 1):
            tl.with_prev(f"cred{gi}_{ki}", "fade", duration=260, delay=120 + ki * 40)
    tl.after_prev("licnote", "fade", duration=320, label="lic")
    tl.after_prev("foot_rule", "wipe", direction="right", duration=380, ease="out")
    tl.with_prev("foot_left", "fade", duration=240, delay=60)
    tl.with_prev("foot_page", "fade", duration=240, delay=90)

    cues = [
        SoundCue("whoosh", max(0.0, cue(tl, "heading") - 40), gain=0.22, params={"dur": 0.4}),
        SoundCue("ping", cue(tl, "data") + 60, gain=0.22, params={"freq": 880}),
        SoundCue("chime", cue(tl, "lic"), gain=0.26, params={"freq": 659.25, "dur": 1.2}),
    ]
    hold = 1100
    sound(s, tl, cues, "f13_credits", 73.42, hold, pad_gain=0.1)
    s.transition("fade", duration_ms=450, advance_after=hold)
    s.notes("Sources & full image credits (Wikimedia Commons pages, authors, licences):\n\n" + photo_credit_notes() +
            "\n\nData sources: USAF F-22A and F-35A fact sheets; Lockheed Martin F-35 Fast Facts; Eurofighter/NETMA, "
            "BAE Systems and RAF public descriptions; Wikipedia aircraft articles (accessed 2026). All figures are "
            "approximate public estimates. Editorial emphasis ratings are the author's interpretation.")


# ===========================================================================
# BUILD
# ===========================================================================
def build(force_assets: bool = False) -> Deck:
    ensure_assets(force=force_assets)
    deck = Deck("Three Fighters. Three Philosophies.", subtitle="F-22 Raptor · F-35 Lightning II · Eurofighter Typhoon — an editorial animation study", theme=TH)
    slide_hero(deck)
    slide_bets(deck)
    slide_lineup(deck)
    slide_spotlight(deck, SPOTLIGHTS[0], transition="fade")
    slide_spotlight(deck, SPOTLIGHTS[1], transition="morph")
    slide_spotlight(deck, SPOTLIGHTS[2], transition="morph")
    slide_numbers(deck)
    slide_matrix(deck)
    slide_modes(deck)
    slide_timeline(deck)
    slide_verdict(deck)
    slide_outro(deck)
    slide_credits(deck)
    return deck


if __name__ == "__main__":
    import sys
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "out" / "fighters.pptx"
    if "--assets" in sys.argv:
        ensure_assets(force=True)
        print("Assets rebuilt in", ASSETS)
    else:
        build().save(out)
        print(f"Saved {out}")
