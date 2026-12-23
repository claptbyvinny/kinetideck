"""Compile a :class:`kinetideck.anim.Timeline` into PowerPoint timing XML.

The structures emitted here mirror PowerPoint 16's own output (captured via
COM automation, see ``reference/powerpoint_ground_truth/``) and the verified
fragment oracle described in ``docs/ANIMATION_MECHANICS.md``.

Public entry point: :func:`compile_timing`.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable
from xml.sax.saxutils import escape

from .anim import Block, EffectInstance, EffectSpec, MainGroup, Timeline, TriggerGroup, make_effect, _fmt_num
from .constants import norm_hex


# ---------------------------------------------------------------------------
# Small XML helpers
# ---------------------------------------------------------------------------
def _q(value: Any) -> str:
    """Escape an XML attribute value (including quotes)."""
    return escape(str(value), {'"': "&quot;", "'": "&apos;"})


class _Ids:
    def __init__(self) -> None:
        self._n = 0

    def next(self) -> int:
        self._n += 1
        return self._n


def _opacity_str(v: float) -> str:
    """Format opacity like PowerPoint: 0.5, 0.25, 1, 0."""
    s = f"{v:.4f}".rstrip("0").rstrip(".")
    return s if s else "0"


@dataclass
class MediaNode:
    """Timing description for an embedded audio/video shape.

    autoplay=True   -> media call block at ``start_ms`` on the slide's auto clock
    autoplay=False, link=None -> click-to-play interactive sequence on the shape
    autoplay=False, link="label" -> per-click sound effect linked to that
        animation label (played ``link_delay_ms`` after the effect starts)
    """

    kind: str                 # "audio" | "video"
    shape_id: int
    start_ms: int = 0
    duration_ms: int = 1000
    volume: float = 0.8       # 0..1
    autoplay: bool = True
    loop: bool = False
    link: str | None = None
    link_delay_ms: int = 0


@dataclass
class _MediaCall:
    shape_id: int
    duration_ms: int
    label: str | None = None
    trigger: str = "click"
    delay: int = 0


# ---------------------------------------------------------------------------
# Behaviour fragments (each verified against the oracle / COM ground truth)
# ---------------------------------------------------------------------------
def _set_visibility(ids: _Ids, spid: int, value: str, dur: int = 1, delay: int = 0) -> str:
    b = ids.next()
    cond = f'<p:stCondLst><p:cond delay="{delay}"/></p:stCondLst>' if delay else ""
    return (
        f'<p:set><p:cBhvr><p:cTn id="{b}" dur="{dur}" fill="hold">{cond}</p:cTn>'
        f'<p:tgtEl><p:spTgt spid="{spid}"/></p:tgtEl>'
        f'<p:attrNameLst><p:attrName>style.visibility</p:attrName></p:attrNameLst>'
        f'</p:cBhvr><p:to><p:strVal val="{value}"/></p:to></p:set>'
    )


def _anim_effect(ids: _Ids, spid: int, dur: int, transition: str, filt: str) -> str:
    b = ids.next()
    tr = f' transition="{transition}"' if transition else ""
    return (
        f'<p:animEffect{tr} filter="{_q(filt)}"><p:cBhvr><p:cTn id="{b}" dur="{dur}"/>'
        f'<p:tgtEl><p:spTgt spid="{spid}"/></p:tgtEl></p:cBhvr></p:animEffect>'
    )


def _anim_str(ids: _Ids, spid: int, dur: int, attr: str, v0: str, v1: str,
              additive: bool = True, start_cond: bool = False, fill_hold: bool = True,
              ease_attr: str = "") -> str:
    b = ids.next()
    add = ' additive="base"' if additive else ""
    fill = ' fill="hold"' if fill_hold else ""
    cond = '<p:stCondLst><p:cond delay="0"/></p:stCondLst>' if start_cond else ""
    return (
        f'<p:anim calcmode="lin" valueType="num"><p:cBhvr{add}>'
        f'<p:cTn id="{b}" dur="{dur}"{fill}{ease_attr}>{cond}</p:cTn>'
        f'<p:tgtEl><p:spTgt spid="{spid}"/></p:tgtEl>'
        f'<p:attrNameLst><p:attrName>{attr}</p:attrName></p:attrNameLst></p:cBhvr>'
        f'<p:tavLst><p:tav tm="0"><p:val><p:strVal val="{_q(v0)}"/></p:val></p:tav>'
        f'<p:tav tm="100000"><p:val><p:strVal val="{_q(v1)}"/></p:val></p:tav></p:tavLst></p:anim>'
    )


def _anim_num(ids: _Ids, spid: int, dur: int, attr: str, v0: str, v1: str,
              additive: bool = False) -> str:
    """Numeric p:anim with fltVal/strVal keyframes (Zoom, Grow & Turn style)."""
    b = ids.next()
    add = ' additive="base"' if additive else ""
    return (
        f'<p:anim calcmode="lin" valueType="num"><p:cBhvr{add}>'
        f'<p:cTn id="{b}" dur="{dur}" fill="hold"/>'
        f'<p:tgtEl><p:spTgt spid="{spid}"/></p:tgtEl>'
        f'<p:attrNameLst><p:attrName>{attr}</p:attrName></p:attrNameLst></p:cBhvr>'
        f'<p:tavLst><p:tav tm="0"><p:val><p:fltVal val="{v0}"/></p:val></p:tav>'
        f'<p:tav tm="100000"><p:val>{v1}</p:val></p:tav></p:tavLst></p:anim>'
    )


def _anim_rot(ids: _Ids, spid: int, dur: int, by: int, fill: str = "hold") -> str:
    b = ids.next()
    return (
        f'<p:animRot by="{by}"><p:cBhvr><p:cTn id="{b}" dur="{dur}" fill="{fill}"/>'
        f'<p:tgtEl><p:spTgt spid="{spid}"/></p:tgtEl>'
        f'<p:attrNameLst><p:attrName>r</p:attrName></p:attrNameLst></p:cBhvr></p:animRot>'
    )


def _anim_scale(ids: _Ids, spid: int, dur: int, by_x: int, by_y: int, fill: str = "hold") -> str:
    b = ids.next()
    return (
        f'<p:animScale><p:cBhvr><p:cTn id="{b}" dur="{dur}" fill="{fill}"/>'
        f'<p:tgtEl><p:spTgt spid="{spid}"/></p:tgtEl></p:cBhvr>'
        f'<p:by x="{by_x}" y="{by_y}"/></p:animScale>'
    )


def _transparency_children(ids: _Ids, spid: int, dur: int, opacity: float, fill: str = "hold") -> str:
    op = _opacity_str(opacity)
    s_id, e_id = ids.next(), ids.next()
    return (
        f'<p:set><p:cBhvr><p:cTn id="{s_id}" dur="{dur}" fill="{fill}"/>'
        f'<p:tgtEl><p:spTgt spid="{spid}"/></p:tgtEl>'
        f'<p:attrNameLst><p:attrName>style.opacity</p:attrName></p:attrNameLst></p:cBhvr>'
        f'<p:to><p:strVal val="{op}"/></p:to></p:set>'
        f'<p:animEffect filter="image" prLst="opacity: {op}"><p:cBhvr rctx="IE">'
        f'<p:cTn id="{e_id}" dur="{dur}" fill="{fill}"/>'
        f'<p:tgtEl><p:spTgt spid="{spid}"/></p:tgtEl></p:cBhvr></p:animEffect>'
    )


def _fill_color_children(ids: _Ids, spid: int, dur: int, color_hex: str, fill: str = "hold") -> str:
    c = norm_hex(color_hex)
    i1, i2, i3, i4 = ids.next(), ids.next(), ids.next(), ids.next()
    return (
        f'<p:animClr clrSpc="rgb" dir="cw"><p:cBhvr override="childStyle">'
        f'<p:cTn id="{i1}" dur="{dur}" fill="{fill}"/>'
        f'<p:tgtEl><p:spTgt spid="{spid}"><p:bg/></p:spTgt></p:tgtEl>'
        f'<p:attrNameLst><p:attrName>style.color</p:attrName></p:attrNameLst></p:cBhvr>'
        f'<p:to><a:srgbClr val="{c}"/></p:to></p:animClr>'
        f'<p:animClr clrSpc="rgb" dir="cw"><p:cBhvr>'
        f'<p:cTn id="{i2}" dur="{dur}" fill="{fill}"/>'
        f'<p:tgtEl><p:spTgt spid="{spid}"><p:bg/></p:spTgt></p:tgtEl>'
        f'<p:attrNameLst><p:attrName>fillcolor</p:attrName></p:attrNameLst></p:cBhvr>'
        f'<p:to><a:srgbClr val="{c}"/></p:to></p:animClr>'
        f'<p:set><p:cBhvr><p:cTn id="{i3}" dur="{dur}" fill="{fill}"/>'
        f'<p:tgtEl><p:spTgt spid="{spid}"><p:bg/></p:spTgt></p:tgtEl>'
        f'<p:attrNameLst><p:attrName>fill.type</p:attrName></p:attrNameLst></p:cBhvr>'
        f'<p:to><p:strVal val="solid"/></p:to></p:set>'
        f'<p:set><p:cBhvr><p:cTn id="{i4}" dur="{dur}" fill="{fill}"/>'
        f'<p:tgtEl><p:spTgt spid="{spid}"><p:bg/></p:spTgt></p:tgtEl>'
        f'<p:attrNameLst><p:attrName>fill.on</p:attrName></p:attrNameLst></p:cBhvr>'
        f'<p:to><p:strVal val="true"/></p:to></p:set>'
    )


def _text_color_children(ids: _Ids, spid: int, dur: int, color_hex: str, fill: str = "hold",
                         para_start: int = 0, para_end: int = 0) -> str:
    c = norm_hex(color_hex)
    i = ids.next()
    return (
        f'<p:animClr clrSpc="rgb" dir="cw"><p:cBhvr override="childStyle">'
        f'<p:cTn id="{i}" dur="{dur}" fill="{fill}"/>'
        f'<p:tgtEl><p:spTgt spid="{spid}"><p:txEl><p:pRg st="{para_start}" end="{para_end}"/></p:txEl></p:spTgt></p:tgtEl>'
        f'<p:attrNameLst><p:attrName>style.color</p:attrName></p:attrNameLst></p:cBhvr>'
        f'<p:to><a:srgbClr val="{c}"/></p:to></p:animClr>'
    )


def _stroke_color_children(ids: _Ids, spid: int, dur: int, color_hex: str, fill: str = "hold") -> str:
    c = norm_hex(color_hex)
    i1, i2 = ids.next(), ids.next()
    return (
        f'<p:animClr clrSpc="rgb" dir="cw"><p:cBhvr>'
        f'<p:cTn id="{i1}" dur="{dur}" fill="{fill}"/>'
        f'<p:tgtEl><p:spTgt spid="{spid}"/></p:tgtEl>'
        f'<p:attrNameLst><p:attrName>stroke.color</p:attrName></p:attrNameLst></p:cBhvr>'
        f'<p:to><a:srgbClr val="{c}"/></p:to></p:animClr>'
        f'<p:set><p:cBhvr><p:cTn id="{i2}" dur="{dur}" fill="{fill}"/>'
        f'<p:tgtEl><p:spTgt spid="{spid}"/></p:tgtEl>'
        f'<p:attrNameLst><p:attrName>stroke.on</p:attrName></p:attrNameLst></p:cBhvr>'
        f'<p:to><p:strVal val="true"/></p:to></p:set>'
    )


def _anim_motion(ids: _Ids, spid: int, dur: int, path: str, fill: str = "hold") -> str:
    b = ids.next()
    return (
        f'<p:animMotion origin="layout" path="{_q(path)}" pathEditMode="relative">'
        f'<p:cBhvr additive="base"><p:cTn id="{b}" dur="{dur}" fill="{fill}">'
        f'<p:stCondLst><p:cond delay="0"/></p:stCondLst></p:cTn>'
        f'<p:tgtEl><p:spTgt spid="{spid}"/></p:tgtEl>'
        f'<p:attrNameLst><p:attrName>ppt_x</p:attrName><p:attrName>ppt_y</p:attrName></p:attrNameLst>'
        f'</p:cBhvr></p:animMotion>'
    )


# ---------------------------------------------------------------------------
# Effect body builders
# ---------------------------------------------------------------------------
def _body_for(inst: EffectInstance, ids: _Ids) -> tuple[str, str]:
    """Return ``(pre_iterate_xml, children_xml)`` for an effect instance."""
    spec = inst.spec
    spid = inst.target_id
    dur = inst.duration
    opts = spec.opts
    pre = ""
    e = spec.effect

    if e == "appear":
        if spec.mode == "exit":
            return "", _set_visibility(ids, spid, "hidden", 1, 0)
        return "", _set_visibility(ids, spid, "visible", 1, 0)

    if e == "filter":
        filt = opts["filter"]
        if spec.mode == "exit":
            return "", _anim_effect(ids, spid, dur, "out", filt) + _set_visibility(ids, spid, "hidden", 1, max(dur - 1, 0))
        return "", _set_visibility(ids, spid, "visible", 1, 0) + _anim_effect(ids, spid, dur, "in", filt)

    if e == "fly":
        attr, formula = opts["attr"], opts["formula"]
        other = "ppt_y" if attr == "ppt_x" else "ppt_x"
        if spec.mode == "exit":
            mov = _anim_str(ids, spid, dur, attr, f"#{attr}", formula)
            const = _anim_str(ids, spid, dur, other, f"#{other}", f"#{other}")
            return "", mov + const + _set_visibility(ids, spid, "hidden", 1, max(dur - 1, 0))
        mov = _anim_str(ids, spid, dur, attr, formula, f"#{attr}")
        const = _anim_str(ids, spid, dur, other, f"#{other}", f"#{other}")
        return "", _set_visibility(ids, spid, "visible", 1, 0) + mov + const

    if e == "zoom":
        w_anim = _anim_num(ids, spid, dur, "ppt_w", "0", '<p:strVal val="#ppt_w"/>')
        h_anim = _anim_num(ids, spid, dur, "ppt_h", "0", '<p:strVal val="#ppt_h"/>')
        return "", _set_visibility(ids, spid, "visible", 1, 0) + w_anim + h_anim

    if e == "spin":
        deg = float(opts.get("by", opts.get("degrees", 360)))
        if deg == 0:
            raise ValueError("spin needs a non-zero 'by' angle")
        return "", _anim_rot(ids, spid, dur, int(round(deg * 60000)))

    if e == "scale":
        scale = float(opts.get("scale", opts.get("to", 150)))
        sx = float(opts.get("scale_x", scale))
        sy = float(opts.get("scale_y", scale))
        return "", _anim_scale(ids, spid, dur, int(round(sx * 1000)), int(round(sy * 1000)))

    if e == "transparency":
        val = opts.get("to", opts.get("opacity", opts.get("target", 0.5)))
        val = float(val)
        if not (0.0 <= val <= 1.0):
            raise ValueError("transparency 'to' is a target opacity between 0 and 1 (e.g. 0.4)")
        pre = '<p:iterate type="lt"><p:tmAbs val="0"/></p:iterate>'
        return pre, _transparency_children(ids, spid, dur, val)

    if e == "fill_color":
        color = opts.get("to", opts.get("color"))
        if color is None:
            raise ValueError("fill_color needs to='#RRGGBB'")
        return "", _fill_color_children(ids, spid, dur, color)

    if e == "text_color":
        color = opts.get("to", opts.get("color"))
        if color is None:
            raise ValueError("text_color needs to='#RRGGBB'")
        pre = '<p:iterate type="lt"><p:tmPct val="0"/></p:iterate>'
        return pre, _text_color_children(ids, spid, dur, color, para_start=inst.para_start, para_end=inst.para_end)

    if e == "stroke_color":
        color = opts.get("to", opts.get("color"))
        if color is None:
            raise ValueError("stroke_color needs to='#RRGGBB'")
        return "", _stroke_color_children(ids, spid, dur, color)

    if e == "bold":
        b = ids.next()
        pre = '<p:iterate type="lt"><p:tmAbs val="25"/></p:iterate>'
        x = (
            f'<p:set><p:cBhvr override="childStyle"><p:cTn id="{b}" dur="indefinite"/>'
            f'<p:tgtEl><p:spTgt spid="{spid}"><p:txEl><p:pRg st="{inst.para_start}" end="{inst.para_end}"/></p:txEl></p:spTgt></p:tgtEl>'
            f'<p:attrNameLst><p:attrName>style.fontWeight</p:attrName></p:attrNameLst></p:cBhvr>'
            f'<p:to><p:strVal val="bold"/></p:to></p:set>'
        )
        return pre, x

    if e == "underline":
        b = ids.next()
        pre = '<p:iterate type="lt"><p:tmPct val="4000"/></p:iterate>'
        d = opts.get("underline_dur", 500)
        x = (
            f'<p:set><p:cBhvr override="childStyle"><p:cTn id="{b}" dur="{d}" fill="hold"/>'
            f'<p:tgtEl><p:spTgt spid="{spid}"><p:txEl><p:pRg st="{inst.para_start}" end="{inst.para_end}"/></p:txEl></p:spTgt></p:tgtEl>'
            f'<p:attrNameLst><p:attrName>style.textDecorationUnderline</p:attrName></p:attrNameLst></p:cBhvr>'
            f'<p:to><p:strVal val="true"/></p:to></p:set>'
        )
        return pre, x

    if e == "blink":
        b = ids.next()
        x = (
            f'<p:anim calcmode="discrete" valueType="str"><p:cBhvr><p:cTn id="{b}" dur="{dur}" fill="hold"/>'
            f'<p:tgtEl><p:spTgt spid="{spid}"/></p:tgtEl>'
            f'<p:attrNameLst><p:attrName>style.visibility</p:attrName></p:attrNameLst></p:cBhvr>'
            f'<p:tavLst><p:tav tm="0"><p:val><p:strVal val="hidden"/></p:val></p:tav>'
            f'<p:tav tm="50000"><p:val><p:strVal val="visible"/></p:val></p:tav></p:tavLst></p:anim>'
        )
        return "", x

    if e == "color_pulse":
        color = opts.get("to", opts.get("color"))
        if color is None:
            raise ValueError("color_pulse needs to='#RRGGBB'")
        c = norm_hex(color)
        i1, i2, i3, i4 = ids.next(), ids.next(), ids.next(), ids.next()
        pre = '<p:iterate type="lt"><p:tmPct val="0"/></p:iterate>'
        tgt_open = (f'<p:spTgt spid="{spid}"><p:txEl><p:pRg st="{inst.para_start}" '
                    f'end="{inst.para_end}"/></p:txEl>')
        x = (
            f'<p:animClr clrSpc="rgb" dir="cw"><p:cBhvr override="childStyle">'
            f'<p:cTn id="{i1}" dur="{dur}" autoRev="1" fill="remove"/>'
            f'<p:tgtEl>{tgt_open}</p:spTgt></p:tgtEl>'
            f'<p:attrNameLst><p:attrName>style.color</p:attrName></p:attrNameLst></p:cBhvr>'
            f'<p:to><a:srgbClr val="{c}"/></p:to></p:animClr>'
            f'<p:animClr clrSpc="rgb" dir="cw"><p:cBhvr>'
            f'<p:cTn id="{i2}" dur="{dur}" autoRev="1" fill="remove"/>'
            f'<p:tgtEl>{tgt_open}</p:spTgt></p:tgtEl>'
            f'<p:attrNameLst><p:attrName>fillcolor</p:attrName></p:attrNameLst></p:cBhvr>'
            f'<p:to><a:srgbClr val="{c}"/></p:to></p:animClr>'
            f'<p:set><p:cBhvr><p:cTn id="{i3}" dur="{dur}" autoRev="1" fill="remove"/>'
            f'<p:tgtEl>{tgt_open}</p:spTgt></p:tgtEl>'
            f'<p:attrNameLst><p:attrName>fill.type</p:attrName></p:attrNameLst></p:cBhvr>'
            f'<p:to><p:strVal val="solid"/></p:to></p:set>'
            f'<p:set><p:cBhvr><p:cTn id="{i4}" dur="{dur}" autoRev="1" fill="remove"/>'
            f'<p:tgtEl>{tgt_open}</p:spTgt></p:tgtEl>'
            f'<p:attrNameLst><p:attrName>fill.on</p:attrName></p:attrNameLst></p:cBhvr>'
            f'<p:to><p:strVal val="true"/></p:to></p:set>'
        )
        return pre, x

    if e == "path":
        return "", _anim_motion(ids, spid, dur, opts["path"])

    if e == "custom":
        return _custom_children(ids, spid, dur, opts, inst)

    raise AssertionError(f"unhandled effect {e}")


def _custom_children(ids: _Ids, spid: int, dur: int, opts: dict[str, Any],
                     inst: EffectInstance | None = None) -> tuple[str, str]:
    """Compound behaviour list -> children.  Runs everything in parallel."""
    behaviors = opts.get("behaviors")
    if not behaviors:
        raise ValueError("custom effect needs behaviors=[...]")
    parts: list[str] = []
    if opts.get("show", True):
        parts.append(_set_visibility(ids, spid, "visible", 1, 0))
    for beh in behaviors:
        typ = str(beh.get("type", beh.get("name", ""))).lower()
        if typ in ("motion", "move", "path"):
            path = beh.get("path")
            if path is None:
                dx = float(beh.get("dx", 0.0))
                dy = float(beh.get("dy", 0.0))
                if "dx_in" in beh or "dy_in" in beh:
                    dx = float(beh.get("dx_in", 0.0)) / 13.3333333333
                    dy = float(beh.get("dy_in", 0.0)) / 7.5
                path = f"M 0 0 L {_fmt_num(dx)} {_fmt_num(dy)} E"
            parts.append(_anim_motion(ids, spid, dur, path))
        elif typ in ("rotate", "rotation", "spin"):
            deg = float(beh.get("by", beh.get("degrees", 360)))
            parts.append(_anim_rot(ids, spid, dur, int(round(deg * 60000))))
        elif typ in ("scale", "grow"):
            pct = float(beh.get("scale", beh.get("by", 150)))
            sx = float(beh.get("x", pct))
            sy = float(beh.get("y", pct))
            parts.append(_anim_scale(ids, spid, dur, int(round(sx * 1000)), int(round(sy * 1000))))
        elif typ == "transparency":
            parts.append(_transparency_children(ids, spid, dur, float(beh.get("to", 0.5))))
        elif typ == "fill_color":
            parts.append(_fill_color_children(ids, spid, dur, beh["to"]))
        elif typ == "text_color":
            pst = inst.para_start if inst is not None else 0
            pen = inst.para_end if inst is not None else 0
            parts.append(_text_color_children(ids, spid, dur, beh["to"], para_start=pst, para_end=pen))
        elif typ == "stroke_color":
            parts.append(_stroke_color_children(ids, spid, dur, beh["to"]))
        elif typ == "fade_in":
            parts.append(_anim_effect(ids, spid, dur, "in", "fade"))
        elif typ == "fade_out":
            parts.append(_anim_effect(ids, spid, dur, "out", "fade"))
        elif typ == "hide":
            parts.append(_set_visibility(ids, spid, "hidden", 1, max(dur - 1, 0)))
        elif typ == "show":
            parts.append(_set_visibility(ids, spid, "visible", 1, 0))
        else:
            raise ValueError(f"Unknown custom behavior type {typ!r}")
    return "", "".join(parts)


# ---------------------------------------------------------------------------
# Effect wrapper / timing tree
# ---------------------------------------------------------------------------
_NODE_TYPE = {"click": "clickEffect", "with": "withEffect", "after": "afterEffect"}


def _effect_xml(obj: EffectInstance | _MediaCall, ids: _Ids, bld: list[str]) -> str:
    if isinstance(obj, _MediaCall):
        par_id = ids.next()
        nt = "clickEffect" if obj.trigger == "click" else ("afterEffect" if obj.trigger == "after" else "withEffect")
        b = ids.next()
        return (
            f'<p:par><p:cTn id="{par_id}" presetID="1" presetClass="mediacall" presetSubtype="0" '
            f'fill="hold" nodeType="{nt}"><p:stCondLst><p:cond delay="{obj.delay}"/></p:stCondLst><p:childTnLst>'
            f'<p:cmd type="call" cmd="playFrom(0.0)"><p:cBhvr><p:cTn id="{b}" dur="{obj.duration_ms}" fill="hold"/>'
            f'<p:tgtEl><p:spTgt spid="{obj.shape_id}"/></p:tgtEl></p:cBhvr></p:cmd>'
            f'</p:childTnLst></p:cTn></p:par>'
        )

    inst = obj
    spec = inst.spec
    par_id = ids.next()
    pre, children = _body_for(inst, ids)

    attrs = [f'id="{par_id}"']
    if spec.effect == "path":
        attrs.append('presetClass="path"')
    elif spec.effect == "custom":
        attrs.append('presetID="0" presetClass="entr" presetSubtype="0"')
    else:
        attrs.append(f'presetID="{spec.preset_id}" presetClass="{spec.preset_class}" presetSubtype="{spec.preset_subtype}"')
    if abs(inst.repeat - 1.0) > 1e-9:
        attrs.append(f'repeatCount="{int(round(inst.repeat * 1000))}"')
    if inst.auto_reverse:
        attrs.append('autoRev="1"')
    accel = int(round(max(0.0, min(1.0, inst.accel)) * 100000))
    decel = int(round(max(0.0, min(1.0, inst.decel)) * 100000))
    if accel:
        attrs.append(f'accel="{accel}"')
    if decel:
        attrs.append(f'decel="{decel}"')
    attrs.append('fill="hold"')
    attrs.append(f'grpId="{par_id}"')
    attrs.append(f'nodeType="{_NODE_TYPE[inst.trigger]}"')

    # build (text unit) iterate
    iter_xml = pre
    if inst.build in ("word", "letter") and not pre:
        typ = "wd" if inst.build == "word" else "lt"
        iter_xml = f'<p:iterate type="{typ}"><p:tmPct val="10000"/></p:iterate>'
    elif inst.build == "word" and "<p:iterate" not in pre:
        iter_xml = '<p:iterate type="wd"><p:tmPct val="10000"/></p:iterate>' + pre

    # bldP entry
    if spec.build_mode == "paragraph":
        bld.append(f'<p:bldP spid="{inst.target_id}" grpId="{par_id}" build="p" rev="1"/>')
    elif spec.build_mode == "allAtOnce":
        bld.append(f'<p:bldP spid="{inst.target_id}" grpId="{par_id}" build="allAtOnce" animBg="1"/>')
    else:
        bld.append(f'<p:bldP spid="{inst.target_id}" grpId="{par_id}" animBg="1"/>')

    return (
        f'<p:par><p:cTn {" ".join(attrs)}>{iter_xml}'
        f'<p:stCondLst><p:cond delay="{inst.delay}"/></p:stCondLst>'
        f'<p:childTnLst>{children}</p:childTnLst></p:cTn></p:par>'
    )


def _blocks_xml(blocks: Iterable[Block], ids: _Ids, bld: list[str],
                cue_map: dict[str, list[MediaNode]] | None = None) -> str:
    out: list[str] = []
    cue_map = cue_map or {}
    for blk in blocks:
        b_id = ids.next()
        effect_pars = []
        for o in blk.effects:
            effect_pars.append(_effect_xml(o, ids, bld))
            if isinstance(o, EffectInstance) and o.label and o.label in cue_map:
                for cue in cue_map[o.label]:
                    call = _MediaCall(shape_id=cue.shape_id, duration_ms=cue.duration_ms,
                                      trigger="with", delay=int(o.delay + cue.link_delay_ms))
                    effect_pars.append(_effect_xml(call, ids, bld))
        out.append(
            f'<p:par><p:cTn id="{b_id}" fill="hold"><p:stCondLst><p:cond delay="{blk.offset}"/></p:stCondLst>'
            f'<p:childTnLst>{"".join(effect_pars)}</p:childTnLst></p:cTn></p:par>'
        )
    return "".join(out)


def _group_xml(group: MainGroup, ids: _Ids, bld: list[str],
               cue_map: dict[str, list[MediaNode]] | None = None) -> str:
    g_id = ids.next()
    delay = "0" if group.auto_start else "indefinite"
    return (
        f'<p:par><p:cTn id="{g_id}" fill="hold"><p:stCondLst><p:cond delay="{delay}"/></p:stCondLst>'
        f'<p:childTnLst>{_blocks_xml(group.blocks, ids, bld, cue_map)}</p:childTnLst></p:cTn></p:par>'
    )


def _trigger_xml(tg: TriggerGroup, ids: _Ids, bld: list[str],
                 cue_map: dict[str, list[MediaNode]] | None = None) -> str:
    seq_id = ids.next()
    g_id = ids.next()
    blocks = _blocks_xml(tg.blocks, ids, bld, cue_map)
    t = tg.trigger_id
    return (
        f'<p:seq concurrent="1" nextAc="seek"><p:cTn id="{seq_id}" restart="whenNotActive" fill="hold" '
        f'evtFilter="cancelBubble" nodeType="interactiveSeq"><p:stCondLst>'
        f'<p:cond evt="onClick" delay="0"><p:tgtEl><p:spTgt spid="{t}"/></p:tgtEl></p:cond></p:stCondLst>'
        f'<p:endSync evt="end" delay="0"><p:rtn val="all"/></p:endSync><p:childTnLst>'
        f'<p:par><p:cTn id="{g_id}" fill="hold"><p:stCondLst><p:cond delay="0"/></p:stCondLst>'
        f'<p:childTnLst>{blocks}</p:childTnLst></p:cTn></p:par>'
        f'</p:childTnLst></p:cTn><p:nextCondLst><p:cond evt="onClick" delay="0"><p:tgtEl>'
        f'<p:spTgt spid="{t}"/></p:tgtEl></p:cond></p:nextCondLst></p:seq>'
    )


def _media_timing_xml(node: MediaNode, ids: _Ids) -> str:
    c = ids.next()
    vol = int(round(max(0.0, min(1.0, node.volume)) * 100000))
    tag = "p:audio" if node.kind == "audio" else "p:video"
    end_cond = ""
    if node.kind == "audio":
        end_cond = (
            '<p:endCondLst><p:cond evt="onStopAudio" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:endCondLst>'
        )
    loop_attr = ' repeatCount="indefinite"' if node.loop else ""
    return (
        f'<{tag}><p:cMediaNode vol="{vol}"><p:cTn id="{c}"{loop_attr} fill="hold" display="0">'
        f'<p:stCondLst><p:cond delay="indefinite"/></p:stCondLst>{end_cond}</p:cTn>'
        f'<p:tgtEl><p:spTgt spid="{node.shape_id}"/></p:tgtEl></p:cMediaNode></{tag}>'
    )


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------
def compile_timing(timeline: Timeline | None, media: Iterable[MediaNode] = ()) -> str:
    """Compile a timeline (+ optional media nodes) to a ``<p:timing>`` string.

    Returns an empty string when there is nothing to animate.
    """
    ids = _Ids()
    bld: list[str] = []

    groups: list[MainGroup] = []
    triggers: list[TriggerGroup] = []
    media_nodes = list(media)

    cue_map: dict[str, list[MediaNode]] = {}
    for m in media_nodes:
        if m.link:
            cue_map.setdefault(m.link, []).append(m)

    if timeline is not None and timeline:
        timeline.finalize()
        groups = [MainGroup(auto_start=g.auto_start, effects=list(g.effects),
                            blocks=[Block(offset=b.offset, effects=list(b.effects)) for b in g.blocks])
                  for g in timeline.groups]
        triggers = [TriggerGroup(trigger_id=t.trigger_id, trigger_name=t.trigger_name, effects=list(t.effects),
                                 blocks=[Block(offset=b.offset, effects=list(b.effects)) for b in t.blocks])
                    for t in timeline.triggers]

    # Validate per-click SFX labels against the timeline.
    if cue_map:
        known_labels = {o.label for g in groups for b in g.blocks for o in b.effects
                        if isinstance(o, EffectInstance) and o.label}
        known_labels |= {o.label for t in triggers for b in t.blocks for o in b.effects
                         if isinstance(o, EffectInstance) and o.label}
        missing = sorted(set(cue_map) - known_labels)
        if missing:
            raise ValueError(f"sfx() label(s) not found in timeline: {missing}")

    # Click-to-play media: interactive sequence triggered by clicking the media shape itself.
    for m in media_nodes:
        if not m.autoplay and m.link is None:
            triggers.append(TriggerGroup(
                trigger_id=m.shape_id, trigger_name=f"media_{m.shape_id}", effects=[],
                blocks=[Block(offset=0, effects=[_MediaCall(shape_id=m.shape_id, duration_ms=m.duration_ms,
                                                            trigger="click")])],
            ))

    # Autoplay media are injected as media-call blocks in an auto-starting group.
    autoplay = [m for m in media_nodes if m.autoplay]
    if autoplay:
        if not groups:
            groups = [MainGroup(auto_start=True)]
        if not groups[0].auto_start:
            groups.insert(0, MainGroup(auto_start=True))
        target = groups[0]
        for m in autoplay:
            call = _MediaCall(shape_id=m.shape_id, duration_ms=m.duration_ms, trigger="click")
            blk = Block(offset=int(m.start_ms), effects=[call])  # type: ignore[list-item]
            target.blocks.append(blk)
        # trigger must be 'with' for everything except the very first block effect
        target.blocks.sort(key=lambda b: b.offset)
        for bi, blk in enumerate(target.blocks):
            for ei, obj in enumerate(blk.effects):
                if isinstance(obj, _MediaCall):
                    obj.trigger = "click" if (bi == 0 and ei == 0) else "with"

    if not groups and not triggers and not media_nodes:
        return ""

    root_id = ids.next()          # 1
    body: list[str] = []

    if groups:
        main_id = ids.next()      # 2
        groups_xml = "".join(_group_xml(g, ids, bld, cue_map) for g in groups)
        body.append(
            f'<p:seq concurrent="1" nextAc="seek"><p:cTn id="{main_id}" dur="indefinite" nodeType="mainSeq">'
            f'<p:childTnLst>{groups_xml}</p:childTnLst></p:cTn>'
            '<p:prevCondLst><p:cond evt="onPrev" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:prevCondLst>'
            '<p:nextCondLst><p:cond evt="onNext" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:nextCondLst>'
            '</p:seq>'
        )

    for node in media_nodes:
        body.append(_media_timing_xml(node, ids))

    for tg in triggers:
        body.append(_trigger_xml(tg, ids, bld, cue_map))

    bld_xml = f'<p:bldLst>{"".join(bld)}</p:bldLst>' if bld else ""
    return (
        '<p:timing><p:tnLst><p:par><p:cTn id="%d" dur="indefinite" restart="never" nodeType="tmRoot">'
        '<p:childTnLst>%s</p:childTnLst></p:cTn></p:par></p:tnLst>%s</p:timing>'
        % (root_id, "".join(body), bld_xml)
    )
