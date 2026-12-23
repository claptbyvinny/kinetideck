"""Declarative animation model + timeline scheduler for KinetiDeck.

Terms
-----
EffectSpec
    A pure description of *what* an effect is (fade, spin, motion path...).
EffectInstance
    One effect applied to one shape, with timing (duration, delay, repeat...).
Timeline
    Ordered animation script for a slide.  Produces click groups ("steps")
    or, with ``auto=True``, a single self-running schedule.

PowerPoint timing-tree facts encoded here (verified against PowerPoint 16
COM-authored decks, see docs/ANIMATION_MECHANICS.md):

* A click group is a ``<p:par>`` directly under ``mainSeq/childTnLst`` with
  ``<p:cond delay="indefinite"/>``.  Inside it, each *timeline block* is a
  ``<p:par>`` whose own start-condition delay is the block's offset in ms.
* "With Previous" effects share their block with the previous effect.
* "After Previous" opens a new block at the end of the previous block/effect.
* Effective duration = duration × repeat × (2 if auto_reverse else 1).
"""
from __future__ import annotations

from dataclasses import dataclass, field
import math
import re
from typing import Any, Sequence

from .constants import FILTER_ALIASES, FILTER_PRESETS, FLY_ENTRANCE, FLY_EXIT, WIPE_DIRS


# ---------------------------------------------------------------------------
# Effect specification
# ---------------------------------------------------------------------------
@dataclass
class EffectSpec:
    effect: str                 # builder key (see timing.py)
    mode: str                   # entr | exit | emph | path | custom
    preset_class: str           # entr | exit | emph | path | custom
    preset_id: int
    preset_subtype: int = 0
    opts: dict[str, Any] = field(default_factory=dict)
    default_duration: int = 500
    build_mode: str = "shape"   # shape | allAtOnce | paragraph


def _f(v: float) -> str:
    """Compact float formatting for paths and formulas."""
    s = f"{v:.5f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def _fmt_num(v: float | int) -> str:
    """Format numbers without trailing .0 for XML attributes."""
    if isinstance(v, bool):
        return "1" if v else "0"
    if float(v).is_integer():
        return str(int(v))
    return f"{v:.4f}".rstrip("0").rstrip(".")


def _parse_filter_name(effect: str, opts: dict[str, Any]) -> str:
    """Resolve a filter-based effect name + options into a vocabulary key."""
    if effect in FILTER_PRESETS:
        # Parameterised aliases may still come through here
        return effect
    if effect.startswith("wipe_"):
        d = effect.split("_", 1)[1]
        if d in WIPE_DIRS:
            return WIPE_DIRS[d]
    if effect in ("circle_in", "circle_out"):
        return "circle(in)" if effect == "circle_in" else "circle(out)"
    if effect == "wipe":
        d = str(opts.get("direction", opts.get("dir", "down"))).lower()
        if d not in WIPE_DIRS:
            raise ValueError(f"Unknown wipe direction {d!r}; use up/right/down/left")
        return WIPE_DIRS[d]
    if effect == "wheel":
        spokes = int(opts.get("spokes", 1))
        key = f"wheel({spokes})"
        if key not in FILTER_PRESETS:
            raise ValueError("wheel spokes must be one of 1,2,3,4,8")
        return key
    if effect == "circle":
        return "circle(in)" if str(opts.get("direction", "in")).lower() == "in" else "circle(out)"
    if effect == "strips":
        return f"strips({opts.get('direction', 'downLeft')})"
    if effect == "blinds":
        return f"blinds({opts.get('direction', 'horizontal')})"
    if effect == "checkerboard":
        return f"checkerboard({opts.get('direction', 'across')})"
    if effect == "barn":
        return f"barn({opts.get('direction', 'inVertical')})"
    if effect == "randombar":
        return f"randombar({opts.get('direction', 'horizontal')})"
    if effect in FILTER_ALIASES:
        key = FILTER_ALIASES[effect]
        if key.startswith("wipe("):
            d = key[5:-1]
            return WIPE_DIRS[d]
        return key
    raise KeyError(effect)


_FILTER_NAMES = {"fade", "dissolve", "wipe", "wheel", "wedge", "circle", "strips", "blinds",
                 "checkerboard", "barn", "randombar", "wipe_up", "wipe_down", "wipe_left", "wipe_right",
                 "circle_in", "circle_out"}


def make_effect(effect: str, mode: str | None = None, **opts: Any) -> EffectSpec:
    """Create an :class:`EffectSpec` from a friendly effect name and options.

    Parameters
    ----------
    effect:
        Entrance filters: ``fade dissolve wipe wheel wedge circle circle_in
        circle_out strips blinds checkerboard barn randombar fly zoom appear``.
        Exit: prefix ``exit_`` or suffix ``_out`` (``fade_out``, ``exit_wipe``,
        ``disappear``) or pass ``mode="exit"``.  Emphasis: ``spin grow shrink
        pulse transparency fill_color text_color stroke_color bold underline
        blink color_pulse``.  Motion: ``path`` (alias ``move``).  Compound:
        ``custom`` with ``behaviors=[...]``.
    mode:
        Force ``"entr"`` / ``"exit"`` for filter effects.
    opts:
        Effect-specific keyword options.  ``duration`` sets the default
        duration stored on the spec (the Timeline call can still override it).
        ``auto_reverse`` / ``repeat`` / ``accel`` / ``decel`` may be supplied
        here as defaults for presets such as ``pulse``.
    """
    raw = effect
    name = effect.strip().lower().replace("-", "_").replace(" ", "_")
    opts = dict(opts)
    forced_mode = mode
    if name.startswith("exit_"):
        forced_mode = "exit"
        name = name[5:]
    elif name.endswith("_out") and name not in ("fade_out", "wipe_out", "zoom_out"):
        forced_mode = "exit"
        name = name[:-4]

    # --- special names ------------------------------------------------------
    if name == "fade_out":
        forced_mode, name = "exit", "fade"
    elif name == "wipe_out":
        forced_mode, name = "exit", "wipe"
    elif name == "disappear":
        return EffectSpec("appear", "exit", "exit", 1, 0, {}, 1, "shape")
    elif name == "appear":
        return EffectSpec("appear", "entr", "entr", 1, 0, {}, 1, "shape")
    elif name == "move":
        name = "path"

    # --- filter based entrance / exit --------------------------------------
    if name in _FILTER_NAMES:
        m = forced_mode or "entr"
        if m not in ("entr", "exit"):
            raise ValueError(f"Filter effect {raw!r} supports mode 'entr' or 'exit'")
        key = _parse_filter_name(name, opts)
        if key not in FILTER_PRESETS:
            raise ValueError(f"Unsupported filter {key!r}")
        pid, sub = FILTER_PRESETS[key]
        return EffectSpec("filter", m, m, pid, sub, {"filter": key}, 500, "shape")

    if name == "fly":
        m = forced_mode or "entr"
        if m not in ("entr", "exit"):
            raise ValueError("fly supports entrance or exit mode")
        direction = str(opts.get("direction", opts.get("from", "bottom"))).lower()
        table = FLY_ENTRANCE if m == "entr" else FLY_EXIT
        if direction not in table:
            raise ValueError(f"fly direction must be one of {sorted(table)}")
        sub, attr, formula = table[direction]
        return EffectSpec("fly", m, m, 2, sub,
                          {"direction": direction, "attr": attr, "formula": formula},
                          500, "shape")

    if name == "zoom":
        m = forced_mode or "entr"
        if m == "exit":
            raise ValueError("zoom exit is not verified; use shrink + fade_out or a custom compound")
        return EffectSpec("zoom", "entr", "entr", 23, 16, {}, 500, "shape")

    # --- emphasis -----------------------------------------------------------
    if name in ("spin", "rotate"):
        return EffectSpec("spin", "emph", "emph", 8, 0, dict(opts), 1000, "shape")
    if name == "grow":
        return EffectSpec("scale", "emph", "emph", 6, 0, dict(opts), 500, "shape")
    if name == "shrink":
        return EffectSpec("scale", "emph", "emph", 6, 0, {"scale": 60, **opts}, 500, "shape")
    if name == "pulse":
        o = {"scale": 105, "duration": 250, "auto_reverse": True, "repeat": 2, **opts}
        return EffectSpec("scale", "emph", "emph", 6, 0, o, 250, "shape")
    if name in ("transparency", "opacity", "fade_to"):
        return EffectSpec("transparency", "emph", "emph", 9, 0, dict(opts), 500, "shape")
    if name in ("fill_color", "fill", "change_fill"):
        return EffectSpec("fill_color", "emph", "emph", 19, 0, dict(opts), 500, "allAtOnce")
    if name in ("text_color", "font_color", "change_font_color"):
        return EffectSpec("text_color", "emph", "emph", 3, 2, dict(opts), 500, "paragraph")
    if name in ("stroke_color", "line_color"):
        return EffectSpec("stroke_color", "emph", "emph", 60, 0, dict(opts), 500, "shape")
    if name == "bold":
        return EffectSpec("bold", "emph", "emph", 15, 0, dict(opts), 1, "paragraph")
    if name == "underline":
        return EffectSpec("underline", "emph", "emph", 18, 0, dict(opts), 500, "paragraph")
    if name == "blink":
        return EffectSpec("blink", "emph", "emph", 35, 0, dict(opts), 1000, "shape")
    if name == "color_pulse":
        return EffectSpec("color_pulse", "emph", "emph", 27, 0, dict(opts), 1000, "paragraph")

    # --- motion paths -------------------------------------------------------
    if name == "path":
        o = dict(opts)
        if "path" not in o:
            dx, dy = o.get("dx"), o.get("dy")
            if "dx_in" in o or "dy_in" in o:
                dx = float(o.get("dx_in", 0)) / 13.3333333333
                dy = float(o.get("dy_in", 0)) / 7.5
            if dx is None and dy is None:
                dx, dy = 0.25, 0.0
            dx, dy = float(dx or 0.0), float(dy or 0.0)
            o["path"] = f"M 0 0 L {_f(dx)} {_f(dy)} E"
        return EffectSpec("path", "path", "path", 0, 0, o, 1500, "shape")

    # --- compound / custom ---------------------------------------------------
    if name in ("custom", "compound"):
        return EffectSpec("custom", "custom", "entr", 0, 0, dict(opts), 800, "shape")

    raise ValueError(
        f"Unknown effect {raw!r}. Known: fade, dissolve, wipe, wheel, wedge, circle, strips, "
        "blinds, checkerboard, barn, randombar, fly, zoom, appear, fade_out, disappear, spin, "
        "grow, shrink, pulse, transparency, fill_color, text_color, stroke_color, bold, "
        "underline, blink, color_pulse, path, custom"
    )


# ---------------------------------------------------------------------------
# Path builders (slide-relative fractions: dx 1.0 = slide width, dy 1.0 = slide height)
# ---------------------------------------------------------------------------
def path_polyline(points: Sequence[tuple[float, float]], close: bool = False) -> str:
    """Polyline motion path from relative (dx, dy) offsets."""
    if not points:
        raise ValueError("points must not be empty")
    parts = [f"M {_f(points[0][0])} {_f(points[0][1])}"]
    for x, y in points[1:]:
        parts.append(f"L {_f(x)} {_f(y)}")
    if close:
        parts.append("Z")
    parts.append("E")
    return " ".join(parts)


def path_cubic(points: Sequence[tuple[float, float]], closed: bool = False) -> str:
    """Cubic Bézier motion path: 1 + 3n points (start, then c1,c2,end...)."""
    if len(points) < 4 or (len(points) - 1) % 3 != 0:
        raise ValueError("cubic path needs 1 + 3n points")
    parts = [f"M {_f(points[0][0])} {_f(points[0][1])}"]
    for i in range(1, len(points), 3):
        c1, c2, p = points[i], points[i + 1], points[i + 2]
        parts.append(f"C {_f(c1[0])} {_f(c1[1])} {_f(c2[0])} {_f(c2[1])} {_f(p[0])} {_f(p[1])}")
    if closed:
        parts.append("Z")
    parts.append("E")
    return " ".join(parts)


def path_circle(radius: float = 0.12, start_angle: float = math.pi) -> str:
    """Closed circular motion path starting and ending at (0, 0).

    The circle's centre is at ``(radius, 0)`` so a shape placed at the
    leftmost point of its orbit returns exactly to its resting spot.
    """
    k = 0.5522847498 * radius
    cx, cy = radius, 0.0
    angles = [start_angle + i * math.pi / 2 for i in range(4)]
    pts = [(cx + radius * math.cos(a), cy + radius * math.sin(a)) for a in angles]
    tang = [(-math.sin(a), math.cos(a)) for a in angles]
    parts = [f"M {_f(pts[0][0])} {_f(pts[0][1])}"]
    for i in range(4):
        a, b = i, (i + 1) % 4
        c1 = (pts[a][0] + k * tang[a][0], pts[a][1] + k * tang[a][1])
        c2 = (pts[b][0] - k * tang[b][0], pts[b][1] - k * tang[b][1])
        parts.append(f"C {_f(c1[0])} {_f(c1[1])} {_f(c2[0])} {_f(c2[1])} {_f(pts[b][0])} {_f(pts[b][1])}")
    parts.append("Z E")
    return " ".join(parts)


def path_arc(dx: float = 0.3, dy: float = 0.0, lift: float = 0.15) -> str:
    """Arc from (0,0) to (dx,dy) bulging upward by ``lift``."""
    c1 = (dx * 0.33, dy * 0.33 - lift)
    c2 = (dx * 0.66, dy * 0.66 - lift)
    return path_cubic([(0, 0), c1, c2, (dx, dy)])


def path_loop(dx: float = 0.3) -> str:
    """Horizontal loop-de-loop then forward, e.g. for a plane/bird path."""
    return path_cubic([(0, 0), (dx * 0.2, -0.25), (dx * 0.8, -0.25), (dx, 0)])


# ---------------------------------------------------------------------------
# Timeline model
# ---------------------------------------------------------------------------
def _jsonable(v: Any) -> Any:
    if isinstance(v, dict):
        return {str(k): _jsonable(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_jsonable(x) for x in v]
    if isinstance(v, (str, int, float, bool)) or v is None:
        return v
    return str(v)


def _spec_dict(spec: EffectSpec) -> dict[str, Any]:
    return {"effect": spec.effect, "mode": spec.mode, "preset_class": spec.preset_class,
            "preset_id": spec.preset_id, "preset_subtype": spec.preset_subtype,
            "opts": _jsonable(spec.opts)}


@dataclass
class EffectInstance:
    spec: EffectSpec
    target_id: int
    target_name: str
    trigger: str = "click"          # click | with | after
    duration: int = 500
    delay: int = 0
    repeat: float = 1.0
    auto_reverse: bool = False
    accel: float = 0.0
    decel: float = 0.0
    build: str = "all"              # all | word | letter
    label: str | None = None
    para_start: int = 0
    para_end: int = 0
    # filled by finalize()
    group: int = 0
    block: int = 0
    start_ms: float = 0.0
    end_ms: float = 0.0

    @property
    def total_duration(self) -> float:
        return self.duration * max(1.0, float(self.repeat)) * (2.0 if self.auto_reverse else 1.0)


@dataclass
class Block:
    offset: int
    effects: list[EffectInstance] = field(default_factory=list)


@dataclass
class MainGroup:
    auto_start: bool
    effects: list[EffectInstance] = field(default_factory=list)
    blocks: list[Block] = field(default_factory=list)


@dataclass
class TriggerGroup:
    trigger_id: int
    trigger_name: str
    effects: list[EffectInstance] = field(default_factory=list)
    blocks: list[Block] = field(default_factory=list)


def _split_timing_kwargs(kw: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any], str | None]:
    """Split call kwargs into explicit timing fields, effect opts, and mode."""
    opts = dict(kw)
    timing: dict[str, Any] = {}
    timing["duration"] = opts.pop("duration", None)
    timing["delay"] = int(opts.pop("delay", 0) or 0)
    timing["repeat"] = opts.pop("repeat", None)
    rev = opts.pop("auto_reverse", opts.pop("reverse", None))
    timing["auto_reverse"] = None if rev is None else bool(rev)
    ease = opts.pop("ease", opts.pop("easing", None))
    accel = opts.pop("accel", None)
    decel = opts.pop("decel", None)
    if ease is not None:
        e = str(ease).lower()
        table = {"in": (0.5, 0.0), "out": (0.0, 0.5), "inout": (0.35, 0.35),
                 "in-out": (0.35, 0.35), "smooth": (0.3, 0.3), "none": (0.0, 0.0)}
        if e not in table:
            raise ValueError(f"Unknown ease {ease!r}; use in/out/inout/smooth/none")
        accel, decel = table[e]
    timing["accel"] = accel
    timing["decel"] = decel
    timing["build"] = opts.pop("build", "all")
    timing["label"] = opts.pop("label", None)
    timing["stagger"] = int(opts.pop("stagger", 0) or 0)
    mode = opts.pop("mode", None)
    return timing, opts, mode


def _prepare(effect: str | EffectSpec, kw: dict[str, Any]) -> tuple[EffectSpec, dict[str, Any]]:
    timing, opts, mode = _split_timing_kwargs(kw)
    if isinstance(effect, EffectSpec):
        spec = effect
        if opts or mode:
            base_opts = {**spec.opts, **opts}
            new_mode = mode or (spec.mode if spec.mode in ("exit", "entr") and spec.effect in ("filter", "fly") else None)
            if spec.effect == "custom":
                spec = make_effect("custom", **base_opts)
            elif mode:
                spec = make_effect(spec.effect, mode=mode, **base_opts)
            elif opts:
                spec = make_effect(spec.effect, mode=spec.mode if spec.effect in ("filter", "fly") else None, **base_opts)
            else:
                spec = make_effect(spec.effect, mode=new_mode, **base_opts)
    else:
        spec = make_effect(effect, mode=mode, **opts)

    so = spec.opts
    duration = timing["duration"]
    if duration is None:
        duration = int(so.get("duration", spec.default_duration))
    repeat = timing["repeat"]
    if repeat is None:
        repeat = float(so.get("repeat", 1.0))
    auto_reverse = timing["auto_reverse"]
    if auto_reverse is None:
        auto_reverse = bool(so.get("auto_reverse", False))
    accel = float(timing["accel"] if timing["accel"] is not None else so.get("accel", 0.0) or 0.0)
    decel = float(timing["decel"] if timing["decel"] is not None else so.get("decel", 0.0) or 0.0)
    timing.update(duration=int(duration), repeat=float(repeat), auto_reverse=auto_reverse,
                  accel=accel, decel=decel)
    return spec, timing


class Timeline:
    """Animation script for a slide (main sequence + interactive triggers).

    Click mode (default): ``click()`` starts a new click step (press/space/
    arrow advances to it).  Auto mode (``auto=True``): the whole timeline runs
    by itself from slide start; ``click()`` opens a new sequential block and
    schedule times are absolute milliseconds.
    """

    def __init__(self, slide: Any, auto: bool = False):
        self.slide = slide
        self.auto = auto
        self._groups: list[MainGroup] = []
        self._current: MainGroup | None = None
        self._triggers: dict[int, TriggerGroup] = {}
        self._finalized = False
        self._schedule: list[dict[str, Any]] = []

    # ------------------------------------------------------------------ main
    def _resolve(self, target: Any) -> tuple[int, str]:
        return self.slide._resolve_target(target)

    def _new_group(self, auto_start: bool) -> MainGroup:
        g = MainGroup(auto_start=auto_start)
        self._groups.append(g)
        self._current = g
        return g

    def _add(self, trigger: str, target: Any, effect: str | EffectSpec, **kw: Any) -> list[EffectInstance]:
        self._finalized = False
        spec, timing = _prepare(effect, kw)
        targets = list(target) if isinstance(target, (list, tuple)) else [target]
        if not targets:
            raise ValueError("No target shapes given")
        base_delay = timing["delay"]
        stagger = timing["stagger"]

        if self.auto:
            if not self._groups:
                self._new_group(auto_start=True)
            group = self._groups[0]
            if trigger not in ("click", "with", "after"):
                trigger = "click"
        else:
            if trigger == "click" or self._current is None or not self._groups:
                group = self._new_group(auto_start=False)
                trigger = "click"
            else:
                group = self._current

        out: list[EffectInstance] = []
        for i, tgt in enumerate(targets):
            sid, sname = self._resolve(tgt)
            pst, pen = self.slide._paragraph_range(sid, spec.opts)
            trig = trigger if i == 0 else ("with" if trigger != "after" else "after")
            inst = EffectInstance(
                spec=spec, target_id=sid, target_name=sname, trigger=trig,
                duration=timing["duration"], delay=base_delay + i * stagger,
                repeat=timing["repeat"], auto_reverse=timing["auto_reverse"],
                accel=timing["accel"], decel=timing["decel"], build=str(timing["build"]),
                label=timing["label"] if i == 0 else (f"{timing['label']}#{i}" if timing["label"] else None),
                para_start=pst, para_end=pen,
            )
            out.append(inst)
        group.effects.extend(out)
        return out

    def click(self, target: Any, effect: str | EffectSpec, **kw: Any) -> list[EffectInstance]:
        """Start a new click step (or new sequential block in auto mode)."""
        return self._add("click", target, effect, **kw)

    # `add` is the neutral alias used by templates
    def add(self, target: Any, effect: str | EffectSpec, **kw: Any) -> list[EffectInstance]:
        return self._add("click", target, effect, **kw)

    def with_prev(self, target: Any, effect: str | EffectSpec, **kw: Any) -> list[EffectInstance]:
        """Run at the same time as the previous effect (same step)."""
        return self._add("with", target, effect, **kw)

    with_previous = with_prev

    def after_prev(self, target: Any, effect: str | EffectSpec, **kw: Any) -> list[EffectInstance]:
        """Run immediately after the previous effect finishes."""
        return self._add("after", target, effect, **kw)

    after_previous = after_prev

    def trigger(self, trigger_shape: Any) -> "TriggerTimeline":
        """Interactive sequence that fires when ``trigger_shape`` is clicked."""
        tid, tname = self._resolve(trigger_shape)
        if tid not in self._triggers:
            self._triggers[tid] = TriggerGroup(trigger_id=tid, trigger_name=tname)
        return TriggerTimeline(self, self._triggers[tid])

    # -------------------------------------------------------------- finalize
    def finalize(self) -> None:
        for g in self._groups:
            g.blocks = _build_blocks(g.effects)
        for tg in self._triggers.values():
            tg.blocks = _build_blocks(tg.effects)
        rows: list[dict[str, Any]] = []
        for gi, g in enumerate(self._groups):
            for bi, blk in enumerate(g.blocks):
                for inst in blk.effects:
                    inst.group = gi
                    inst.block = bi
                    inst.start_ms = blk.offset + inst.delay
                    inst.end_ms = inst.start_ms + inst.total_duration
            for inst in g.effects:
                rows.append({
                    "label": inst.label, "target": inst.target_name, "target_id": inst.target_id,
                    "effect": inst.spec.effect, "mode": inst.spec.mode, "trigger": inst.trigger,
                    "group": gi, "group_auto": g.auto_start, "block": inst.block,
                    "start_ms": inst.start_ms, "end_ms": inst.end_ms,
                    "duration_ms": inst.duration, "delay_ms": inst.delay,
                    "repeat": inst.repeat, "auto_reverse": inst.auto_reverse,
                    "accel": inst.accel, "decel": inst.decel, "build": inst.build,
                    "para_start": inst.para_start, "para_end": inst.para_end,
                    "spec": _spec_dict(inst.spec),
                })
        for tg in self._triggers.values():
            for bi, blk in enumerate(tg.blocks):
                for inst in blk.effects:
                    inst.group = -1
                    inst.block = bi
                    inst.start_ms = blk.offset + inst.delay
                    inst.end_ms = inst.start_ms + inst.total_duration
            for inst in tg.effects:
                rows.append({
                    "label": inst.label, "target": inst.target_name, "target_id": inst.target_id,
                    "effect": inst.spec.effect, "mode": inst.spec.mode,
                    "trigger": f"on_click:{tg.trigger_name}", "trigger_id": tg.trigger_id,
                    "trigger_name": tg.trigger_name, "group": -1, "group_auto": False,
                    "block": inst.block, "start_ms": inst.start_ms, "end_ms": inst.end_ms,
                    "duration_ms": inst.duration, "delay_ms": inst.delay,
                    "repeat": inst.repeat, "auto_reverse": inst.auto_reverse,
                    "accel": inst.accel, "decel": inst.decel, "build": inst.build,
                    "para_start": inst.para_start, "para_end": inst.para_end,
                    "spec": _spec_dict(inst.spec),
                })
        self._schedule = rows
        self._finalized = True

    @property
    def groups(self) -> list[MainGroup]:
        if not self._finalized:
            self.finalize()
        return self._groups

    @property
    def triggers(self) -> list[TriggerGroup]:
        if not self._finalized:
            self.finalize()
        return list(self._triggers.values())

    def schedule(self) -> list[dict[str, Any]]:
        """Flat timing table for every effect (ms).

        For auto timelines ``start_ms`` is absolute from slide start.  For
        click-driven timelines times are relative to the start of each click
        step (``group`` identifies the step).
        """
        self.finalize()
        return [dict(r) for r in self._schedule]

    def cue_time(self, label: str) -> float:
        """Absolute start time (ms) of a labelled effect (auto timelines only)."""
        self.finalize()
        for r in self._schedule:
            if r["label"] == label:
                if not (self.auto or r["group_auto"]):
                    raise ValueError(f"Effect {label!r} is click-triggered; cue_time needs an auto timeline")
                return float(r["start_ms"])
        raise KeyError(f"No animation labelled {label!r}")

    def effect_end(self, label: str) -> float:
        """Absolute end time (ms) of a labelled effect on an auto timeline."""
        self.finalize()
        for r in self._schedule:
            if r["label"] == label:
                if not (self.auto or r["group_auto"]):
                    raise ValueError(f"Effect {label!r} is click-triggered; effect_end needs an auto timeline")
                return float(r["end_ms"])
        raise KeyError(f"No animation labelled {label!r}")

    @property
    def total_ms(self) -> float:
        """Total run time of an auto timeline; 0 for click-driven decks."""
        self.finalize()
        if not self.auto:
            return 0.0
        return max((r["end_ms"] for r in self._schedule if r["group"] == 0), default=0.0)

    def preview_schedule(self, media: Any = (), *, transition: dict[str, Any] | None = None,
                         click_pause_ms: float = 700.0, trigger_pause_ms: float = 650.0,
                         between_triggers_ms: float = 800.0, default_hold_ms: float = 900.0,
                         default_blank_ms: float = 4000.0) -> dict[str, Any]:
        """Deterministic auto-running preview plan (absolute ms from slide start).

        Click steps are auto-advanced with ``click_pause_ms`` gaps, interactive
        trigger sequences run automatically after the main steps (so previews
        can show them), click-to-play media are fired automatically, and linked
        SFX cues are placed relative to their animation labels.  Used by the
        cross-platform software preview renderer and by ``export_video``.
        """
        self.finalize()
        media = list(media)
        transition = transition or {}

        def sname(sid: int) -> str:
            ref = getattr(self.slide, "_shapes_by_id", {}).get(sid)
            return getattr(ref, "name", str(sid))

        effects: list[dict[str, Any]] = []
        media_events: list[dict[str, Any]] = []
        main_rows = [r for r in self._schedule if r["group"] >= 0]
        trigger_rows = [r for r in self._schedule if r["group"] < 0]
        cursor = 0.0
        anim_end_main = 0.0
        has_auto_group = False
        for gi, g in enumerate(self._groups):
            if g.auto_start:
                has_auto_group = True
            grow = [r for r in main_rows if r["group"] == gi]
            gdur = max((r["end_ms"] for r in grow), default=0.0)
            if gi == 0 or g.auto_start:
                gstart = 0.0
            else:
                gstart = cursor + click_pause_ms
            for r in grow:
                row = dict(r)
                row["preview_start_ms"] = round(gstart + float(r["start_ms"]), 3)
                row["preview_end_ms"] = round(gstart + float(r["end_ms"]), 3)
                row["source"] = "main"
                effects.append(row)
                anim_end_main = max(anim_end_main, gstart + float(r["end_ms"]))
            cursor = max(cursor, gstart + gdur)

        trg_cursor = cursor
        first_trg = True
        for tg in self._triggers.values():
            rows = [r for r in trigger_rows if r.get("trigger_name") == tg.trigger_name]
            tgdur = max((r["end_ms"] for r in rows), default=0.0)
            gap = (trigger_pause_ms if trg_cursor > 0 else 0.0) if first_trg else between_triggers_ms
            tstart = trg_cursor + gap
            for r in rows:
                row = dict(r)
                row["preview_start_ms"] = round(tstart + float(r["start_ms"]), 3)
                row["preview_end_ms"] = round(tstart + float(r["end_ms"]), 3)
                row["source"] = "trigger"
                effects.append(row)
            trg_cursor = max(trg_cursor, tstart + tgdur)
            first_trg = False
        cursor = max(cursor, trg_cursor)

        click_media = [m for m in media if not m.autoplay and m.link is None]
        for m in click_media:
            gap = trigger_pause_ms if cursor > 0 else 0.0
            start = cursor + gap
            end = start + max(m.duration_ms, 1)
            media_events.append({"shape_id": m.shape_id, "shape_name": sname(m.shape_id), "kind": m.kind,
                                 "event": "click", "start_ms": round(start, 3), "end_ms": round(end, 3),
                                 "volume": m.volume, "loop": m.loop})
            cursor = max(cursor, end)
        content_end = cursor

        media_end_all = content_end
        for m in media:
            if m.autoplay:
                start = float(m.start_ms)
                end = start + max(m.duration_ms, 1)
                media_events.append({"shape_id": m.shape_id, "shape_name": sname(m.shape_id), "kind": m.kind,
                                     "event": "autoplay", "start_ms": round(start, 3), "end_ms": round(end, 3),
                                     "volume": m.volume, "loop": m.loop})
                media_end_all = max(media_end_all, end)

        label_times: dict[str, list[float]] = {}
        for row in effects:
            if row.get("label"):
                label_times.setdefault(row["label"], []).append(float(row["preview_start_ms"]))
        for m in media:
            if m.link:
                for t0 in label_times.get(m.link, []):
                    start = t0 + float(m.link_delay_ms)
                    end = start + max(m.duration_ms, 1)
                    media_events.append({"shape_id": m.shape_id, "shape_name": sname(m.shape_id), "kind": m.kind,
                                         "event": "sfx", "start_ms": round(start, 3), "end_ms": round(end, 3),
                                         "volume": m.volume, "loop": m.loop, "link": m.link})
                    media_end_all = max(media_end_all, end)

        has_interactions = bool(any(not g.auto_start for g in self._groups) or self._triggers or click_media)
        adv = transition.get("advance_ms")
        if has_auto_group and not has_interactions:
            duration = (anim_end_main + float(adv)) if adv is not None else (anim_end_main + default_hold_ms)
            duration = max(duration, media_end_all)
        elif has_interactions:
            hold = float(adv) if adv is not None else default_hold_ms
            duration = max(content_end + hold, media_end_all)
        else:
            if adv is not None:
                duration = max(float(adv), media_end_all)
            elif anim_end_main > 0:
                duration = max(anim_end_main + default_hold_ms, media_end_all)
            elif media_end_all > 0:
                duration = media_end_all + default_hold_ms
            else:
                duration = float(default_blank_ms)
        duration = max(duration, 100.0)
        return {
            "slide_duration_ms": round(duration, 3),
            "anim_end_main_ms": round(anim_end_main, 3),
            "content_end_ms": round(content_end, 3),
            "media_end_ms": round(media_end_all, 3),
            "has_auto_group": has_auto_group,
            "has_interactions": has_interactions,
            "click_pause_ms": click_pause_ms, "trigger_pause_ms": trigger_pause_ms,
            "between_triggers_ms": between_triggers_ms,
            "default_hold_ms": default_hold_ms,
            "effects": effects,
            "media_events": media_events,
        }

    @property
    def click_count(self) -> int:
        if self.auto:
            return 1 if self._groups else 0
        return sum(1 for g in self._groups if not g.auto_start)

    def __bool__(self) -> bool:
        return bool(self._groups or self._triggers)


class TriggerTimeline:
    """Interactive animation sequence started by clicking a trigger shape.

    Within one trigger, ``click()`` opens a new sequential block after the
    previous one (the trigger click starts the sequence), while ``with_prev``
    and ``after_prev`` behave like in the main timeline.
    """

    def __init__(self, timeline: Timeline, group: TriggerGroup):
        self._tl = timeline
        self._group = group

    def _add(self, trigger: str, target: Any, effect: str | EffectSpec, kw: dict[str, Any]) -> list[EffectInstance]:
        tl = self._tl
        tl._finalized = False
        spec, timing = _prepare(effect, kw)
        targets = list(target) if isinstance(target, (list, tuple)) else [target]
        if not targets:
            raise ValueError("No target shapes given")
        out: list[EffectInstance] = []
        for i, tgt in enumerate(targets):
            sid, sname = tl._resolve(tgt)
            pst, pen = tl.slide._paragraph_range(sid, spec.opts)
            inst = EffectInstance(
                spec=spec, target_id=sid, target_name=sname,
                trigger=trigger if i == 0 else "with",
                duration=timing["duration"], delay=timing["delay"] + i * timing["stagger"],
                repeat=timing["repeat"], auto_reverse=timing["auto_reverse"],
                accel=timing["accel"], decel=timing["decel"], build=str(timing["build"]),
                label=timing["label"] if i == 0 else (f"{timing['label']}#{i}" if timing["label"] else None),
                para_start=pst, para_end=pen,
            )
            out.append(inst)
        self._group.effects.extend(out)
        return out

    def click(self, target: Any, effect: str | EffectSpec, **kw: Any) -> list[EffectInstance]:
        return self._add("click", target, effect, kw)

    def add(self, target: Any, effect: str | EffectSpec, **kw: Any) -> list[EffectInstance]:
        return self._add("click", target, effect, kw)

    def with_prev(self, target: Any, effect: str | EffectSpec, **kw: Any) -> list[EffectInstance]:
        return self._add("with", target, effect, kw)

    with_previous = with_prev

    def after_prev(self, target: Any, effect: str | EffectSpec, **kw: Any) -> list[EffectInstance]:
        return self._add("after", target, effect, kw)

    after_previous = after_prev

    def schedule(self) -> list[dict[str, Any]]:
        self._tl.finalize()
        rows = []
        for bi, blk in enumerate(self._group.blocks):
            for inst in blk.effects:
                rows.append({
                    "label": inst.label, "target": inst.target_name, "effect": inst.spec.effect,
                    "mode": inst.spec.mode, "trigger": f"on_click:{self._group.trigger_name}",
                    "block": bi, "start_ms": blk.offset + inst.delay,
                    "end_ms": blk.offset + inst.delay + inst.total_duration,
                })
        return rows


def _build_blocks(effects: list[EffectInstance]) -> list[Block]:
    """Group a flat effect list into PowerPoint timeline blocks.

    * click -> new block starting at the current cursor (end of previous work)
    * with  -> joins the latest block
    * after -> new block starting at the cursor
    """
    blocks: list[Block] = []
    cursor = 0.0
    current: Block | None = None
    for inst in effects:
        trig = inst.trigger if inst.trigger in ("click", "with", "after") else "click"
        if trig == "with" and current is not None:
            current.effects.append(inst)
            inst.trigger = "with"
            cursor = max(cursor, current.offset + inst.delay + inst.total_duration)
            continue
        if trig == "with":
            trig = "click"   # with-prev on a fresh step acts as its click effect
        offset = 0 if current is None else int(round(cursor))
        current = Block(offset=offset, effects=[inst])
        inst.trigger = trig
        blocks.append(current)
        cursor = max(cursor, offset + inst.delay + inst.total_duration)
    return blocks
