"""Shared constants, OOXML presets, and colour helpers for KinetiDeck.

Everything in this module is pure data / tiny pure functions.  The timing
compiler in :mod:`kinetideck.timing` consumes these tables.
"""
from __future__ import annotations

from typing import Iterable

# ---------------------------------------------------------------------------
# Units / layout
# ---------------------------------------------------------------------------
EMU_PER_INCH = 914400
EMU_PER_POINT = 12700
SLIDE_W_IN = 13.3333333333
SLIDE_H_IN = 7.5
SLIDE_W_EMU = int(round(SLIDE_W_IN * EMU_PER_INCH))
SLIDE_H_EMU = int(round(SLIDE_H_IN * EMU_PER_INCH))

NS = {
    "p": "http://schemas.openxmlformats.org/presentationml/2006/main",
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
    "mc": "http://schemas.openxmlformats.org/markup-compatibility/2006",
    "p14": "http://schemas.microsoft.com/office/powerpoint/2010/main",
    "p159": "http://schemas.microsoft.com/office/powerpoint/2015/09/main",
    "a16": "http://schemas.microsoft.com/office/drawing/2014/main",
}

P_NS = NS["p"]
A_NS = NS["a"]
R_NS = NS["r"]

# ---------------------------------------------------------------------------
# Verified entrance / exit filter vocabulary
# ---------------------------------------------------------------------------
# name -> (presetID, presetSubtype).  Filter string equals the key.
# Derived from PowerPoint-authored reference decks (see docs/ANIMATION_MECHANICS.md).
FILTER_PRESETS: dict[str, tuple[int, int]] = {
    "fade": (10, 0),
    "dissolve": (9, 0),
    "wipe(up)": (22, 1),
    "wipe(right)": (22, 2),
    "wipe(down)": (22, 4),
    "wipe(left)": (22, 8),
    "wheel(1)": (21, 1),
    "wheel(2)": (21, 2),
    "wheel(3)": (21, 3),
    "wheel(4)": (21, 4),
    "wheel(8)": (21, 8),
    "wedge": (37, 0),
    "circle(in)": (18, 12),
    "circle(out)": (19, 12),
    "strips(downLeft)": (25, 0),
    "strips(downRight)": (25, 1),
    "strips(upLeft)": (25, 2),
    "strips(upRight)": (25, 3),
    "blinds(horizontal)": (42, 10),
    "blinds(vertical)": (42, 5),
    "checkerboard(across)": (43, 0),
    "checkerboard(down)": (43, 1),
    "barn(inVertical)": (45, 0),
    "barn(inHorizontal)": (45, 1),
    "barn(outVertical)": (45, 2),
    "barn(outHorizontal)": (45, 3),
    "randombar(horizontal)": (52, 0),
    "randombar(vertical)": (52, 1),
}

# Friendly aliases accepted by make_effect()
FILTER_ALIASES = {
    "wipe_up": "wipe(up)",
    "wipe_down": "wipe(down)",
    "wipe_left": "wipe(left)",
    "wipe_right": "wipe(right)",
    "circle": "circle(in)",
    "circle_in": "circle(in)",
    "circle_out": "circle(out)",
    "wheel": "wheel(1)",
    "wedge": "wedge",
    "strips": "strips(downLeft)",
    "blinds": "blinds(horizontal)",
    "checkerboard": "checkerboard(across)",
    "barn_in_vertical": "barn(inVertical)",
    "barn_out_vertical": "barn(outVertical)",
    "randombar": "randombar(horizontal)",
    "dissolve": "dissolve",
    "fade": "fade",
}

# ---- Fly In (verified via PowerPoint COM ground truth) --------------------
# direction -> (presetSubtype, attr, start formula)
FLY_ENTRANCE = {
    "top": (1, "ppt_y", "0-#ppt_h/2"),
    "right": (2, "ppt_x", "1+#ppt_w/2"),
    "bottom": (4, "ppt_y", "1+#ppt_h/2"),
    "left": (8, "ppt_x", "0-#ppt_w/2"),
}
FLY_EXIT = {
    "bottom": (4, "ppt_y", "1+#ppt_h/2"),
    "left": (8, "ppt_x", "0-#ppt_w/2"),
    "top": (1, "ppt_y", "0-#ppt_h/2"),
    "right": (2, "ppt_x", "1+#ppt_w/2"),
}

# ---- Directions accepted by wipe/wheel convenience parameters --------------
WIPE_DIRS = {"up": "wipe(up)", "right": "wipe(right)", "down": "wipe(down)", "left": "wipe(left)"}

# Slot names in the XML confirm the filter vocabulary is closed.
VALID_ATTR_NAMES = {
    "ppt_x", "ppt_y", "ppt_w", "ppt_h", "r", "style.rotation",
    "style.visibility", "fillcolor", "stroke.color", "style.color",
    "fill.type", "fill.on", "stroke.on", "style.fontWeight",
    "style.textDecorationUnderline", "style.fontSize", "style.opacity",
}

# ---------------------------------------------------------------------------
# Colour helpers
# ---------------------------------------------------------------------------

def norm_hex(color: str) -> str:
    """Normalise ``#rrggbb`` / ``rrggbb`` / ``#rgb`` to upper-case ``RRGGBB``."""
    c = str(color).strip().lstrip("#")
    if len(c) == 3:
        c = "".join(ch * 2 for ch in c)
    if len(c) != 6 or any(ch not in "0123456789abcdefABCDEF" for ch in c):
        raise ValueError(f"Invalid hex colour: {color!r}")
    return c.upper()


def hex_to_rgb(color: str) -> tuple[int, int, int]:
    c = norm_hex(color)
    return int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16)


def rgb_to_hex(rgb: Iterable[float]) -> str:
    r, g, b = (max(0, min(255, int(round(v)))) for v in rgb)
    return f"{r:02X}{g:02X}{b:02X}"


def mix(c1: str, c2: str, t: float) -> str:
    """Blend two hex colours (t=0 -> c1, t=1 -> c2)."""
    a, b = hex_to_rgb(c1), hex_to_rgb(c2)
    return rgb_to_hex(a[i] + (b[i] - a[i]) * t for i in range(3))


def lighten(color: str, t: float) -> str:
    return mix(color, "#FFFFFF", t)


def darken(color: str, t: float) -> str:
    return mix(color, "#000000", t)


def rgba(color: str, alpha: float) -> tuple[int, int, int, int]:
    """Return an RGBA tuple for Pillow (alpha 0..1)."""
    r, g, b = hex_to_rgb(color)
    return r, g, b, int(round(max(0.0, min(1.0, alpha)) * 255))
