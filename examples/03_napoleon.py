"""KinetiDeck cinematic 03 — NAPOLÉON: THE MAN WHO REDREW EUROPE (18 slides).

Run:
    .venv\\Scripts\\kd.exe build examples\\03_napoleon.py --out out\\napoleon.pptx --review
    .venv\\Scripts\\kd.exe review out\\napoleon.pptx --out out\\napoleon_review --height 480 --fps 30 --sample-fps 2

Design
------
* obsidian / antique gold / imperial crimson palette, Georgia display + Bahnschrift labels
* 21 colour-graded, gold-framed cards from public-domain paintings on Wikimedia Commons
* 4 original editorial schematics (Italy 1796–97, Austerlitz 1805, Europe 1810, Russia 1812)
* 3 frame-rendered motion loops: hero imperial aura, Waterloo rain/smoke Ken Burns, finale dawn
* native PowerPoint wipes, fly-ins, zooms, spins, paths, pulses, grow, custom colour/stagger schedules
* every slide is an auto-timeline with its own synthesized, timeline-cued soundtrack

All figures are approximate public estimates; battle maps are original schematics, not to scale.
Full image credits live on slide 18 and in every slide's speaker notes.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path
from typing import Any, Iterable, Sequence

from kinetideck import Deck, Theme, path_circle, path_polyline
from kinetideck.constants import hex_to_rgb, mix
from kinetideck.synth import SoundCue, make_soundtrack

import napoleon_art as NA
from napoleon_art import (
    ART, ASSETS, BG0, BG1, BLUE, COAL, CRIM, CRIM2, DIM, GOLD, GOLD2, MAPS, MOTION, MUTED, ON_GOLD,
    STEEL, SURF, SURF2, TEXT, TEAL, WHITE, AUSTERLITZ_PTS, EUROPE_DOTS, ITALY_NODES, ITALY_ROUTE_BRANCH,
    ITALY_ROUTE_MAIN, RUSSIA_ADVANCE, RUSSIA_NODES, RUSSIA_RETREAT, SND,
)

ROOT = Path(__file__).resolve().parent.parent

TH = Theme(
    name="empire", bg=BG0, bg2=BG1, surface=SURF, surface2=SURF2,
    text=TEXT, muted=MUTED, accents=(GOLD, CRIM, BLUE, STEEL, GOLD2),
    font="Segoe UI", font_display="Georgia", font_mono="Bahnschrift",
    on_accent=ON_GOLD, dark=True,
)

SW, SH = 13.3334, 7.5


# ===========================================================================
# HELPERS
# ===========================================================================
def add_bg(s, mode: str) -> None:
    s.image(ASSETS / f"bg_{mode}.jpg", 0, 0, SW, SH, name="bg")


def art_h(name: str, w: float) -> float:
    iw, ih = NA.art_dims(name)
    return w * ih / iw


def add_art(s, name: str, x: float, y: float, w: float, sname: str) -> float:
    h = art_h(name, w)
    s.image(NA.art_png(name), x, y, w, h, name=sname)
    return h


def kicker(s, text: str, col: str = GOLD, *, x: float = 0.85, y: float = 0.44, w: float = 10.6, name: str = "kicker"):
    s.rect(x, y + 0.135, 0.34, 0.045, fill=col, radius=0.0225, name=name + "_bar",
           glow={"radius": 6, "color": col, "alpha": 0.55})
    s.text(text, x + 0.48, y, w, 0.30, size=10.5, bold=True, font=TH.font_mono, color=col,
           char_spacing=2.2, name=name)


def footer(s, left: str, page: str, col: str = GOLD, *, y: float = 7.06) -> None:
    s.line(0.85, y - 0.13, 12.48, y - 0.13, color=TEXT, width=0.8, alpha=0.15, name="foot_rule")
    s.text(left, 0.85, y, 10.2, 0.26, size=9.4, font=TH.font_mono, color=MUTED, char_spacing=1.1, name="foot_left")
    s.text(page, 11.55, y, 0.93, 0.26, size=9.4, bold=True, font=TH.font_mono, color=col, align="right",
           char_spacing=1.0, name="foot_page")


def pill(s, label: str, x: float, y: float, w: float, h: float, accent: str = GOLD, name: str = "pill",
         *, fill: str = BG0, alpha: float = 0.80, color: str = TEXT, size: float = 8.6,
         line_alpha: float = 0.55, bold: bool = True, align: str = "center"):
    return s.rect(x, y, w, h, fill=fill, alpha=alpha, line=accent, line_width=0.7, line_alpha=line_alpha,
                  radius=h / 2.0, text=label, size=size, bold=bold, font=TH.font_mono, color=color,
                  align=align, margins=(0.05, 0.0, 0.05, 0.0), name=name)


def tick(tl, label: str, offset: float = 0.0, floor: float = 0.0) -> float:
    return max(floor, float(tl.cue_time(label)) + offset)


def slide_sound(s, tl, cues: list[SoundCue], name: str, root: float, hold_ms: int, *,
                volume: float = 0.86, pad_gain: float = 0.115, pad_chord=(1.0, 1.5, 2.0, 2.5)) -> None:
    slide_ms = float(tl.total_ms) + float(hold_ms)
    pad = SoundCue("pad", 0.0, gain=pad_gain, params={"root": root, "dur": slide_ms / 1000.0 + 0.05, "chord": pad_chord})
    wav = SND / f"{name}.wav"
    make_soundtrack(wav, [pad, *cues], total_ms=slide_ms, tail_ms=80.0)
    s.audio(wav, autoplay=True, volume=volume)


def kin(tl, label: str = "kicker") -> None:
    """Standard entrance block for the kicker bar + label."""
    tl.click("kicker_bar", "wipe", direction="right", duration=360, ease="out", label=label)
    tl.with_prev("kicker", "fade", duration=300, delay=70)


def fade(tl, target, *, after: bool = False, duration: int = 360, delay: int = 0, label: str | None = None, ease: str = "out"):
    fn = tl.after_prev if after else tl.with_prev
    kw = dict(duration=duration, delay=delay, ease=ease)
    if label:
        kw["label"] = label
    return fn(target, "fade", **kw)


def wipe(tl, target, direction: str = "right", *, after: bool = False, duration: int = 520, delay: int = 0,
         label: str | None = None, ease: str = "out"):
    fn = tl.after_prev if after else tl.with_prev
    kw = dict(direction=direction, duration=duration, delay=delay, ease=ease)
    if label:
        kw["label"] = label
    return fn(target, "wipe", **kw)


def zoom(tl, target, *, after: bool = False, duration: int = 420, delay: int = 0, label: str | None = None, ease: str = "out"):
    fn = tl.after_prev if after else tl.with_prev
    kw = dict(duration=duration, delay=delay, ease=ease)
    if label:
        kw["label"] = label
    return fn(target, "zoom", **kw)


def fly(tl, target, direction: str = "bottom", *, after: bool = False, duration: int = 520, delay: int = 0,
        label: str | None = None, stagger: int = 0, ease: str = "out"):
    fn = tl.after_prev if after else tl.with_prev
    kw = dict(direction=direction, duration=duration, delay=delay, ease=ease, stagger=stagger)
    if label:
        kw["label"] = label
    return fn(target, "fly", **kw)


def foot_in(tl, *, after: bool = False, delay: int = 0) -> None:
    fn = tl.after_prev if after else tl.with_prev
    fn("foot_rule", "wipe", direction="right", duration=420, ease="out", delay=delay)
    tl.with_prev("foot_left", "fade", duration=240, delay=delay + 50)
    tl.with_prev("foot_page", "fade", duration=240, delay=delay + 90)


def add_arrow(s, x1: float, y1: float, x2: float, y2: float, color: str, name: str, *, width: float = 2.6,
              halo: bool = True, dash: str | None = None, arrow: bool = True, alpha: float = 1.0) -> tuple[str, str | None]:
    """A native connector with an optional soft halo underlay. Returns (underlay_name, top_name)."""
    und = None
    if halo:
        und = name + "_u"
        s.line(x1, y1, x2, y2, color=color, width=width * 2.6, alpha=0.18, name=und)
    s.line(x1, y1, x2, y2, color=color, width=width, alpha=alpha, dash=dash, arrow=arrow, name=name)
    return und, name


def add_route(s, x1: float, y1: float, x2: float, y2: float, color: str, name: str, *, width: float = 2.2,
              halo: bool = True, dash: str | None = None) -> list[str]:
    und, top = add_arrow(s, x1, y1, x2, y2, color, name, width=width, halo=halo, dash=dash, arrow=False)
    return [x for x in (und, top) if x]


def stagger(tl, targets, effect, *, after: bool = False, duration: int = 440, stagger_ms: int = 110,
            ease: str = "out", label: str | None = None, delay: int = 0, **kw) -> None:
    """Stagger a list of targets inside ONE block (after_prev(list) would chain separate blocks)."""
    targets = list(targets)
    if not targets:
        return
    if after:
        tl.after_prev(targets[0], effect, duration=duration, ease=ease, delay=delay, label=label, **kw)
        for i, t in enumerate(targets[1:], 1):
            tl.with_prev(t, effect, duration=duration, ease=ease, delay=delay + i * stagger_ms, **kw)
    else:
        for i, t in enumerate(targets):
            tl.with_prev(t, effect, duration=duration, ease=ease, delay=delay + i * stagger_ms,
                         label=label if i == 0 else None, **kw)


def wipe_route(tl, names: list[str], direction: str = "right", *, after: bool = True, duration: int = 380,
               delay: int = 0, label: str | None = None, ease: str = "out") -> None:
    if after:
        tl.after_prev(names[0], "wipe", direction=direction, duration=duration, delay=delay, ease=ease, label=label)
        for n in names[1:]:
            tl.with_prev(n, "wipe", direction=direction, duration=duration, delay=delay, ease=ease)
    else:
        for i, n in enumerate(names):
            tl.with_prev(n, "wipe", direction=direction, duration=duration, delay=delay, ease=ease,
                         label=label if i == 0 else None)


def credits_note(*slugs: str) -> str:
    lines = ["Image credits (Wikimedia Commons):"]
    for slug in slugs:
        c = NA.CREDITS[slug]
        extra = f" ({c['license_url']})" if c.get("license_url") else ""
        lines.append(f"- {c['title']} — {c['author']}, {c['year']} — {c['license']}{extra} — {c['page']} (cropped, colour-graded and framed for this deck)")
    return "\n".join(lines)


def pt(x: float, y: float, px: float, py: float, pw: float, ph: float) -> tuple[float, float]:
    return (px + x * pw, py + y * ph)


# ===========================================================================
# SLIDE 1 — HERO
# ===========================================================================
def slide_hero(deck: Deck) -> None:
    s = deck.add_slide()
    s.video(MOTION / "hero_aura.mp4", 0, 0, SW, SH, autoplay=True, loop=True, volume=0.0, name="bg_video")
    # filmic double frame
    s.rect(0.22, 0.22, 12.8934, 7.06, fill=None, line=GOLD, line_width=0.9, line_alpha=0.32, radius=0.04, name="frame_a")
    s.rect(0.32, 0.32, 12.6934, 6.86, fill=None, line=GOLD2, line_width=0.6, line_alpha=0.15, radius=0.04, name="frame_b")
    # imperial halo behind portrait
    s.ellipse(8.28, -0.02, 6.55, 6.55, fill=None, line=GOLD, line_width=1.1, line_alpha=0.22, name="halo_outer")
    s.ellipse(8.88, 0.58, 5.35, 5.35, fill=None, line=GOLD2, line_width=0.9, line_alpha=0.22, name="halo_inner",
              glow={"radius": 10, "color": GOLD, "alpha": 0.30})
    s.ellipse(11.67, 0.53, 0.12, 0.12, fill=GOLD2, name="orb1", glow={"radius": 12, "color": GOLD, "alpha": 0.85})
    s.ellipse(8.50, 2.93, 0.10, 0.10, fill=CRIM, name="orb2", glow={"radius": 10, "color": CRIM, "alpha": 0.85})
    # hero portrait
    add_art(s, "hero_study", 9.12, 0.82, 3.55, "art_hero")
    s.text("DAVID  ·  THE EMPEROR IN HIS STUDY  ·  1812", 8.95, 6.47, 3.72, 0.24, size=8.0, font=TH.font_mono,
           color=MUTED, align="center", char_spacing=0.9, name="plaque")
    # left column
    kicker(s, "A CINEMATIC HISTORY  ·  IN 18 SLIDES", GOLD, x=0.95, y=0.68, w=6.2)
    s.text("1769 — 1821", 6.15, 0.72, 1.98, 0.28, size=9.8, bold=True, font=TH.font_mono, color=GOLD2, align="right",
           char_spacing=1.6, name="era")
    s.text("NAPOLÉON", 0.84, 0.96, 7.65, 1.48, size=84, bold=True, font=TH.font_display, color=TEXT,
           char_spacing=1.6, name="title")
    s.text("THE MAN WHO REDREW EUROPE", 0.93, 2.34, 7.55, 0.50, size=24.5, bold=True, font=TH.font_display,
           color=GOLD2, char_spacing=1.9, name="title2")
    s.rect(0.95, 2.94, 1.55, 0.055, fill=GOLD, radius=0.0275, name="title_rule",
           glow={"radius": 8, "color": GOLD, "alpha": 0.6})
    s.text("From an artillery officer on a rebellious island to master of a continent — and prisoner of an Atlantic rock. "
           "Eighteen slides trace the battles, bets and laws that built the Napoleonic age.",
           0.95, 3.12, 5.95, 0.98, size=15.6, color=MUTED, line_spacing=1.22, name="lead")
    # chips
    chips = [("18 SLIDES", 0.96, 1.55), ("20+ BATTLES", 2.63, 1.82), ("3 ACTS", 4.57, 1.42)]
    for i, (txt, x, w) in enumerate(chips):
        s.pill(x, 4.24, w, 0.46, fill=BG0, alpha=0.58, line=GOLD if i != 2 else GOLD2, line_alpha=0.55,
               line_width=0.8, text=txt, size=9.6, bold=True, font=TH.font_mono, color=TEXT,
               margins=(0.04, 0.0, 0.04, 0.0), name=f"chip{i+1}")
    # three acts
    acts = [("I  ·  THE RISE", "1769–1805  ·  Toulon to Austerlitz", GOLD),
            ("II  ·  ZENITH & STRAIN", "1806–1811  ·  Berlin to Moscow's shadow", GOLD2),
            ("III  ·  THE FALL", "1812–1821  ·  Berezina to Saint Helena", CRIM)]
    for i, (lab, sub, col) in enumerate(acts):
        x = 0.96 + i * 2.47
        s.rect(x, 5.10, 2.22, 0.045, fill=col, radius=0.0225, name=f"act_line{i+1}",
               glow={"radius": 5, "color": col, "alpha": 0.5})
        s.text(lab, x, 5.20, 2.24, 0.24, size=9.2, bold=True, font=TH.font_mono, color=col, char_spacing=1.1, name=f"act_lab{i+1}")
        s.text(sub, x, 5.46, 2.28, 0.24, size=8.8, color=MUTED, name=f"act_sub{i+1}")
    # bespoke footer (left block only)
    s.line(0.96, 6.80, 8.22, 6.80, color=TEXT, width=0.8, alpha=0.16, name="hero_rule")
    s.text("KINETIDECK CINEMATIC SERIES  ·  VOL. II", 0.96, 6.86, 5.4, 0.25, size=9.2, font=TH.font_mono,
           color=MUTED, char_spacing=1.2, name="hero_foot")
    s.text("01 / 18", 7.12, 6.86, 1.10, 0.25, size=9.2, bold=True, font=TH.font_mono, color=GOLD, align="right",
           char_spacing=1.0, name="hero_page")

    tl = s.animate(auto=True)
    tl.click("frame_a", "fade", duration=500, label="frame")
    tl.with_prev("frame_b", "fade", duration=500, delay=120)
    tl.with_prev("kicker_bar", "wipe", direction="right", duration=380, delay=160, ease="out", label="kicker")
    tl.with_prev("kicker", "fade", duration=300, delay=220)
    tl.with_prev("era", "fade", duration=300, delay=300)
    tl.after_prev("title", "wipe", direction="up", duration=900, ease="out", label="title")
    tl.with_prev("halo_outer", "zoom", duration=950, ease="out")
    tl.with_prev("halo_inner", "zoom", duration=850, delay=90, ease="out")
    tl.with_prev("orb1", "zoom", duration=260, delay=160)
    tl.with_prev("orb2", "zoom", duration=260, delay=240)
    tl.with_prev("art_hero", "zoom", duration=1150, delay=60, ease="out", label="portrait")
    tl.after_prev("title2", "wipe", direction="right", duration=680, ease="out", label="title2")
    tl.with_prev("title_rule", "wipe", direction="right", duration=520, delay=80, ease="out")
    tl.with_prev("lead", "fade", duration=520, delay=160)
    tl.with_prev("plaque", "fade", duration=360, delay=240)
    tl.after_prev("art_hero", "path", dy=-0.012, duration=1100, ease="inout")
    tl.with_prev(["chip1", "chip2", "chip3"], "fly", direction="bottom", duration=420, stagger=95, ease="out", label="chips")
    tl.with_prev("hero_rule", "wipe", direction="right", duration=520, delay=240)
    tl.with_prev("hero_foot", "fade", duration=280, delay=300)
    tl.with_prev("hero_page", "fade", duration=280, delay=340)
    for i in range(1, 4):
        tl.with_prev(f"act_line{i}", "wipe", direction="right", duration=360, delay=300 + i * 110)
        tl.with_prev(f"act_lab{i}", "fade", duration=260, delay=360 + i * 110)
        tl.with_prev(f"act_sub{i}", "fade", duration=260, delay=420 + i * 110)
    stagger(tl, ["orb1", "orb2"], "pulse", after=True, duration=240, stagger_ms=140, repeat=1.0, label="spark")

    t_title = tl.cue_time("title")
    cues = [
        SoundCue("riser", 0, gain=0.26, params={"dur": max(0.9, t_title / 1000.0 + 0.9), "f0": 120, "f1": 820}),
        SoundCue("impact", max(0.0, t_title - 10), gain=0.55, params={"dur": 0.75}),
        SoundCue("whoosh", tick(tl, "title2", -70), gain=0.30, params={"dur": 0.5, "f0": 220, "f1": 1700}),
        SoundCue("chime", tick(tl, "portrait", 520), gain=0.34, params={"freq": 523.25, "dur": 1.4}),
        SoundCue("sparkle", tick(tl, "chips", -30), gain=0.26, params={"dur": 0.9, "seed": 3}),
        *[SoundCue("pop", tick(tl, "chips", 30 + i * 115), gain=0.36, params={"freq": 360 + i * 95}) for i in range(3)],
        SoundCue("chime", tick(tl, "kicker", 2900), gain=0.26, params={"freq": 783.99, "dur": 1.2}),
        SoundCue("bass_drop", tick(tl, "spark", -20), gain=0.22, params={"dur": 1.0, "f0": 96, "f1": 52}),
    ]
    hold = 1650
    slide_sound(s, tl, cues, "n01_hero", 65.41, hold, pad_gain=0.12, pad_chord=(1.0, 1.5, 2.0, 2.5, 3.0))
    s.transition("fade", duration_ms=650, advance_after=hold)
    s.notes("HERO — NAPOLÉON: THE MAN WHO REDREW EUROPE. "
            "Opening atmosphere is a frame-rendered looping MP4 (hero_aura.mp4): rotating gold rays, breathing glow and drifting embers. "
            "Native animations reveal the title, halo, portrait, chips and act lines; sound cues are read from timeline labels.\n\n"
            + credits_note("study"))


# ===========================================================================
# SLIDE 2 — PROLOGUE: CORSICA TO COMMAND (1769–1795)
# ===========================================================================
def slide_prologue(deck: Deck) -> None:
    s = deck.add_slide()
    add_bg(s, "prologue")
    kicker(s, "ACT I  ·  THE RISE  /  1769–1795")
    s.text("An island boy.", 0.82, 0.82, 6.0, 0.70, size=40, bold=True, font=TH.font_display, color=TEXT, name="head1")
    s.text("A revolution's sword.", 0.82, 1.40, 6.2, 0.70, size=40, bold=True, font=TH.font_display, color=GOLD2, name="head2")
    s.text("Born in Ajaccio fifteen months after France bought Corsica, Bonaparte was a poor noble with a foreign accent "
           "and a gift for artillery. The Revolution gave him the stage he had been waiting for.",
           0.86, 2.22, 5.82, 0.76, size=13.2, color=MUTED, line_spacing=1.18, name="lead")
    # vertical timeline
    steps = [
        ("1769", "AJACCIO", "Born 15 August; Corsica had become French the year before.", GOLD),
        ("1785", "ARTILLERY", "Commissioned second lieutenant at 16; siegecraft becomes his craft.", GOLD),
        ("1793", "TOULON", "His plan breaks the siege; promoted brigadier general at 24.", GOLD2),
        ("1795", "VENDÉMIAIRE", "Grapeshot clears the Paris streets; a division and the Army of Italy follow.", CRIM),
    ]
    sx, sy0, sy1 = 1.12, 3.32, 6.22
    s.line(sx, sy0 - 0.08, sx, sy1 + 0.02, color=GOLD, width=1.2, alpha=0.38, name="tl_rail")
    for i, (yr, title, desc, col) in enumerate(steps):
        y = 3.30 + i * 0.76
        s.ellipse(sx - 0.105, y + 0.02, 0.21, 0.21, fill=BG0, line=col, line_width=1.4, name=f"node{i+1}",
                  glow={"radius": 6, "color": col, "alpha": 0.5})
        s.ellipse(sx - 0.042, y + 0.083, 0.084, 0.084, fill=col, name=f"nodec{i+1}")
        s.text(yr, 1.36, y - 0.07, 0.86, 0.28, size=15.5, bold=True, font=TH.font_display, color=col, name=f"yr{i+1}")
        s.text(title, 2.22, y - 0.015, 1.65, 0.24, size=9.6, bold=True, font=TH.font_mono, color=TEXT, char_spacing=1.3, name=f"ttl{i+1}")
        s.text(desc, 2.22, y + 0.215, 4.15, 0.42, size=10.6, color=MUTED, line_spacing=1.08, name=f"desc{i+1}")
        if i < 3:
            s.line(1.36, y + 0.63, 5.95, y + 0.63, color=TEXT, width=0.6, alpha=0.10, name=f"tl_sep{i+1}")
    # artwork cards
    th_ = add_art(s, "toulon", 8.05, 0.92, 4.45, "art_toulon")
    ca = add_art(s, "alps", 7.02, 3.92, 2.05, "art_alps")
    pill(s, "TOULON  ·  1793", 8.28, 1.12, 1.62, 0.27, GOLD, "cap_toulon", size=8.0, color=GOLD2)
    pill(s, "BONAPARTE  ·  1801", 7.15, 6.10, 1.78, 0.27, GOLD, "cap_alps", size=8.0, color=GOLD2)
    s.text("A 24-year-old artillery officer turns a siege into a national name — and a portrait into a legend.",
           6.62, 6.66, 5.86, 0.24, size=9.2, italic=True, font=TH.font_display, color=MUTED, align="right", name="art_note")
    footer(s, "FROM AJACCIO TO THE ARMY OF ITALY  ·  1769–1796", "02", GOLD)

    tl = s.animate(auto=True)
    kin(tl)
    tl.after_prev("head1", "wipe", direction="up", duration=600, ease="out", label="head1")
    tl.with_prev("head2", "wipe", direction="up", duration=600, delay=110, ease="out", label="head2")
    tl.with_prev("lead", "fade", duration=460, delay=230)
    tl.after_prev("art_toulon", "zoom", duration=850, ease="out", label="art1")
    tl.with_prev("cap_toulon", "fade", duration=300, delay=320)
    tl.after_prev("art_toulon", "path", dx=-0.006, dy=-0.008, duration=900, ease="inout")
    tl.with_prev("art_alps", "fly", direction="left", duration=620, ease="out", label="art2")
    tl.with_prev("cap_alps", "fade", duration=300, delay=430)
    tl.with_prev("tl_rail", "wipe", direction="down", duration=900, ease="out", label="rail")
    for i in range(4):
        tl.after_prev(f"node{i+1}", "zoom", duration=260, ease="out", label=f"node{i+1}")
        tl.with_prev(f"nodec{i+1}", "zoom", duration=200, delay=50)
        tl.with_prev(f"yr{i+1}", "wipe", direction="right", duration=280, delay=40, ease="out")
        tl.with_prev(f"ttl{i+1}", "fade", duration=220, delay=90)
        tl.with_prev(f"desc{i+1}", "fade", duration=280, delay=150)
        if i < 3:
            tl.with_prev(f"tl_sep{i+1}", "wipe", direction="right", duration=360, delay=120)
    tl.after_prev("art_note", "fade", duration=360, label="note")
    foot_in(tl)

    cues = [
        SoundCue("whoosh", tick(tl, "head1", -50), gain=0.24, params={"dur": 0.42}),
        SoundCue("impact", tick(tl, "head1", -10), gain=0.38, params={"dur": 0.55}),
        SoundCue("whoosh", tick(tl, "art1", -60), gain=0.28, params={"dur": 0.5, "f0": 180, "f1": 1500}),
        SoundCue("sparkle", tick(tl, "art1", 380), gain=0.24, params={"dur": 0.8, "seed": 5}),
        SoundCue("whoosh", tick(tl, "art2", -40), gain=0.24, params={"dur": 0.4, "f0": 240, "f1": 1400, "seed": 8}),
        SoundCue("riser", tick(tl, "rail", -300), gain=0.18, params={"dur": 0.9, "f0": 150, "f1": 700}),
        *[SoundCue("pop", tick(tl, f"node{i+1}", 20), gain=0.30, params={"freq": 392 + i * 62}) for i in range(4)],
        SoundCue("chime", tick(tl, "art1", 420), gain=0.28, params={"freq": 587.33, "dur": 1.3}),
        SoundCue("chime", tick(tl, "note", 40), gain=0.26, params={"freq": 739.99, "dur": 1.3}),
    ]
    hold = 1500
    slide_sound(s, tl, cues, "n02_prologue", 73.42, hold, pad_gain=0.115)
    s.transition("fade", duration_ms=500, advance_after=hold)
    s.notes("PROLOGUE — 1769–1795. Napoleon born 15 Aug 1769 in Ajaccio; France had acquired Corsica in 1768. "
            "Commissioned second lieutenant (artillery) 1785. Siege of Toulon Aug–Dec 1793: his plan for capturing the harbour forts helped force the Allied evacuation; "
            "promoted brigadier general Dec 1793 (age 24). 13 Vendémiaire (5 Oct 1795): artillery clears the Paris insurrection; promoted general of division, soon commander of the Army of Italy.\n\n"
            + credits_note("toulon", "alps"))


# ===========================================================================
# SLIDE 3 — ITALY 1796–97
# ===========================================================================
def slide_italy(deck: Deck) -> None:
    s = deck.add_slide()
    add_bg(s, "italy")
    kicker(s, "ACT I  ·  THE RISE  /  1796–1797")
    s.text("Italy, 1796.", 0.82, 0.78, 4.9, 0.80, size=46, bold=True, font=TH.font_display, color=TEXT, name="head1")
    s.text("A starving army becomes a legend.", 0.85, 1.48, 5.5, 0.42, size=20.5, italic=True, font=TH.font_display, color=GOLD2, name="head2")
    s.text("Given a demoralised army and no supply train, Bonaparte turned speed, hunger and audacity into a new way of war. "
           "The victories in Italy made him a political force.",
           0.86, 2.02, 5.12, 0.82, size=13.8, color=MUTED, line_spacing=1.20, name="lead")
    battles = [
        ("01", "LODI", "10 MAY 1796", "A storm across a narrow bridge — and a legend is born."),
        ("02", "ARCOLE", "15–17 NOV 1796", "Three days of bridge fighting; Bonaparte seizes the initiative."),
        ("03", "RIVOLI", "14–17 JAN 1797", "The Austrian relief army breaks in the snow; Mantua surrenders."),
    ]
    for i, (num, name, date, desc) in enumerate(battles):
        y = 2.96 + i * 0.74
        s.text(num, 0.84, y - 0.04, 0.55, 0.36, size=19, bold=True, font=TH.font_display, color=GOLD, name=f"bnum{i+1}")
        s.text(name, 1.42, y - 0.02, 2.2, 0.34, size=20, bold=True, font=TH.font_display, color=TEXT, name=f"bname{i+1}")
        s.text(date, 3.58, y + 0.04, 2.35, 0.22, size=9.0, bold=True, font=TH.font_mono, color=GOLD2, align="right",
               char_spacing=1.3, name=f"bdate{i+1}")
        s.text(desc, 1.42, y + 0.31, 4.50, 0.32, size=10.8, color=MUTED, name=f"bdesc{i+1}")
        if i < 2:
            s.line(1.42, y + 0.66, 5.93, y + 0.66, color=TEXT, width=0.6, alpha=0.10, name=f"bsep{i+1}")
    # Campo Formio result panel
    s.rect(0.85, 5.24, 5.12, 0.98, fill=SURF, alpha=0.92, line=GOLD, line_alpha=0.45, line_width=0.8, radius=0.18,
           gradient=[(0.0, "#1A1710"), (1.0, "#0B1118")], name="result_card")
    s.rect(0.85, 5.24, 0.075, 0.98, fill=GOLD, radius=0.0375, name="result_strip")
    s.text("CAMPO FORMIO  ·  17 OCT 1797", 1.10, 5.38, 4.65, 0.25, size=9.5, bold=True, font=TH.font_mono, color=GOLD2,
           char_spacing=1.5, name="result_date")
    s.text("Austria cedes the Austrian Netherlands and Lombardy, recognizes the Cisalpine Republic — and Bonaparte "
           "returns to Paris as a kingmaker.", 1.10, 5.66, 4.62, 0.46, size=10.6, color=TEXT, line_spacing=1.10, name="result_text")
    # map panel
    MX, MY, MW, MH = 6.30, 1.02, 6.20, 4.65
    s.image(MAPS / "map_italy.png", MX, MY, MW, MH, name="map",
            shadow={"blur": 24, "dist": 10, "dir": 90, "alpha": 0.42, "color": "#000000"})
    # art card overlapping the map lower right
    add_art(s, "arcole", 8.96, 4.30, 3.34, "art_arcole")
    pill(s, "ARCOLE  ·  HORACE VERNET", 9.14, 6.06, 2.20, 0.27, GOLD, "cap_arcole", size=7.8, color=GOLD2)

    # native campaign route overlay
    def MP(key: str) -> tuple[float, float]:
        x, y = ITALY_NODES[key]
        return MX + x * MW, MY + y * MH

    route_pairs = [add_route(s, *MP(a), *MP(b), GOLD2, f"rt{i+1}", width=2.1, halo=True) for i, (a, b) in enumerate(zip(ITALY_ROUTE_MAIN, ITALY_ROUTE_MAIN[1:]))]
    branch_pairs = [add_route(s, *MP(a), *MP(b), GOLD, f"br{i+1}", width=1.8, halo=True) for i, (a, b) in enumerate(zip(ITALY_ROUTE_BRANCH, ITALY_ROUTE_BRANCH[1:]))]
    # route endpoint rings
    gx, gy = MP("genoa")
    ex, ey = MP("campo")
    s.ellipse(gx - 0.12, gy - 0.12, 0.24, 0.24, fill=BG0, line=GOLD2, line_width=1.2, name="route_start")
    s.ellipse(gx - 0.045, gy - 0.045, 0.09, 0.09, fill=GOLD2, name="route_start_c")
    s.ellipse(ex - 0.14, ey - 0.14, 0.28, 0.28, fill=BG0, line=GOLD2, line_width=1.4, name="route_end",
              glow={"radius": 8, "color": GOLD2, "alpha": 0.55})
    s.ellipse(ex - 0.055, ey - 0.055, 0.11, 0.11, fill=GOLD2, name="route_end_c")
    # battle markers (numbered to match the 01/02/03 list on the left)
    bnames = []
    for key, num in (("lodi", "1"), ("arcole", "2"), ("rivoli", "3")):
        bx, by = MP(key)
        s.ellipse(bx - 0.135, by - 0.135, 0.27, 0.27, fill=BG0, line=GOLD2, line_width=1.4, text=num, size=10.0, bold=True,
                  font=TH.font_mono, color=GOLD2, glow={"radius": 8, "color": GOLD2, "alpha": 0.55}, name=f"bm_{key}")
        bnames.append(f"bm_{key}")
    # travelling dispatch spark
    _pts = [MP(k) for k in ITALY_ROUTE_MAIN]
    pts0 = _pts[0]
    path_main = path_polyline([((px - pts0[0]) / SW, (py - pts0[1]) / SH) for (px, py) in _pts])
    MXa, MYa = pts0
    s.ellipse(MXa - 0.07, MYa - 0.07, 0.14, 0.14, fill=GOLD2, name="spark_main",
              glow={"radius": 12, "color": GOLD2, "alpha": 0.9})
    footer(s, "ITALIAN CAMPAIGN  ·  1796–1797  ·  LOMBARDY & VENETO", "03", GOLD)

    tl = s.animate(auto=True)
    kin(tl)
    tl.after_prev("head1", "wipe", direction="up", duration=560, ease="out", label="head1")
    tl.with_prev("head2", "wipe", direction="right", duration=540, delay=100, ease="out", label="head2")
    tl.with_prev("lead", "fade", duration=420, delay=200)
    tl.after_prev("map", "fade", duration=560, ease="out", label="map")
    tl.with_prev("route_start", "zoom", duration=220, delay=260)
    tl.with_prev("route_start_c", "zoom", duration=180, delay=300)
    all_routes = [n for pair in (route_pairs + branch_pairs) for n in pair]
    tl.with_prev(all_routes, "wipe", direction="right", duration=300, stagger=65, delay=220, ease="out", label="route")
    tl.with_prev("spark_main", "zoom", duration=180, delay=180, ease="out")
    tl.with_prev("spark_main", "path", path=path_main, duration=1480, delay=180, ease="inout", label="spark")
    tl.with_prev("route_end", "zoom", duration=240, delay=1480, ease="out")
    tl.with_prev("route_end_c", "zoom", duration=180, delay=1540, ease="out")
    stagger(tl, ["bm_lodi", "bm_arcole", "bm_rivoli"], "zoom", after=True, duration=240, stagger_ms=140, label="bmb")
    for i in range(3):
        tl.after_prev(f"bnum{i+1}", "zoom", duration=220, ease="out", label=f"b{i+1}")
        tl.with_prev(f"bname{i+1}", "wipe", direction="right", duration=340, delay=20, ease="out")
        tl.with_prev(f"bdate{i+1}", "fade", duration=240, delay=80)
        tl.with_prev(f"bdesc{i+1}", "fade", duration=260, delay=120)
        if i < 2:
            tl.with_prev(f"bsep{i+1}", "wipe", direction="right", duration=280, delay=100)
    tl.after_prev("result_card", "fly", direction="bottom", duration=460, ease="out", label="result")
    tl.with_prev("result_strip", "wipe", direction="down", duration=320, delay=100)
    tl.with_prev("result_date", "fade", duration=240, delay=130)
    tl.with_prev("result_text", "fade", duration=300, delay=180)
    tl.after_prev("art_arcole", "fly", direction="bottom", duration=560, ease="out", label="art")
    tl.with_prev("cap_arcole", "fade", duration=260, delay=320, label="cap_arcole")
    foot_in(tl)

    cues = [
        SoundCue("arp", 0.10, gain=0.16, params={"notes": [146.83, 174.61, 220.0, 293.66, 349.23, 440.0], "step_ms": 250, "note_ms": 240}),
        SoundCue("whoosh", tick(tl, "head2", -60), gain=0.22, params={"dur": 0.4}),
        SoundCue("impact", tick(tl, "head1", -10), gain=0.38, params={"dur": 0.55}),
        SoundCue("whoosh", tick(tl, "map", -60), gain=0.30, params={"dur": 0.55, "f0": 160, "f1": 1400}),
        SoundCue("whoosh", tick(tl, "route", -30), gain=0.22, params={"dur": 0.38, "f0": 260, "f1": 1700, "seed": 3}),
        SoundCue("ping", tick(tl, "route", 360), gain=0.22, params={"freq": 1174.7}),
        SoundCue("ping", tick(tl, "spark", 1500), gain=0.24, params={"freq": 1318.5}),
        *[SoundCue("pop", tick(tl, "bmb", 30 + i * 130), gain=0.34, params={"freq": 360 + i * 80}) for i in range(3)],
        *[SoundCue("thud", tick(tl, f"b{i+1}", 40), gain=0.28, params={"dur": 0.30, "freq": 74 + i * 4}) for i in range(3)],
        SoundCue("impact", tick(tl, "result", -10), gain=0.44, params={"dur": 0.6}),
        SoundCue("chime", tick(tl, "result", 180), gain=0.30, params={"freq": 659.25, "dur": 1.3}),
        SoundCue("whoosh", tick(tl, "art", -60), gain=0.24, params={"dur": 0.42, "f0": 220, "f1": 1400}),
        SoundCue("sparkle", tick(tl, "cap_arcole", 0), gain=0.20, params={"dur": 0.8, "seed": 8}),
    ]
    hold = 1500
    slide_sound(s, tl, cues, "n03_italy", 82.41, hold, pad_gain=0.105)
    s.transition("fade", duration_ms=500, advance_after=hold)
    s.notes("ITALY 1796–97. Army of Italy opened the campaign from the Ligurian coast in April 1796: Montenotte, Millesimo, Dego, Ceva, Mondovì, Lodi (10 May), entered Milan (15 May). "
            "Arcole 15–17 Nov 1796; Rivoli 14–17 Jan 1797; Mantua fell 2 Feb 1797; advance into Styria, preliminaries of Leoben Apr 1797; Treaty of Campo Formio 17–18 Oct 1797: Austria ceded the Austrian Netherlands and recognised the Cisalpine Republic, compensated with Venice.\n\n"
            "Map is an original schematic, not to scale.\n\n" + credits_note("arcole"))


# ===========================================================================
# SLIDE 4 — EGYPT 1798–99
# ===========================================================================
def slide_egypt(deck: Deck) -> None:
    s = deck.add_slide()
    add_bg(s, "egypt")
    # painted full-height Nile panel, fading into the page on its left edge
    s.image(ASSETS / "panel_nile.jpg", 6.58, 0.0, 6.7534, 7.5, name="nile_panel")
    s.rect(6.54, 0.42, 0.04, 6.66, fill=GOLD, alpha=0.55, radius=0.02, name="seam",
           glow={"radius": 6, "color": GOLD, "alpha": 0.35})
    s.text("THE BATTLE OF THE NILE  ·  GEORGE ARNALD, 1825–27", 8.85, 7.13, 4.0, 0.22, size=8.0,
           font=TH.font_mono, color=MUTED, align="right", char_spacing=0.9, name="cap_nile")
    # framed Pyramids card overlapping the seam
    add_art(s, "pyramids", 4.18, 4.30, 3.72, "art_pyramids")
    pill(s, "THE PYRAMIDS  ·  1798", 4.36, 6.43, 2.15, 0.27, GOLD, "cap_pyramids", size=7.9, color=GOLD2)
    # left copy
    kicker(s, "ACT I  ·  THE RISE  /  1798–1799")
    s.text("Egypt, 1798.", 0.82, 0.78, 5.2, 0.80, size=46, bold=True, font=TH.font_display, color=TEXT, name="head1")
    s.text("The dream beside the Nile.", 0.85, 1.48, 5.35, 0.42, size=23.5, italic=True, font=TH.font_display,
           color=GOLD2, name="head2")
    s.text("Bonaparte invades Ottoman Egypt with an army and a corps of scholars. He wins the desert — then Nelson "
           "destroys the fleet at Aboukir Bay, stranding the expedition in a hostile land.",
           0.86, 2.02, 5.28, 0.82, size=13.5, color=MUTED, line_spacing=1.20, name="lead")
    cards = [
        ("THE PYRAMIDS", "21 JUL 1798", "French infantry squares shatter Mamluk cavalry; Cairo falls within days.", GOLD),
        ("THE NILE", "1–2 AUG 1798", "Nelson annihilates the French fleet at Aboukir Bay. The army is cut off from France.", CRIM),
    ]
    for i, (title, date, body, col) in enumerate(cards):
        x = 0.85 + i * 2.72
        s.rect(x, 2.88, 2.55, 1.38, fill=SURF, alpha=0.94, line=col, line_alpha=0.50, line_width=0.8, radius=0.16,
               gradient=[(0.0, mix(SURF, col, 0.12)), (1.0, "#0A1119")], name=f"bcard{i+1}",
               shadow={"blur": 16, "dist": 6, "dir": 90, "alpha": 0.35, "color": "#000000"})
        s.rect(x + 0.18, 3.03, 0.42, 0.05, fill=col, radius=0.025, name=f"bbar{i+1}")
        s.text(date, x + 0.18, 3.12, 2.15, 0.22, size=8.4, bold=True, font=TH.font_mono, color=GOLD2 if col == GOLD else "#F0A39C",
               char_spacing=1.3, name=f"bdate{i+1}")
        s.text(title, x + 0.18, 3.34, 2.18, 0.32, size=16.5, bold=True, font=TH.font_display, color=TEXT, name=f"btitle{i+1}")
        s.text(body, x + 0.18, 3.66, 2.20, 0.52, size=9.8, color=MUTED, line_spacing=1.08, name=f"bbody{i+1}")
    # afterglow list
    s.text("AFTERGLOW", 0.86, 4.50, 2.8, 0.24, size=9.2, bold=True, font=TH.font_mono, color=GOLD, char_spacing=1.8, name="leg_head")
    leg = [
        ("Institut d'Égypte — scholars catalogue antiquities, maps, flora and engineering."),
        ("Rosetta Stone found, July 1799 — the key to hieroglyphs."),
        ("Bonaparte slips home in October 1799, leaving his army behind."),
    ]
    for i, txt in enumerate(leg):
        y = 4.82 + i * 0.48
        s.ellipse(0.88, y + 0.06, 0.09, 0.09, fill=GOLD, name=f"leg_dot{i+1}", glow={"radius": 5, "color": GOLD, "alpha": 0.6})
        s.text(txt, 1.08, y, 2.86, 0.42, size=9.9, color=TEXT if i == 2 else MUTED, line_spacing=1.06, name=f"leg_txt{i+1}")
    # compact left footer (panel occupies the right)
    s.line(0.85, 6.94, 4.00, 6.94, color=TEXT, width=0.8, alpha=0.15, name="foot_rule")
    s.text("EGYPT  ·  1798–1799", 0.85, 7.06, 2.3, 0.25, size=9.2, font=TH.font_mono, color=MUTED, char_spacing=1.1, name="foot_left")
    s.text("04", 3.42, 7.06, 0.56, 0.25, size=9.2, bold=True, font=TH.font_mono, color=GOLD, align="right", name="foot_page")

    tl = s.animate(auto=True)
    kin(tl)
    tl.after_prev("head1", "wipe", direction="up", duration=560, ease="out", label="head1")
    tl.with_prev("head2", "wipe", direction="right", duration=540, delay=100, ease="out", label="head2")
    tl.with_prev("lead", "fade", duration=420, delay=220)
    tl.after_prev("nile_panel", "wipe", direction="left", duration=820, ease="inout", label="nile")
    tl.with_prev("nile_panel", "path", dx=-0.006, duration=1100, ease="inout")
    tl.with_prev("seam", "wipe", direction="down", duration=650, delay=180, ease="out")
    tl.with_prev("cap_nile", "fade", duration=300, delay=520)
    tl.after_prev("art_pyramids", "fly", direction="bottom", duration=620, ease="out", label="pyr")
    tl.with_prev("art_pyramids", "path", dy=-0.008, duration=1100, ease="inout")
    tl.with_prev("cap_pyramids", "fade", duration=280, delay=400)
    stagger(tl, ["bcard1", "bcard2"], "fly", after=True, direction="bottom", duration=460, stagger_ms=130, label="cards")
    tl.with_prev("bbar1", "wipe", direction="right", duration=240, delay=90)
    tl.with_prev("bdate1", "fade", duration=220, delay=120)
    tl.with_prev("btitle1", "fade", duration=260, delay=150)
    tl.with_prev("bbody1", "fade", duration=280, delay=190)
    tl.with_prev("bbar2", "wipe", direction="right", duration=240, delay=220)
    tl.with_prev("bdate2", "fade", duration=220, delay=250)
    tl.with_prev("btitle2", "fade", duration=260, delay=280)
    tl.with_prev("bbody2", "fade", duration=280, delay=320)
    tl.after_prev("leg_head", "fade", duration=300, label="legs")
    for i in range(3):
        tl.after_prev(f"leg_dot{i+1}", "zoom", duration=200, ease="out", label=f"leg{i+1}")
        tl.with_prev(f"leg_txt{i+1}", "wipe", direction="right", duration=300, delay=30, ease="out")
    foot_in(tl)

    cues = [
        SoundCue("riser", 0, gain=0.22, params={"dur": 1.05, "f0": 110, "f1": 640}),
        SoundCue("impact", tick(tl, "head1", -10), gain=0.46, params={"dur": 0.65}),
        SoundCue("whoosh", tick(tl, "head2", -70), gain=0.26, params={"dur": 0.45, "f0": 220, "f1": 1400}),
        SoundCue("whoosh", tick(tl, "nile", -60), gain=0.30, params={"dur": 0.6, "f0": 130, "f1": 1100}),
        SoundCue("sparkle", tick(tl, "pyr", -20), gain=0.26, params={"dur": 0.9, "seed": 6}),
        SoundCue("chime", tick(tl, "pyr", 250), gain=0.28, params={"freq": 659.25, "dur": 1.2}),
        SoundCue("pop", tick(tl, "cards", 30), gain=0.32, params={"freq": 360}),
        SoundCue("bass_drop", tick(tl, "cards", 260), gain=0.30, params={"dur": 1.0, "f0": 98, "f1": 49}),
        *[SoundCue("ping", tick(tl, f"leg{i+1}", 20), gain=0.22, params={"freq": 880 + i * 147}) for i in range(3)],
        SoundCue("chime", tick(tl, "legs", 120), gain=0.22, params={"freq": 987.77, "dur": 1.1}),
    ]
    hold = 1450
    slide_sound(s, tl, cues, "n04_egypt", 98.0, hold, pad_gain=0.11, pad_chord=(1.0, 1.5, 2.0, 2.5))
    s.transition("fade", duration_ms=500, advance_after=hold)
    s.notes("EGYPT 1798–99. Bonaparte lands at Alexandria July 1798; Battle of the Pyramids 21 July 1798 (French squares defeat Mamluk cavalry; Cairo occupied). "
            "Battle of the Nile / Aboukir Bay 1–2 Aug 1798: Nelson destroys the French fleet. Institut d'Égypte founded Aug 1798; Rosetta Stone found July 1799; Bonaparte returns to France Oct 1799.\n\n"
            + credits_note("pyramids", "nile"))


# ===========================================================================
# SLIDE 5 — 18 BRUMAIRE
# ===========================================================================
def slide_brumaire(deck: Deck) -> None:
    s = deck.add_slide()
    add_bg(s, "brumaire")
    kicker(s, "ACT I  ·  THE RISE  /  1799")
    # ghost year behind heading
    s.text("1799", 9.62, 0.42, 2.86, 1.25, size=82, bold=True, font=TH.font_display, color=mix(GOLD, BG0, 0.86),
           align="right", name="ghost")
    # left painting
    add_art(s, "brumaire", 0.82, 1.08, 3.95, "art_brumaire")
    s.text("LE GÉNÉRAL BONAPARTE AU CONSEIL DES CINQ-CENTS  ·  BOUCHOT, 1840", 0.86, 5.42, 3.86, 0.40,
           size=8.0, font=TH.font_mono, color=MUTED, line_spacing=1.12, name="caption")
    s.line(0.88, 5.98, 1.96, 5.98, color=GOLD, width=0.9, alpha=0.65, name="art_rule")
    s.text("A revolution ended not on a battlefield, but in a chamber — with a soldier in the room.",
           0.88, 6.10, 3.78, 0.62, size=14.4, italic=True, font=TH.font_display, color=GOLD2, line_spacing=1.08, name="art_quote")
    # right copy
    s.text("18 Brumaire.", 5.10, 0.78, 6.4, 0.80, size=45, bold=True, font=TH.font_display, color=TEXT, name="head1")
    s.text("The general enters politics.", 5.14, 1.48, 7.2, 0.44, size=24, italic=True, font=TH.font_display, color=GOLD2, name="head2")
    s.text("The Directory is paralysed and France's victories are slipping. Bonaparte returns from Egypt, joins Sieyès "
           "and — with grenadiers in the chamber — overthrows the government on 9–10 November 1799.",
           5.15, 2.02, 7.18, 0.70, size=13.2, color=MUTED, line_spacing=1.18, name="lead")
    cards = [
        ("1799", "FIRST CONSUL", "New constitution (Year VIII): Bonaparte holds executive power; Sieyès is sidelined.", STEEL, "I"),
        ("1802", "CONSUL FOR LIFE", "Plebiscite extends his rule; the Concordat (1801) heals the Church schism; Amiens (1802) makes peace with Britain.", GOLD, "II"),
        ("1804", "EMPEROR", "Civil Code promulgated; hereditary Empire proclaimed; Napoleon crowns himself on 2 December at Notre-Dame.", GOLD2, "III"),
    ]
    for i, (yr, title, body, col, rn) in enumerate(cards):
        x = 5.15 + i * 2.45
        s.rect(x, 3.02, 2.33, 1.72, fill=SURF, alpha=0.94, line=col, line_alpha=0.42, line_width=0.8, radius=0.18,
               gradient=[(0.0, mix(SURF, col, 0.10)), (1.0, "#0A1018")], name=f"card{i+1}",
               shadow={"blur": 18, "dist": 7, "dir": 90, "alpha": 0.38, "color": "#000000"})
        s.rect(x + 0.20, 3.20, 0.48, 0.055, fill=col, radius=0.0275, name=f"cbar{i+1}")
        s.text(rn, x + 1.72, 3.14, 0.42, 0.26, size=10.5, bold=True, font=TH.font_mono, color=col, align="right",
               char_spacing=1.0, name=f"croman{i+1}")
        s.text(yr, x + 0.20, 3.30, 1.60, 0.44, size=24, bold=True, font=TH.font_display, color=col, name=f"cyear{i+1}")
        s.text(title, x + 0.20, 3.76, 1.95, 0.24, size=9.4, bold=True, font=TH.font_mono, color=TEXT, char_spacing=1.2, name=f"ctitle{i+1}")
        s.text(body, x + 0.20, 4.04, 1.96, 0.64, size=9.4, color=MUTED, line_spacing=1.04, name=f"cbody{i+1}")
    s.text("“The Revolution is over. I am the Revolution.”", 5.15, 5.06, 7.2, 0.46, size=23.5, italic=True,
           font=TH.font_display, color=GOLD2, name="quote")
    s.text("— words traditionally attributed to Bonaparte after Brumaire", 5.16, 5.53, 6.0, 0.24, size=8.8,
           font=TH.font_mono, color=MUTED, char_spacing=0.9, name="attrib")
    s.text("18 Brumaire Year VIII = 9 November 1799: the Councils are pressured and dispersed; the Consulate is proclaimed "
           "the next day. The coup ended the Directory — and the Revolution's most radical phase.",
           5.16, 5.92, 7.10, 0.58, size=10.4, color=MUTED, line_spacing=1.14, name="note")
    footer(s, "18–19 BRUMAIRE, YEAR VIII  ·  9–10 NOVEMBER 1799", "05", GOLD)

    tl = s.animate(auto=True)
    kin(tl)
    tl.with_prev("ghost", "fade", duration=900, delay=80)
    tl.after_prev("head1", "wipe", direction="up", duration=560, ease="out", label="head1")
    tl.with_prev("head2", "wipe", direction="right", duration=540, delay=100, ease="out", label="head2")
    tl.with_prev("lead", "fade", duration=420, delay=220)
    tl.after_prev("art_brumaire", "fly", direction="left", duration=620, ease="out", label="art")
    tl.with_prev("art_brumaire", "path", dx=0.005, dy=-0.006, duration=1100, ease="inout")
    tl.with_prev("caption", "fade", duration=300, delay=420)
    tl.with_prev("art_rule", "wipe", direction="right", duration=360, delay=300)
    tl.with_prev("art_quote", "fade", duration=420, delay=380)
    stagger(tl, ["card1", "card2", "card3"], "fly", after=True, direction="bottom", duration=480, stagger_ms=140, label="cards")
    for i in range(3):
        d = i * 140
        tl.with_prev(f"cbar{i+1}", "wipe", direction="right", duration=240, delay=90 + d)
        tl.with_prev(f"croman{i+1}", "fade", duration=220, delay=110 + d)
        tl.with_prev(f"cyear{i+1}", "zoom", duration=280, delay=120 + d, ease="out")
        tl.with_prev(f"ctitle{i+1}", "fade", duration=240, delay=180 + d)
        tl.with_prev(f"cbody{i+1}", "fade", duration=300, delay=230 + d)
    tl.after_prev("quote", "wipe", direction="up", duration=560, ease="out", label="quote")
    tl.with_prev("attrib", "fade", duration=280, delay=260)
    tl.after_prev("note", "fade", duration=360, label="note")
    tl.after_prev("art_quote", "text_color", to=GOLD2, duration=500)
    foot_in(tl)

    cues = [
        SoundCue("whoosh", tick(tl, "head1", -60), gain=0.24, params={"dur": 0.42}),
        SoundCue("impact", tick(tl, "head1", -10), gain=0.42, params={"dur": 0.6}),
        SoundCue("whoosh", tick(tl, "art", -60), gain=0.28, params={"dur": 0.5, "f0": 170, "f1": 1300}),
        SoundCue("sparkle", tick(tl, "art", 420), gain=0.22, params={"dur": 0.8, "seed": 4}),
        *[SoundCue("pop", tick(tl, "cards", 30 + i * 140), gain=0.30, params={"freq": 340 + i * 70}) for i in range(3)],
        *[SoundCue("ping", tick(tl, "cards", 250 + i * 140), gain=0.20, params={"freq": 880 + i * 140}) for i in range(3)],
        SoundCue("riser", tick(tl, "quote", -250), gain=0.16, params={"dur": 0.55, "f0": 200, "f1": 800}),
        SoundCue("chime", tick(tl, "quote", 60), gain=0.30, params={"freq": 587.33, "dur": 1.3}),
        SoundCue("bass_drop", tick(tl, "note", 0), gain=0.18, params={"dur": 0.9, "f0": 88, "f1": 55}),
    ]
    hold = 1550
    slide_sound(s, tl, cues, "n05_brumaire", 87.31, hold, pad_gain=0.11)
    s.transition("fade", duration_ms=500, advance_after=hold)
    s.notes("18 BRUMAIRE (9–10 Nov 1799). Bonaparte returned from Egypt in Oct 1799, allied with Sieyès and others to overthrow the Directory. "
            "18 Brumaire Year VIII = 9 Nov 1799 (Council of Five Hundred disrupted at Saint-Cloud); 19 Brumaire = 10 Nov (troops disperse the deputies); Consulate proclaimed. "
            "Constitution of Year VIII (Dec 1799) made Bonaparte First Consul. Concordat 1801; Treaty of Amiens Mar 1802; Consulate for life Aug 1802; Civil Code Mar 1804; Empire proclaimed May 1804; coronation 2 Dec 1804. "
            "Quote 'The Revolution is over. I am the Revolution' is traditionally attributed but not securely documented.\n\n"
            + credits_note("brumaire"))


# ===========================================================================
# SLIDE 6 — MARENGO 1800
# ===========================================================================
def slide_marengo(deck: Deck) -> None:
    s = deck.add_slide()
    add_bg(s, "marengo")
    kicker(s, "ACT I  ·  THE RISE  /  14 JUNE 1800")
    s.text("Marengo.", 0.82, 0.78, 5.0, 0.80, size=46, bold=True, font=TH.font_display, color=GOLD2, name="head")
    s.text("Victory from the brink.", 0.85, 1.46, 5.25, 0.42, size=23.5, italic=True, font=TH.font_display, color=TEXT, name="msub")
    s.text("14 June 1800. Napoleon's Army of Reserve meets the Austrians near Alessandria — and for hours the battle seems lost.",
           0.86, 2.02, 4.78, 0.72, size=13.2, color=MUTED, line_spacing=1.18, name="lead")
    phases = [
        ("MORNING", "Austrian columns attack; the French are pushed back toward San Giuliano."),
        ("AFTERNOON", "Desaix's fresh corps arrives, Napoleon rallies the line, and the counter-attack breaks the Austrian columns."),
        ("EVENING", "Pursuit turns a narrow escape into a rout. Desaix is killed leading the charge."),
    ]
    for i, (tag, desc) in enumerate(phases):
        y = 3.14 + i * 0.66
        s.ellipse(1.78, y + 0.055, 0.10, 0.10, fill=GOLD if i < 2 else CRIM, name=f"pdot{i+1}",
                  glow={"radius": 5, "color": GOLD if i < 2 else CRIM, "alpha": 0.6})
        s.text(tag, 0.86, y, 0.95, 0.25, size=8.6, bold=True, font=TH.font_mono, color=GOLD2 if i < 2 else "#F0A39C",
               char_spacing=1.0, name=f"ptag{i+1}")
        s.text(desc, 1.98, y - 0.03, 3.62, 0.55, size=10.7, color=TEXT, line_spacing=1.10, name=f"pdesc{i+1}")
        if i < 2:
            s.line(1.98, y + 0.58, 5.55, y + 0.58, color=TEXT, width=0.6, alpha=0.10, name=f"psep{i+1}")
    s.line(1.83, 3.24, 1.83, 4.82, color=GOLD, width=0.8, alpha=0.28, name="p_rail")
    s.text("With Moreau's victory at Hohenlinden (3 Dec 1800), Marengo knocks Austria out of the war. Lunéville (Feb 1801) "
           "confirms French gains; Amiens (Mar 1802) brings peace with Britain — and the Consulate's prestige peaks.",
           0.86, 5.32, 4.74, 0.72, size=10.0, color=MUTED, line_spacing=1.14, name="fine")
    # artwork
    add_art(s, "marengo", 5.78, 1.12, 6.68, "art_marengo")
    pill(s, "MARENGO  ·  LEJEUNE, 1801", 6.00, 5.20, 2.32, 0.27, GOLD, "cap_marengo", size=7.9, color=GOLD2)
    results = [
        ("TREATY OF LUNÉVILLE  ·  FEB 1801", "Austria accepts French gains and the new map of Italy.", GOLD),
        ("PEACE OF AMIENS  ·  MAR 1802", "Britain recognizes the new order; the Consulate's prestige peaks.", GOLD2),
    ]
    for i, (lab, txt, col) in enumerate(results):
        x = 5.82 + i * 3.37
        s.rect(x, 5.96, 3.22, 0.86, fill=SURF, alpha=0.94, line=col, line_alpha=0.46, line_width=0.8, radius=0.16,
               gradient=[(0.0, mix(SURF, col, 0.10)), (1.0, "#0A1018")], name=f"rcard{i+1}",
               shadow={"blur": 16, "dist": 6, "dir": 90, "alpha": 0.35, "color": "#000000"})
        s.rect(x, 6.10, 0.065, 0.58, fill=col, radius=0.0325, name=f"rstrip{i+1}")
        s.text(lab, x + 0.20, 6.08, 2.92, 0.22, size=8.0, bold=True, font=TH.font_mono, color=GOLD2 if col == GOLD else GOLD,
               char_spacing=1.0, name=f"rlab{i+1}")
        s.text(txt, x + 0.20, 6.32, 2.90, 0.40, size=9.9, color=TEXT, line_spacing=1.08, name=f"rtxt{i+1}")
    footer(s, "MARENGO  ·  14 JUNE 1800  ·  ITALY", "06", GOLD)

    tl = s.animate(auto=True)
    kin(tl)
    tl.after_prev("head", "wipe", direction="up", duration=560, ease="out", label="head")
    tl.with_prev("msub", "wipe", direction="right", duration=500, delay=100, ease="out", label="msub")
    tl.with_prev("lead", "fade", duration=420, delay=230)
    tl.after_prev("art_marengo", "zoom", duration=900, ease="out", label="art")
    tl.with_prev("art_marengo", "path", dx=-0.004, dy=-0.007, duration=1100, ease="inout")
    tl.with_prev("cap_marengo", "fade", duration=300, delay=520)
    tl.with_prev("p_rail", "wipe", direction="down", duration=700, delay=200, ease="out")
    for i in range(3):
        tl.after_prev(f"pdot{i+1}", "zoom", duration=200, ease="out", label=f"phase{i+1}")
        tl.with_prev(f"ptag{i+1}", "wipe", direction="right", duration=280, delay=30, ease="out")
        tl.with_prev(f"pdesc{i+1}", "fade", duration=300, delay=70)
        if i < 2:
            tl.with_prev(f"psep{i+1}", "wipe", direction="right", duration=300, delay=120)
    stagger(tl, ["rcard1", "rcard2"], "fly", after=True, direction="bottom", duration=460, stagger_ms=140, label="results")
    tl.with_prev(["rstrip1", "rstrip2"], "wipe", direction="down", duration=280, stagger=140, delay=80)
    tl.with_prev(["rlab1", "rlab2"], "fade", duration=220, stagger=140, delay=110)
    tl.with_prev(["rtxt1", "rtxt2"], "fade", duration=280, stagger=140, delay=160)
    tl.after_prev("fine", "fade", duration=360, label="fine")
    foot_in(tl)

    cues = [
        SoundCue("riser", 0, gain=0.22, params={"dur": 1.0, "f0": 120, "f1": 720}),
        SoundCue("impact", tick(tl, "head", -10), gain=0.44, params={"dur": 0.65}),
        SoundCue("whoosh", tick(tl, "msub", -60), gain=0.24, params={"dur": 0.42, "f0": 240, "f1": 1500}),
        SoundCue("whoosh", tick(tl, "art", -60), gain=0.28, params={"dur": 0.55, "f0": 170, "f1": 1400}),
        SoundCue("thud", tick(tl, "phase1", 40), gain=0.28, params={"dur": 0.3, "freq": 78}),
        SoundCue("riser", tick(tl, "phase2", -150), gain=0.18, params={"dur": 0.5, "f0": 180, "f1": 720}),
        SoundCue("impact", tick(tl, "phase2", 60), gain=0.34, params={"dur": 0.5}),
        SoundCue("thud", tick(tl, "phase3", 40), gain=0.26, params={"dur": 0.3, "freq": 66}),
        SoundCue("whoosh", tick(tl, "results", -50), gain=0.26, params={"dur": 0.42, "f0": 220, "f1": 1500}),
        SoundCue("pop", tick(tl, "results", 30), gain=0.30, params={"freq": 360}),
        SoundCue("chime", tick(tl, "results", 180), gain=0.28, params={"freq": 698.46, "dur": 1.3}),
        SoundCue("ping", tick(tl, "results", 360), gain=0.22, params={"freq": 1046.5}),
    ]
    hold = 1550
    slide_sound(s, tl, cues, "n06_marengo", 73.42, hold, pad_gain=0.11, pad_chord=(1.0, 1.5, 2.0, 2.5))
    s.transition("fade", duration_ms=500, advance_after=hold)
    s.notes("MARENGO — 14 June 1800. French Army of Reserve (Napoleon) surprised by Austrian attack; by afternoon the French were in retreat, then Desaix's corps arrived and a counter-attack broke the Austrians. Desaix was killed. "
            "Moreau's Hohenlinden (3 Dec 1800) and Marengo led to the Treaty of Lunéville (9 Feb 1801) and the Peace of Amiens (25 Mar 1802).\n\n"
            + credits_note("marengo"))


# ===========================================================================
# SLIDE 7 — CODE & CROWN (1801–1804)
# ===========================================================================
def slide_code(deck: Deck) -> None:
    s = deck.add_slide()
    add_bg(s, "code")
    kicker(s, "ACT I  ·  THE RISE  /  1801–1804")
    s.text("Law first. Then the crown.", 0.82, 0.78, 11.8, 0.72, size=40, bold=True, font=TH.font_display, color=TEXT, name="head")
    s.text("The Consulate ends the Revolution at home — then turns its general into an Emperor.",
           0.86, 1.50, 11.6, 0.34, size=13.6, color=MUTED, name="sub")
    # Code card + caption
    add_art(s, "code", 0.85, 2.06, 4.05, "art_code")
    s.text("PROMULGATED 21 MARCH 1804", 0.86, 4.87, 4.0, 0.24, size=9.3, bold=True, font=TH.font_mono, color=GOLD2,
           char_spacing=1.4, name="code_cap")
    s.text("Code civil des Français · photo: DerHexer, CC BY-SA 4.0", 0.86, 5.12, 4.0, 0.20, size=7.6,
           font=TH.font_mono, color=MUTED, name="code_credit")
    pillars = [
        ("EQUALITY", "One civil law for all male citizens", GOLD),
        ("PROPERTY", "Clear rules for contract and ownership", GOLD2),
        ("SECULAR STATE", "Civil marriage, divorce and registry", STEEL),
        ("PATRIARCHY", "Husbands held legal power over wives", CRIM),
    ]
    for i, (title, body, col) in enumerate(pillars):
        x = 0.85 + (i % 2) * 2.08
        y = 5.36 + (i // 2) * 0.78
        s.rect(x, y, 1.97, 0.72, fill=SURF, alpha=0.94, line=col, line_alpha=0.42, line_width=0.7, radius=0.13,
               gradient=[(0.0, mix(SURF, col, 0.09)), (1.0, "#0A1018")], name=f"pcard{i+1}")
        s.ellipse(x + 0.14, y + 0.15, 0.08, 0.08, fill=col, name=f"pdot{i+1}", glow={"radius": 4, "color": col, "alpha": 0.6})
        s.text(title, x + 0.29, y + 0.10, 1.58, 0.22, size=8.5, bold=True, font=TH.font_mono, color=col,
               char_spacing=1.1, name=f"ptitle{i+1}")
        s.text(body, x + 0.15, y + 0.34, 1.68, 0.34, size=8.3, color=TEXT, line_spacing=1.01, name=f"pbody{i+1}")
    # Coronation art
    add_art(s, "coronation", 5.18, 2.06, 7.25, "art_coronation")
    pill(s, "THE CORONATION OF NAPOLEON  ·  DAVID, 1805–07", 5.42, 6.12, 3.72, 0.27, GOLD, "cap_coronation", size=7.8, color=GOLD2)
    s.text("1801 Concordat reconciles Church and state  ·  1802 Amiens makes a fragile peace with Britain  ·  21 Mar 1804 Code promulgated  ·  2 Dec 1804 Napoleon crowns himself Emperor.",
           5.20, 6.63, 7.24, 0.28, size=8.5, color=MUTED, line_spacing=1.04, name="note")
    footer(s, "THE CONSULATE & THE EMPIRE  ·  1801–1804", "07", GOLD)

    tl = s.animate(auto=True)
    kin(tl)
    tl.after_prev("head", "wipe", direction="up", duration=580, ease="out", label="head")
    tl.with_prev("sub", "fade", duration=400, delay=160)
    tl.after_prev("art_code", "fly", direction="left", duration=600, ease="out", label="code")
    tl.with_prev("art_code", "path", dx=0.004, dy=-0.004, duration=900, ease="inout")
    tl.with_prev("code_cap", "fade", duration=280, delay=380)
    tl.with_prev("code_credit", "fade", duration=280, delay=440)
    stagger(tl, ["pcard1", "pcard2", "pcard3", "pcard4"], "fly", after=True, direction="bottom", duration=440, stagger_ms=85, label="pillars")
    tl.with_prev(["pdot1", "pdot2", "pdot3", "pdot4"], "zoom", duration=220, stagger=85, delay=120)
    tl.with_prev(["ptitle1", "ptitle2", "ptitle3", "ptitle4"], "fade", duration=200, stagger=85, delay=150)
    tl.with_prev(["pbody1", "pbody2", "pbody3", "pbody4"], "fade", duration=260, stagger=85, delay=200)
    tl.after_prev("art_coronation", "wipe", direction="right", duration=820, ease="inout", label="crown")
    tl.with_prev("art_coronation", "path", dx=-0.005, duration=1000, ease="inout")
    tl.with_prev("cap_coronation", "fade", duration=280, delay=480)
    tl.with_prev("note", "fade", duration=320, delay=560)
    foot_in(tl)

    cues = [
        SoundCue("whoosh", tick(tl, "head", -50), gain=0.22, params={"dur": 0.42}),
        SoundCue("impact", tick(tl, "head", -10), gain=0.34, params={"dur": 0.55}),
        SoundCue("whoosh", tick(tl, "code", -60), gain=0.26, params={"dur": 0.48, "f0": 190, "f1": 1400}),
        SoundCue("chime", tick(tl, "code", 240), gain=0.30, params={"freq": 587.33, "dur": 1.3}),
        *[SoundCue("pop", tick(tl, "pillars", 30 + i * 85), gain=0.26, params={"freq": 380 + i * 65}) for i in range(4)],
        SoundCue("riser", tick(tl, "crown", -280), gain=0.20, params={"dur": 0.6, "f0": 160, "f1": 820}),
        SoundCue("impact", tick(tl, "crown", -10), gain=0.48, params={"dur": 0.7}),
        SoundCue("chime", tick(tl, "crown", 300), gain=0.34, params={"freq": 783.99, "dur": 1.4}),
        SoundCue("sparkle", tick(tl, "crown", 520), gain=0.26, params={"dur": 1.0, "seed": 7}),
    ]
    hold = 1600
    slide_sound(s, tl, cues, "n07_code", 87.31, hold, pad_gain=0.11, pad_chord=(1.0, 1.5, 2.0, 2.5, 3.0))
    s.transition("fade", duration_ms=500, advance_after=hold)
    s.notes("CODE & CROWN. The Civil Code of the French was promulgated 21 March 1804: uniform written civil law, equality before the law (for male citizens), protection of property and contract, civil marriage/divorce, and a patriarchal family order. "
            "Concordat 1801; Peace of Amiens Mar 1802; Empire proclaimed 18 May 1804; coronation 2 Dec 1804 at Notre-Dame. The Code's influence spread across Europe, Latin America and beyond. "
            "Photo of the 1804 Code civil (Historical Museum of the Palatinate, Speyer) by DerHexer, CC BY-SA 4.0, via Wikimedia Commons — cropped, colour-graded and framed.\n\n"
            + credits_note("coronation"))


# ===========================================================================
# SLIDE 8 — AUSTERLITZ (2 DEC 1805)
# ===========================================================================
def slide_austerlitz(deck: Deck) -> None:
    s = deck.add_slide()
    add_bg(s, "austerlitz")
    kicker(s, "ACT II  ·  ZENITH  /  2 DECEMBER 1805")
    s.text("Austerlitz.", 0.82, 0.74, 4.2, 0.82, size=45, bold=True, font=TH.font_display, color=GOLD2, name="head1")
    s.text("The perfect battle.", 4.72, 0.84, 7.0, 0.62, size=34, italic=True, font=TH.font_display, color=TEXT, name="head2")
    s.text("2 December 1805  ·  Moravia  ·  Napoleon against the Third Coalition — Russia and Austria.",
           0.86, 1.50, 11.5, 0.32, size=13.2, color=MUTED, name="sub")
    # tactical map
    MX, MY, MW, MH = 0.82, 1.98, 6.55, 3.70
    s.image(MAPS / "map_austerlitz.png", MX, MY, MW, MH, name="map",
            shadow={"blur": 24, "dist": 10, "dir": 90, "alpha": 0.42, "color": "#000000"})
    s.text("SCHEMATIC  ·  ARROWS SHOW MOVEMENT, NOT UNIT STRENGTH  ·  APPROXIMATE ESTIMATES",
           0.86, 5.74, 6.5, 0.22, size=8.0, font=TH.font_mono, color=MUTED, char_spacing=0.9, name="map_note")

    def AP(key: str) -> tuple[float, float]:
        x, y = AUSTERLITZ_PTS[key]
        return MX + x * MW, MY + y * MH

    a1 = add_route(s, *AP("ally1_s"), *AP("ally1_e"), STEEL, "ally1", width=2.8, halo=True)
    a2 = add_route(s, *AP("ally2_s"), *AP("ally2_e"), STEEL, "ally2", width=2.8, halo=True)
    f1 = add_route(s, *AP("fr_main_s"), *AP("fr_main_e"), GOLD, "fr_main", width=3.2, halo=True)
    f2 = add_route(s, *AP("fr_break_s"), *AP("fr_break_e"), GOLD2, "fr_break", width=3.0, halo=True)
    g1 = add_route(s, *AP("guard_s"), *AP("guard_e"), STEEL, "guard", width=1.9, halo=False, dash="dash")
    # spark rings
    for i, (key, col, d) in enumerate((("spark1", GOLD2, 0.46), ("spark2", STEEL, 0.34), ("spark3", GOLD2, 0.36))):
        cx, cy = AP(key)
        s.ellipse(cx - d / 2, cy - d / 2, d, d, fill=None, line=col, line_width=1.5, name=f"spk{i+1}",
                  glow={"radius": 8, "color": col, "alpha": 0.55})
        s.ellipse(cx - 0.045, cy - 0.045, 0.09, 0.09, fill=col, name=f"spkc{i+1}")
    # map callout chips
    pill(s, "1  ·  ALLIES STRIP THE PRATZEN", 3.02, 2.44, 2.62, 0.27, STEEL, "mapchip1", size=7.8, color="#DCE8F8")
    pill(s, "2  ·  SOULT SPLITS THE ALLIES", 4.25, 5.08, 2.62, 0.27, GOLD, "mapchip2", size=7.8, color=GOLD2)
    # right art + narrative
    add_art(s, "austerlitz", 7.62, 1.98, 4.82, "art_austerlitz")
    pill(s, "AUSTERLITZ  ·  GÉRARD, 1810", 7.82, 4.52, 2.36, 0.27, GOLD, "cap_aus", size=7.6, color=GOLD2)
    s.text("Napoleon offers the Allies his right as bait. They strip the Pratzen Heights — and Soult drives through the gap. "
           "By dusk the Third Coalition is broken.",
           7.64, 5.02, 4.80, 0.72, size=11.6, color=TEXT, line_spacing=1.14, name="nar")
    # bottom fact cards
    facts = [
        ("THE ODDS  ·  EST.", "French ~72,000  ·  Allies ~85,000", GOLD),
        ("THE PRICE  ·  EST.", "Allied losses ~36,000  ·  French ~9,000", CRIM),
        ("THE RESULT", "Third Coalition broken  ·  Pressburg, 26 Dec", GOLD2),
    ]
    for i, (lab, body, col) in enumerate(facts):
        x = 0.85 + i * 3.86
        s.rect(x, 6.03, 3.70, 0.66, fill=SURF, alpha=0.94, line=col, line_alpha=0.42, line_width=0.7, radius=0.15,
               gradient=[(0.0, mix(SURF, col, 0.09)), (1.0, "#0A1018")], name=f"fact{i+1}")
        s.text(lab, x + 0.18, 6.11, 3.35, 0.20, size=7.9, bold=True, font=TH.font_mono, color=GOLD2 if col != CRIM else "#F0A39C",
               char_spacing=1.1, name=f"flab{i+1}")
        s.text(body, x + 0.18, 6.32, 3.36, 0.28, size=10.6, color=TEXT, name=f"fbody{i+1}")
    footer(s, "AUSTERLITZ  ·  2 DECEMBER 1805  ·  MORAVIA", "08", GOLD)

    tl = s.animate(auto=True)
    kin(tl)
    tl.after_prev("head1", "wipe", direction="up", duration=560, ease="out", label="head1")
    tl.with_prev("head2", "wipe", direction="right", duration=560, delay=120, ease="out", label="head2")
    tl.with_prev("sub", "fade", duration=400, delay=260)
    tl.after_prev("map", "fade", duration=640, ease="out", label="map")
    tl.with_prev("map_note", "fade", duration=300, delay=380)
    # allied moves
    wipe_route(tl, a1, "down", after=True, duration=420, ease="out", label="ally1")
    wipe_route(tl, a2, "down", after=False, duration=420, delay=130)
    tl.with_prev("mapchip1", "fade", duration=280, delay=220)
    tl.with_prev("spk2", "zoom", duration=240, delay=360)
    tl.with_prev("spkc2", "zoom", duration=200, delay=400)
    # French main stroke
    wipe_route(tl, f1, "up", after=True, duration=440, ease="out", label="fr_main")
    tl.with_prev("spk1", "zoom", duration=260, delay=300, ease="out")
    tl.with_prev("spkc1", "zoom", duration=220, delay=350)
    tl.with_prev("spk1", "pulse", duration=220, repeat=1.0, delay=520)
    # exploitation + guard
    wipe_route(tl, f2, "right", after=True, duration=420, ease="out", label="fr_break")
    wipe_route(tl, g1, "left", after=False, duration=380, delay=70)
    tl.with_prev("spk3", "zoom", duration=240, delay=200)
    tl.with_prev("spkc3", "zoom", duration=200, delay=240)
    tl.with_prev("mapchip2", "fade", duration=280, delay=260)
    # right panel
    tl.after_prev("art_austerlitz", "zoom", duration=800, ease="out", label="art")
    tl.with_prev("art_austerlitz", "path", dx=-0.004, dy=-0.004, duration=1000, ease="inout")
    tl.with_prev("cap_aus", "fade", duration=280, delay=420)
    tl.with_prev("nar", "fade", duration=380, delay=480)
    # facts
    stagger(tl, ["fact1", "fact2", "fact3"], "fly", after=True, direction="bottom", duration=440, stagger_ms=120, label="facts")
    tl.with_prev(["flab1", "flab2", "flab3"], "fade", duration=200, stagger=120, delay=120)
    tl.with_prev(["fbody1", "fbody2", "fbody3"], "fade", duration=260, stagger=120, delay=170)
    foot_in(tl)

    cues = [
        SoundCue("riser", 0, gain=0.24, params={"dur": 1.05, "f0": 110, "f1": 700}),
        SoundCue("impact", tick(tl, "head1", -10), gain=0.44, params={"dur": 0.65}),
        SoundCue("whoosh", tick(tl, "map", -60), gain=0.28, params={"dur": 0.52, "f0": 170, "f1": 1300}),
        SoundCue("whoosh", tick(tl, "ally1", -40), gain=0.22, params={"dur": 0.44, "f0": 320, "f1": 900, "seed": 4}),
        SoundCue("thud", tick(tl, "ally1", 380), gain=0.22, params={"dur": 0.26, "freq": 82}),
        SoundCue("riser", tick(tl, "fr_main", -200), gain=0.24, params={"dur": 0.55, "f0": 150, "f1": 900}),
        SoundCue("impact", tick(tl, "fr_main", 120), gain=0.52, params={"dur": 0.62}),
        SoundCue("whoosh", tick(tl, "fr_break", -40), gain=0.26, params={"dur": 0.4, "f0": 220, "f1": 1800}),
        SoundCue("whoosh", tick(tl, "art", -50), gain=0.26, params={"dur": 0.5, "f0": 180, "f1": 1300}),
        SoundCue("sparkle", tick(tl, "art", 380), gain=0.22, params={"dur": 0.85, "seed": 12}),
        *[SoundCue("pop", tick(tl, "facts", 30 + i * 120), gain=0.28, params={"freq": 360 + i * 80}) for i in range(3)],
        SoundCue("chime", tick(tl, "facts", 440), gain=0.28, params={"freq": 698.46, "dur": 1.2}),
    ]
    hold = 1650
    slide_sound(s, tl, cues, "n08_austerlitz", 73.42, hold, pad_gain=0.115, pad_chord=(1.0, 1.5, 2.0, 2.5))
    s.transition("fade", duration_ms=500, advance_after=hold)
    s.notes("AUSTERLITZ — 2 Dec 1805 (battle of the three emperors: Napoleon, Alexander I, Francis II). "
            "Napoleon deliberately weakened his right flank to tempt the Allies to abandon the Pratzen Heights; Soult's IV Corps (Vandamme, Saint-Hilaire) stormed the plateau and split the Allied army; Davout held the south; the Russian Imperial Guard counter-attacked and was repulsed. "
            "Approximate estimates: French ~72,000, Allies ~85,000; Allied casualties ~36,000, French ~9,000. Treaty of Pressburg 26 Dec 1805 ended Austria's participation; Holy Roman Empire dissolved Aug 1806.\n\n"
            "Map is an original schematic, not to scale.\n\n" + credits_note("austerlitz"))


# ===========================================================================
# SLIDE 9 — JENA–AUERSTEDT (14 OCT 1806)
# ===========================================================================
def slide_jena(deck: Deck) -> None:
    s = deck.add_slide()
    add_bg(s, "jena")
    kicker(s, "ACT II  ·  ZENITH  /  14 OCTOBER 1806")
    s.text("Jena–Auerstedt.", 0.82, 0.78, 11.5, 0.76, size=45, bold=True, font=TH.font_display, color=GOLD2, name="head")
    s.text("Prussia shattered in a single day.", 0.86, 1.47, 8.5, 0.42, size=23.5, italic=True, font=TH.font_display, color=TEXT, name="sub")
    s.text("Two French victories fought miles apart, almost simultaneously, broke the legend of Frederick the Great's army — and brought Napoleon to Berlin within two weeks.",
           0.86, 1.96, 11.5, 0.36, size=13.0, color=MUTED, name="lead")
    # left art
    add_art(s, "jena", 0.82, 2.48, 4.55, "art_jena")
    pill(s, "JENA  ·  HORACE VERNET, 1836", 1.00, 5.92, 2.32, 0.27, GOLD, "cap_jena", size=7.8, color=GOLD2)
    # battle cards
    battles = [
        ("JENA", "14 OCT 1806  ·  NAPOLEON", "French ~96,000  vs  Prussians ~53,000 (est.)",
         "Napoleon crushes Hohenlohe's corps on the Saale. Thousands are killed or captured; the road to Berlin opens.", GOLD),
        ("AUERSTEDT", "14 OCT 1806  ·  DAVOUT", "French ~27,000  vs  Prussians ~60,000+ (est.)",
         "Davout's III Corps — outnumbered more than two to one — holds, counter-attacks and routs the main Prussian army. Brunswick is mortally wounded.", GOLD2),
    ]
    for i, (title, date, odds, body, col) in enumerate(battles):
        x = 5.65 + i * 3.46
        s.rect(x, 2.48, 3.32, 1.94, fill=SURF, alpha=0.94, line=col, line_alpha=0.46, line_width=0.8, radius=0.18,
               gradient=[(0.0, mix(SURF, col, 0.10)), (1.0, "#0A1018")], name=f"bcard{i+1}",
               shadow={"blur": 18, "dist": 7, "dir": 90, "alpha": 0.38, "color": "#000000"})
        s.rect(x + 0.22, 2.68, 0.50, 0.055, fill=col, radius=0.0275, name=f"bbar{i+1}")
        s.text(title, x + 0.22, 2.78, 2.9, 0.36, size=22.5, bold=True, font=TH.font_display, color=col, name=f"btitle{i+1}")
        s.text(date, x + 0.22, 3.18, 2.9, 0.22, size=8.3, bold=True, font=TH.font_mono, color=TEXT, char_spacing=1.1, name=f"bdate{i+1}")
        s.text(odds, x + 0.22, 3.42, 2.95, 0.22, size=8.3, font=TH.font_mono, color=MUTED, char_spacing=0.5, name=f"bod{i+1}")
        s.text(body, x + 0.22, 3.70, 2.88, 0.64, size=9.7, color=MUTED, line_spacing=1.08, name=f"bbody{i+1}")
    # consequence card
    s.rect(5.65, 4.60, 6.78, 1.62, fill=SURF, alpha=0.94, line=GOLD, line_alpha=0.40, line_width=0.8, radius=0.20,
           gradient=[(0.0, "#1A1812"), (1.0, "#0A1018")], name="conseq_card",
           shadow={"blur": 18, "dist": 7, "dir": 90, "alpha": 0.38, "color": "#000000"})
    s.text("THE CONSEQUENCE", 5.92, 4.74, 3.0, 0.22, size=9.2, bold=True, font=TH.font_mono, color=GOLD, char_spacing=1.8, name="clabel")
    cols = [
        ("27 OCT 1806", "Berlin falls", "French troops parade through the Prussian capital.", GOLD2),
        ("21 NOV 1806", "Continental System", "The Berlin Decree bars British trade from Europe.", GOLD2),
        ("ECONOMIC WAR", "A blockade that bleeds", "Smuggling, resentment and a running bill among allies.", "#F0A39C"),
    ]
    for i, (date, title, body, col) in enumerate(cols):
        x = 5.92 + i * 2.16
        s.text(date, x, 4.98, 2.0, 0.20, size=8.1, bold=True, font=TH.font_mono, color=col, char_spacing=1.1, name=f"cdate{i+1}")
        s.text(title, x, 5.16, 1.94, 0.44, size=14.0, bold=True, font=TH.font_display, color=TEXT, line_spacing=0.96, name=f"ctitle{i+1}")
        s.text(body, x, 5.68, 1.94, 0.44, size=8.9, color=MUTED, line_spacing=1.04, name=f"cbody{i+1}")
    s.line(7.96, 4.98, 7.96, 6.05, color=TEXT, width=0.6, alpha=0.12, name="cdiv1")
    s.line(10.12, 4.98, 10.12, 6.05, color=TEXT, width=0.6, alpha=0.12, name="cdiv2")
    s.text("“Frederick's army had been the terror of Europe. In one day it ceased to exist.”",
           5.68, 6.38, 6.72, 0.42, size=13.2, italic=True, font=TH.font_display, color=GOLD2, name="quote")
    footer(s, "JENA–AUERSTEDT  ·  14 OCTOBER 1806  ·  SAALE & THURINGIA", "09", GOLD)

    tl = s.animate(auto=True)
    kin(tl)
    tl.after_prev("head", "wipe", direction="up", duration=560, ease="out", label="head")
    tl.with_prev("sub", "wipe", direction="right", duration=540, delay=110, ease="out", label="sub")
    tl.with_prev("lead", "fade", duration=400, delay=230)
    tl.after_prev("art_jena", "zoom", duration=780, ease="out", label="art")
    tl.with_prev("art_jena", "path", dx=0.004, dy=-0.003, duration=900, ease="inout")
    tl.with_prev("cap_jena", "fade", duration=280, delay=400)
    for i in range(2):
        tl.after_prev(f"bcard{i+1}", "fly", direction="bottom", duration=460, ease="out", label=f"bc{i+1}")
        tl.with_prev(f"bbar{i+1}", "wipe", direction="right", duration=240, delay=90)
        tl.with_prev(f"btitle{i+1}", "zoom", duration=300, delay=120, ease="out")
        tl.with_prev(f"bdate{i+1}", "fade", duration=220, delay=160)
        tl.with_prev(f"bod{i+1}", "fade", duration=240, delay=190)
        tl.with_prev(f"bbody{i+1}", "fade", duration=300, delay=230)
    tl.after_prev("conseq_card", "zoom", duration=500, ease="out", label="conseq")
    tl.with_prev("clabel", "fade", duration=260, delay=160)
    tl.with_prev(["cdate1", "cdate2", "cdate3"], "fade", duration=220, stagger=120, delay=220)
    tl.with_prev(["ctitle1", "ctitle2", "ctitle3"], "wipe", direction="right", duration=320, stagger=120, delay=250, ease="out")
    tl.with_prev(["cbody1", "cbody2", "cbody3"], "fade", duration=280, stagger=120, delay=320)
    tl.with_prev(["cdiv1", "cdiv2"], "wipe", direction="down", duration=320, stagger=80, delay=200)
    tl.after_prev("quote", "wipe", direction="up", duration=560, ease="out", label="quote")
    foot_in(tl)

    cues = [
        SoundCue("whoosh", tick(tl, "head", -50), gain=0.22, params={"dur": 0.42}),
        SoundCue("impact", tick(tl, "head", -10), gain=0.44, params={"dur": 0.6}),
        SoundCue("whoosh", tick(tl, "art", -60), gain=0.28, params={"dur": 0.5, "f0": 170, "f1": 1400}),
        SoundCue("whoosh", tick(tl, "bc1", -40), gain=0.26, params={"dur": 0.42, "f0": 240, "f1": 1500}),
        SoundCue("thud", tick(tl, "bc1", 380), gain=0.30, params={"dur": 0.32, "freq": 84}),
        SoundCue("whoosh", tick(tl, "bc2", -40), gain=0.26, params={"dur": 0.42, "f0": 220, "f1": 1500, "seed": 9}),
        SoundCue("impact", tick(tl, "bc2", 60), gain=0.34, params={"dur": 0.5}),
        SoundCue("whoosh", tick(tl, "conseq", -50), gain=0.26, params={"dur": 0.5, "f0": 180, "f1": 1200}),
        *[SoundCue("ping", tick(tl, "conseq", 260 + i * 140), gain=0.22, params={"freq": 880 + i * 125}) for i in range(3)],
        SoundCue("bass_drop", tick(tl, "quote", -20), gain=0.24, params={"dur": 1.0, "f0": 98, "f1": 49}),
    ]
    hold = 1650
    slide_sound(s, tl, cues, "n09_jena", 82.41, hold, pad_gain=0.11, pad_chord=(1.0, 1.5, 2.0, 2.5))
    s.transition("fade", duration_ms=500, advance_after=hold)
    s.notes("JENA–AUERSTEDT — 14 Oct 1806. Napoleon's main army defeated Hohenlohe's Prusso-Saxon force near Jena while Davout's III Corps, heavily outnumbered, defeated Brunswick's main Prussian army at Auerstedt. "
            "Prussian collapse followed: Berlin occupied 27 Oct 1806; Berlin Decree 21 Nov 1806 established the Continental System (blockade of British trade). "
            "Approximate estimates: Jena French ~96,000 vs ~53,000; Auerstedt French ~27,000 vs ~60,000+. Figures vary by source.\n\n"
            + credits_note("jena"))


# ===========================================================================
# SLIDE 10 — EYLAU, FRIEDLAND & TILSIT (1807)
# ===========================================================================
def slide_eylau_friedland(deck: Deck) -> None:
    s = deck.add_slide()
    add_bg(s, "tilsit")
    kicker(s, "ACT II  ·  ZENITH  /  1807")
    s.text("Blood in the snow. Peace on a raft.", 0.82, 0.78, 11.8, 0.72, size=40, bold=True, font=TH.font_display, color=TEXT, name="head")
    s.text("Eylau checks the Grande Armée. Five months later, Friedland delivers the decisive blow — and Tilsit redraws Europe.",
           0.86, 1.50, 11.6, 0.34, size=13.3, color=MUTED, name="sub")
    # left: Eylau
    add_art(s, "eylau", 0.82, 2.02, 5.72, "art_eylau")
    pill(s, "EYLAU  ·  GROS, 1808", 1.00, 4.94, 1.92, 0.27, GOLD, "cap_eylau", size=7.8, color=GOLD2)
    s.text("EYLAU  ·  7–8 FEB 1807 — A frozen slugfest in East Prussia. Both sides bleed terribly; the French hold the field, "
           "but no army is destroyed.", 0.86, 5.46, 5.66, 0.48, size=10.8, color=TEXT, line_spacing=1.12, name="eylau_txt")
    # right: Friedland
    add_art(s, "friedland", 6.78, 1.96, 5.72, "art_friedland")
    pill(s, "FRIEDLAND  ·  VERNET", 6.96, 5.00, 2.02, 0.27, GOLD, "cap_friedland", size=7.8, color=GOLD2)
    s.text("FRIEDLAND  ·  14 JUN 1807 — Bennigsen's Russians are trapped against the Alle River; Napoleon's concentration "
           "of force wins a crushing victory.", 6.82, 5.46, 5.64, 0.48, size=10.8, color=TEXT, line_spacing=1.12, name="friedland_txt")
    # Tilsit band
    s.rect(0.85, 6.10, 11.63, 0.72, fill=SURF, alpha=0.94, line=GOLD, line_alpha=0.46, line_width=0.8, radius=0.18,
           gradient=[(0.0, "#1B1710"), (1.0, "#0A1018")], name="tilsit_band",
           shadow={"blur": 18, "dist": 7, "dir": 90, "alpha": 0.36, "color": "#000000"})
    s.rect(0.85, 6.10, 0.08, 0.72, fill=GOLD, radius=0.04, name="tilsit_strip")
    s.text("TREATY OF TILSIT", 1.12, 6.20, 2.5, 0.20, size=8.0, bold=True, font=TH.font_mono, color=GOLD, char_spacing=1.4, name="tilsit_lab")
    s.text("7 JUL 1807", 1.12, 6.38, 2.5, 0.32, size=18.5, bold=True, font=TH.font_display, color=GOLD2, name="tilsit_date")
    s.text("Napoleon and Alexander I meet on a raft on the Niemen. Russia becomes an ally; Prussia is cut in half; the Continental "
           "System extends east. The Empire reaches its zenith.",
           3.78, 6.22, 8.52, 0.48, size=10.2, color=TEXT, line_spacing=1.12, name="tilsit_body")
    footer(s, "EYLAU, FRIEDLAND & TILSIT  ·  FEBRUARY–JULY 1807", "10", GOLD)

    tl = s.animate(auto=True)
    kin(tl)
    tl.after_prev("head", "wipe", direction="up", duration=560, ease="out", label="head")
    tl.with_prev("sub", "fade", duration=400, delay=160)
    tl.after_prev("art_eylau", "fly", direction="left", duration=580, ease="out", label="eylau")
    tl.with_prev("cap_eylau", "fade", duration=280, delay=360)
    tl.with_prev("eylau_txt", "fade", duration=340, delay=440)
    tl.after_prev("art_friedland", "fly", direction="right", duration=580, ease="out", label="friedland")
    tl.with_prev("cap_friedland", "fade", duration=280, delay=360)
    tl.with_prev("friedland_txt", "fade", duration=340, delay=440)
    tl.after_prev("tilsit_band", "wipe", direction="right", duration=680, ease="inout", label="tilsit")
    tl.with_prev("tilsit_strip", "wipe", direction="down", duration=360, delay=100)
    tl.with_prev("tilsit_lab", "fade", duration=240, delay=240)
    tl.with_prev("tilsit_date", "zoom", duration=360, delay=280, ease="out")
    tl.with_prev("tilsit_body", "fade", duration=360, delay=360)
    foot_in(tl)

    cues = [
        SoundCue("whoosh", tick(tl, "head", -50), gain=0.24, params={"dur": 0.42}),
        SoundCue("impact", tick(tl, "head", -10), gain=0.38, params={"dur": 0.55}),
        SoundCue("whoosh", tick(tl, "eylau", -60), gain=0.26, params={"dur": 0.5, "f0": 140, "f1": 1100}),
        SoundCue("thud", tick(tl, "eylau", 290), gain=0.28, params={"dur": 0.3, "freq": 70}),
        SoundCue("whoosh", tick(tl, "friedland", -60), gain=0.26, params={"dur": 0.5, "f0": 200, "f1": 1500, "seed": 6}),
        SoundCue("impact", tick(tl, "friedland", 540), gain=0.32, params={"dur": 0.5}),
        SoundCue("riser", tick(tl, "tilsit", -260), gain=0.18, params={"dur": 0.55, "f0": 170, "f1": 760}),
        SoundCue("whoosh", tick(tl, "tilsit", -40), gain=0.24, params={"dur": 0.5, "f0": 200, "f1": 1400}),
        SoundCue("chime", tick(tl, "tilsit", 240), gain=0.34, params={"freq": 783.99, "dur": 1.5}),
        SoundCue("sparkle", tick(tl, "tilsit", 420), gain=0.24, params={"dur": 0.9, "seed": 10}),
    ]
    hold = 1600
    slide_sound(s, tl, cues, "n10_tilsit", 92.5, hold, pad_gain=0.11, pad_chord=(1.0, 1.5, 2.0, 2.5, 3.0))
    s.transition("fade", duration_ms=500, advance_after=hold)
    s.notes("EYLAU, FRIEDLAND & TILSIT. Eylau 7–8 Feb 1807: exceptionally bloody winter battle; French held the field but failed to destroy Bennigsen's army. "
            "Friedland 14 June 1807: Napoleon caught Bennigsen's army against the Alle River and destroyed it. Treaties of Tilsit (7 and 9 July 1807): Russia allied with France; Prussia severely reduced; Continental System extended. "
            "This is often considered the zenith of Napoleon's mastery of Europe.\n\n"
            + credits_note("eylau", "friedland"))


# ===========================================================================
# SLIDE 11 — SPAIN / THE PENINSULAR WAR (1808–1814)
# ===========================================================================
def slide_spain(deck: Deck) -> None:
    s = deck.add_slide()
    add_bg(s, "spain")
    kicker(s, "ACT II  ·  ZENITH  /  1808–1814")
    s.text("Spain. The ulcer that would not close.", 0.82, 0.78, 11.8, 0.72, size=40, bold=True, font=TH.font_display, color=TEXT, name="head")
    s.text("A palace coup, a popular rising and a war without fronts — the first great drain on the Grande Armée.",
           0.86, 1.50, 11.6, 0.34, size=13.3, color=MUTED, name="sub")
    s.text("In 1808 Napoleon deposed the Spanish Bourbons and made his brother Joseph king. Madrid rose; within months the conflict "
           "became a grinding war of armies, guerrillas and reprisals — fed by British money, rifles and Wellington's redcoats.",
           0.86, 2.02, 6.25, 0.88, size=13.1, color=MUTED, line_spacing=1.18, name="lead")
    # battle / character cards
    cards = [
        ("BAILÉN", "16–19 JUL 1808", "General Dupont surrenders with ~18,000 men — the first great crack in the myth of French invincibility.", CRIM, "#F0A39C"),
        ("GUERRILLA WAR", "1808–1814  ·  WELLINGTON", "Ambush, sieges and the Anglo-Portuguese army keep France pinned down for six years.", GOLD, GOLD2),
    ]
    for i, (title, date, body, col, tcol) in enumerate(cards):
        x = 0.85 + i * 3.19
        s.rect(x, 3.10, 3.08, 1.68, fill=SURF, alpha=0.94, line=col, line_alpha=0.46, line_width=0.8, radius=0.18,
               gradient=[(0.0, mix(SURF, col, 0.10)), (1.0, "#0A1018")], name=f"bcard{i+1}",
               shadow={"blur": 18, "dist": 7, "dir": 90, "alpha": 0.38, "color": "#000000"})
        s.rect(x + 0.22, 3.28, 0.48, 0.055, fill=col, radius=0.0275, name=f"bbar{i+1}")
        s.text(title, x + 0.22, 3.38, 2.7, 0.34, size=19.0, bold=True, font=TH.font_display, color=TEXT, name=f"btitle{i+1}")
        s.text(date, x + 0.22, 3.72, 2.65, 0.22, size=8.2, bold=True, font=TH.font_mono, color=tcol, char_spacing=1.2, name=f"bdate{i+1}")
        s.text(body, x + 0.22, 3.98, 2.66, 0.68, size=9.8, color=MUTED, line_spacing=1.10, name=f"bbody{i+1}")
    # four-movement timeline
    s.text("THE WAR IN FOUR MOVEMENTS", 0.86, 4.96, 4.0, 0.22, size=9.0, bold=True, font=TH.font_mono, color=GOLD,
           char_spacing=1.7, name="tl_head")
    war_steps = [
        ("1808", "Dos de Mayo rising · Bailén"),
        ("1809–12", "Guerrilla war · Wellington holds Portugal"),
        ("1813", "Vitoria breaks French power in Spain"),
        ("1814", "Fighting spills into southern France"),
    ]
    for i, (yr, body) in enumerate(war_steps):
        x = 0.85 + i * 1.61
        s.ellipse(x + 0.01, 5.30, 0.10, 0.10, fill=GOLD if i < 3 else CRIM, name=f"wdot{i+1}",
                  glow={"radius": 5, "color": GOLD if i < 3 else CRIM, "alpha": 0.6})
        s.text(yr, x, 5.46, 1.50, 0.30, size=15.5, bold=True, font=TH.font_display, color=GOLD2, name=f"wyr{i+1}")
        s.text(body, x, 5.78, 1.48, 0.54, size=8.8, color=MUTED, line_spacing=1.08, name=f"wbody{i+1}")
        if i < 3:
            s.line(x + 0.16, 5.35, x + 1.50, 5.35, color=GOLD, width=0.7, alpha=0.24, name=f"wline{i+1}")
    # right: Goya painting
    add_art(s, "mayo", 7.92, 1.95, 4.55, "art_mayo")
    pill(s, "THE THIRD OF MAY 1808  ·  GOYA, 1814", 8.08, 4.92, 2.76, 0.27, CRIM, "cap_mayo", size=7.6, color="#FFD6CF")
    s.rect(7.92, 5.46, 4.55, 1.34, fill=SURF, alpha=0.94, line=CRIM, line_alpha=0.44, line_width=0.8, radius=0.18,
           gradient=[(0.0, "#221414"), (1.0, "#0A1018")], name="img_card",
           shadow={"blur": 18, "dist": 7, "dir": 90, "alpha": 0.38, "color": "#000000"})
    s.text("THE IMAGE", 8.14, 5.57, 2.2, 0.20, size=8.2, bold=True, font=TH.font_mono, color="#F0A39C", char_spacing=1.6, name="img_lab")
    s.text("Goya's Third of May 1808", 8.14, 5.76, 4.1, 0.30, size=16.4, bold=True, font=TH.font_display, color=TEXT, name="img_title")
    s.text("Painted in 1814, it turns the execution of Madrid's resisters into an indictment of occupation and reprisal — "
           "a founding image of modern war.", 8.14, 6.08, 4.10, 0.60, size=9.5, color=MUTED, line_spacing=1.10, name="img_body")
    footer(s, "THE PENINSULAR WAR  ·  1808–1814  ·  SPAIN & PORTUGAL", "11", GOLD)

    tl = s.animate(auto=True)
    kin(tl)
    tl.after_prev("head", "wipe", direction="up", duration=560, ease="out", label="head")
    tl.with_prev("sub", "fade", duration=400, delay=160)
    tl.with_prev("lead", "fade", duration=420, delay=220)
    tl.after_prev("art_mayo", "wipe", direction="left", duration=720, ease="inout", label="art")
    tl.with_prev("art_mayo", "path", dx=-0.004, dy=-0.003, duration=900, ease="inout")
    tl.with_prev("cap_mayo", "fade", duration=280, delay=420)
    for i in range(2):
        tl.after_prev(f"bcard{i+1}", "fly", direction="left" if i == 0 else "right", duration=480, ease="out", label=f"bc{i+1}")
        tl.with_prev(f"bbar{i+1}", "wipe", direction="right", duration=240, delay=90)
        tl.with_prev(f"btitle{i+1}", "fade", duration=280, delay=130)
        tl.with_prev(f"bdate{i+1}", "fade", duration=220, delay=170)
        tl.with_prev(f"bbody{i+1}", "fade", duration=280, delay=210)
    tl.after_prev("tl_head", "fade", duration=280, label="war")
    tl.with_prev(["wdot1", "wdot2", "wdot3", "wdot4"], "zoom", duration=220, stagger=120, delay=60)
    tl.with_prev(["wyr1", "wyr2", "wyr3", "wyr4"], "wipe", direction="right", duration=280, stagger=120, delay=80, ease="out")
    tl.with_prev(["wbody1", "wbody2", "wbody3", "wbody4"], "fade", duration=260, stagger=120, delay=130)
    tl.with_prev(["wline1", "wline2", "wline3"], "wipe", direction="right", duration=300, stagger=120, delay=100)
    tl.after_prev("img_card", "fly", direction="bottom", duration=500, ease="out", label="image")
    tl.with_prev("img_lab", "fade", duration=220, delay=140)
    tl.with_prev("img_title", "wipe", direction="right", duration=360, delay=170, ease="out")
    tl.with_prev("img_body", "fade", duration=300, delay=230)
    foot_in(tl)

    cues = [
        SoundCue("whoosh", tick(tl, "head", -50), gain=0.24, params={"dur": 0.42}),
        SoundCue("bass_drop", tick(tl, "head", -10), gain=0.30, params={"dur": 1.0, "f0": 92, "f1": 48}),
        SoundCue("whoosh", tick(tl, "art", -60), gain=0.28, params={"dur": 0.6, "f0": 140, "f1": 1050}),
        SoundCue("thud", tick(tl, "art", 420), gain=0.26, params={"dur": 0.3, "freq": 62}),
        SoundCue("whoosh", tick(tl, "bc1", -40), gain=0.26, params={"dur": 0.42, "f0": 220, "f1": 1300}),
        SoundCue("impact", tick(tl, "bc1", 260), gain=0.36, params={"dur": 0.5}),
        SoundCue("whoosh", tick(tl, "bc2", -40), gain=0.26, params={"dur": 0.42, "f0": 240, "f1": 1400, "seed": 7}),
        *[SoundCue("pop", tick(tl, "war", 60 + i * 120), gain=0.24, params={"freq": 330 + i * 60}) for i in range(4)],
        SoundCue("whoosh", tick(tl, "image", -50), gain=0.26, params={"dur": 0.45, "f0": 200, "f1": 1300}),
        SoundCue("chime", tick(tl, "image", 220), gain=0.26, params={"freq": 523.25, "dur": 1.3}),
    ]
    hold = 1550
    slide_sound(s, tl, cues, "n11_spain", 77.78, hold, pad_gain=0.115, pad_chord=(1.0, 1.5, 2.0, 2.5))
    s.transition("fade", duration_ms=500, advance_after=hold)
    s.notes("SPAIN / PENINSULAR WAR 1808–1814. 1808: French intervention, Bayonne abdications, Joseph Bonaparte made king; Dos de Mayo uprising in Madrid (2 May); "
            "Bailén (16–19 July 1808) saw Dupont's French corps surrender — a shock and a first major defeat. The war became a protracted mix of conventional campaigns (Wellington, Moore, Soult, Masséna, etc.) and guerrilla warfare; "
            "Vitoria (21 June 1813) broke French power in Spain; fighting crossed the Pyrenees in 1814. Napoleon called it the 'Spanish ulcer' in retrospect (paraphrase).\n\n"
            + credits_note("mayo"))


# ===========================================================================
# SLIDE 12 — WAGRAM & HIGH NOON (1809–1810)
# ===========================================================================
def slide_wagram(deck: Deck) -> None:
    s = deck.add_slide()
    add_bg(s, "wagram")
    kicker(s, "ACT II  ·  ZENITH  /  1809–1810")
    s.text("Wagram.", 0.82, 0.76, 5.0, 0.80, size=48, bold=True, font=TH.font_display, color=GOLD2, name="head1")
    s.text("High noon of the Empire.", 0.85, 1.48, 5.25, 0.44, size=23.5, italic=True, font=TH.font_display, color=TEXT, name="head2")
    s.text("Two days on the Marchfeld plain near Vienna, 5–6 July 1809. After Aspern-Essling had checked him in May, "
           "Napoleon crossed the Danube again and outfought Archduke Charles in a bloody artillery battle.",
           0.86, 2.02, 4.95, 0.98, size=13.0, color=MUTED, line_spacing=1.16, name="lead")
    # Wagram painting
    add_art(s, "wagram", 0.85, 3.12, 4.30, "art_wagram")
    pill(s, "WAGRAM  ·  HORACE VERNET", 1.02, 5.96, 2.10, 0.27, GOLD, "cap_wagram", size=7.8, color=GOLD2)
    s.text("Aspern-Essling (May 1809) was Napoleon's first major defeat; Wagram reversed it — at frightful cost.",
           0.86, 6.42, 4.46, 0.34, size=9.0, color=MUTED, line_spacing=1.08, name="fine")
    # Europe map panel
    MX, MY, MW, MH = 6.15, 1.05, 6.25, 4.69
    s.image(MAPS / "map_europe.png", MX, MY, MW, MH, name="map",
            shadow={"blur": 24, "dist": 10, "dir": 90, "alpha": 0.42, "color": "#000000"})

    def MP(key: str) -> tuple[float, float]:
        fx, fy = EUROPE_DOTS[key]
        return MX + fx * MW, MY + fy * MH

    caps = [("paris", GOLD2), ("madrid", "#E06A61"), ("london", STEEL), ("amsterdam", GOLD), ("berlin", STEEL),
            ("warsaw", GOLD), ("vienna", GOLD2), ("rome", GOLD), ("lisbon", STEEL), ("moscow", "#B7CEEE"), ("stpetersburg", STEEL)]
    for key, col in caps:
        cx, cy = MP(key)
        r = 0.095 if key in ("paris", "madrid", "moscow") else 0.075
        s.ellipse(cx - r, cy - r, 2 * r, 2 * r, fill=col, line=BG0, line_width=0.8, name=f"cap_{key}",
                  glow={"radius": 7, "color": col, "alpha": 0.75})
    for key, col in (("paris", GOLD2), ("madrid", "#E06A61"), ("moscow", "#B7CEEE")):
        cx, cy = MP(key)
        r = 0.23
        s.ellipse(cx - r, cy - r, 2 * r, 2 * r, fill=None, line=col, line_width=1.2, line_alpha=0.6, name=f"ring_{key}")
    # three cards under the map
    cards = [
        ("TREATY OF SCHÖNBRUNN", "14 Oct 1809  ·  Austria cedes territory and joins the Continental System."),
        ("MARRIAGE OF STATE", "1810  ·  Napoleon weds Archduchess Marie Louise of Austria."),
        ("EMPIRE AT PEAK", "1810  ·  Direct rule, satellite states and alliances encircle Britain."),
    ]
    for i, (title, body) in enumerate(cards):
        x = 6.15 + i * 2.12
        s.rect(x, 5.90, 2.00, 0.90, fill=SURF, alpha=0.94, line=GOLD, line_alpha=0.40, line_width=0.7, radius=0.15,
               gradient=[(0.0, "#1A1710"), (1.0, "#0A1018")], name=f"ecard{i+1}")
        s.text(title, x + 0.15, 6.00, 1.75, 0.22, size=7.6, bold=True, font=TH.font_mono, color=GOLD2, char_spacing=0.8, name=f"etitle{i+1}")
        s.text(body, x + 0.15, 6.24, 1.72, 0.50, size=9.1, color=TEXT, line_spacing=1.06, name=f"ebody{i+1}")
    footer(s, "WAGRAM  ·  5–6 JULY 1809  ·  EUROPE c. 1810", "12", GOLD)

    tl = s.animate(auto=True)
    kin(tl)
    tl.after_prev("head1", "wipe", direction="up", duration=520, ease="out", label="head1")
    tl.with_prev("head2", "wipe", direction="right", duration=540, delay=90, ease="out", label="head2")
    tl.with_prev("lead", "fade", duration=400, delay=200)
    tl.after_prev("map", "fade", duration=640, ease="out", label="map")
    tl.with_prev([f"cap_{k}" for k, _ in caps], "zoom", duration=180, stagger=55, delay=220, ease="out")
    tl.with_prev(["ring_paris", "ring_madrid", "ring_moscow"], "zoom", duration=300, stagger=100, delay=680, ease="out")
    tl.with_prev("art_wagram", "wipe", direction="right", duration=760, delay=80, ease="inout", label="art")
    tl.with_prev("art_wagram", "path", dx=0.004, dy=-0.004, duration=950, delay=80, ease="inout")
    tl.with_prev("cap_wagram", "fade", duration=280, delay=500)
    tl.with_prev("fine", "fade", duration=300, delay=560)
    stagger(tl, ["ring_paris", "ring_madrid", "ring_moscow"], "pulse", after=True, duration=220, stagger_ms=130, repeat=1.0, delay=0, label="rings")
    stagger(tl, ["ecard1", "ecard2", "ecard3"], "fly", after=True, direction="bottom", duration=440, stagger_ms=110, label="cards")
    tl.with_prev(["etitle1", "etitle2", "etitle3"], "fade", duration=200, stagger=110, delay=130)
    tl.with_prev(["ebody1", "ebody2", "ebody3"], "fade", duration=260, stagger=110, delay=180)
    foot_in(tl)

    cues = [
        SoundCue("whoosh", tick(tl, "head1", -50), gain=0.22, params={"dur": 0.42}),
        SoundCue("impact", tick(tl, "head1", -10), gain=0.40, params={"dur": 0.58}),
        SoundCue("riser", tick(tl, "art", -240), gain=0.18, params={"dur": 0.5, "f0": 170, "f1": 780}),
        SoundCue("whoosh", tick(tl, "map", -50), gain=0.28, params={"dur": 0.52, "f0": 170, "f1": 1300}),
        *[SoundCue("pop", tick(tl, "map", 220 + i * 55), gain=0.16, params={"freq": 420 + i * 45}) for i in range(0, 11, 2)],
        SoundCue("riser", tick(tl, "art", -260), gain=0.20, params={"dur": 0.55, "f0": 160, "f1": 820}),
        SoundCue("impact", tick(tl, "art", -10), gain=0.42, params={"dur": 0.6}),
        SoundCue("sparkle", tick(tl, "art", 240), gain=0.24, params={"dur": 0.9, "seed": 14}),
        SoundCue("ping", tick(tl, "rings", 20), gain=0.22, params={"freq": 1046.5}),
        SoundCue("ping", tick(tl, "rings", 160), gain=0.22, params={"freq": 1174.7}),
        SoundCue("ping", tick(tl, "rings", 300), gain=0.22, params={"freq": 1318.5}),
        *[SoundCue("chime", tick(tl, "cards", 180 + i * 110), gain=0.20, params={"freq": (659.25, 698.46, 783.99)[i], "dur": 1.1}) for i in range(3)],
    ]
    hold = 1650
    slide_sound(s, tl, cues, "n12_wagram", 92.5, hold, pad_gain=0.115, pad_chord=(1.0, 1.5, 2.0, 2.5, 3.0))
    s.transition("fade", duration_ms=500, advance_after=hold)
    s.notes("WAGRAM & HIGH NOON. Aspern-Essling (21–22 May 1809) was Napoleon's first major battlefield defeat; he regrouped, crossed the Danube again and defeated Archduke Charles at Wagram (5–6 July 1809) in a huge, costly battle. "
            "Treaty of Schönbrunn 14 Oct 1809: Austria ceded territory (e.g. Salzburg, Galicia, Illyrian provinces) and joined the Continental System; Napoleon married Archduchess Marie Louise in 1810. Around 1810 the French Empire and its satellite states reached their greatest extent, though Spain was in revolt and Britain remained at war.\n\n"
            "Europe map is an original schematic, not to scale.\n\n" + credits_note("wagram"))


# ===========================================================================
# SLIDE 13 — BORODINO (7 SEP 1812)
# ===========================================================================
def slide_borodino(deck: Deck) -> None:
    s = deck.add_slide()
    add_bg(s, "borodino")
    kicker(s, "ACT III  ·  THE FALL  /  7 SEPTEMBER 1812")
    s.text("Borodino.", 0.82, 0.76, 5.6, 0.82, size=48, bold=True, font=TH.font_display, color=GOLD2, name="head1")
    s.text("The gate to Moscow.", 0.85, 1.48, 5.6, 0.44, size=25.5, italic=True, font=TH.font_display, color=TEXT, name="head2")
    s.text("On 7 September 1812, west of Moscow, Napoleon finally forced Kutuzov to fight. More than 250,000 men collided "
           "in a day of frontal slaughter. The French held the field; the Russian army survived — and Moscow was a hollow prize.",
           0.86, 2.04, 5.70, 0.98, size=13.2, color=MUTED, line_spacing=1.18, name="lead")
    # right art
    add_art(s, "borodino", 6.95, 1.04, 5.45, "art_borodino")
    pill(s, "BORODINO  ·  LEJEUNE, 1822", 7.16, 5.10, 2.38, 0.27, GOLD, "cap_borodino", size=7.8, color=GOLD2)
    s.text("Kutuzov's army was wounded, not destroyed. Moscow could be occupied, but it could not be governed — or fed.",
           6.98, 5.66, 5.34, 0.86, size=15.0, italic=True, font=TH.font_display, color=GOLD2, line_spacing=1.08, name="pull")
    # three beats
    beats = [
        ("7 SEP 1812", "BORODINO", "Brutal assaults on fleches and redoubts; perhaps 70,000–80,000 casualties combined (est.).", GOLD2),
        ("14 SEP 1812", "MOSCOW", "The city is abandoned and burns. Alexander refuses to negotiate; the army slips away south.", GOLD),
        ("19 OCT 1812", "RETREAT", "Five weeks in a burnt capital; winter and hunger turn a gamble into catastrophe.", "#F0A39C"),
    ]
    for i, (date, title, body, col) in enumerate(beats):
        y = 3.26 + i * 0.68
        s.ellipse(1.88, y + 0.06, 0.10, 0.10, fill=col, name=f"bdot{i+1}", glow={"radius": 5, "color": col, "alpha": 0.6})
        s.text(date, 0.86, y, 0.98, 0.22, size=8.5, bold=True, font=TH.font_mono, color=col, char_spacing=0.9, name=f"bdate{i+1}")
        s.text(title, 2.06, y - 0.025, 1.42, 0.28, size=14.0, bold=True, font=TH.font_display, color=TEXT, name=f"btitle{i+1}")
        s.text(body, 3.46, y - 0.025, 3.08, 0.42, size=9.5, color=MUTED, line_spacing=1.06, name=f"bbody{i+1}")
        if i < 2:
            s.line(2.06, y + 0.58, 6.52, y + 0.58, color=TEXT, width=0.6, alpha=0.10, name=f"bsep{i+1}")
    # stat tiles
    tiles = [("250,000+", "MEN ENGAGED (EST.)", GOLD2), ("~70–80k", "COMBINED CASUALTIES (EST.)", "#F0A39C"), ("5 WEEKS", "IN A BURNT MOSCOW", GOLD)]
    for i, (val, lab, col) in enumerate(tiles):
        x = 0.85 + i * 1.97
        s.rect(x, 5.36, 1.86, 0.78, fill=SURF, alpha=0.94, line=col, line_alpha=0.42, line_width=0.7, radius=0.15,
               gradient=[(0.0, mix(SURF, col, 0.09)), (1.0, "#0A1018")], name=f"tile{i+1}")
        s.text(val, x + 0.14, 5.44, 1.60, 0.36, size=19.5, bold=True, font=TH.font_display, color=TEXT, name=f"tval{i+1}")
        s.text(lab, x + 0.14, 5.82, 1.64, 0.20, size=6.8 if i == 1 else 7.2, bold=True, font=TH.font_mono, color=col,
               char_spacing=0.2 if i == 1 else 0.7, name=f"tlab{i+1}")
    s.text("Kutuzov lost the field, kept his army — and won the campaign.", 0.86, 6.36, 5.75, 0.32, size=11.8,
           italic=True, font=TH.font_display, color=GOLD2, name="footnote")
    footer(s, "BORODINO  ·  7 SEPTEMBER 1812  ·  RUSSIA", "13", GOLD)

    tl = s.animate(auto=True)
    kin(tl)
    tl.after_prev("head1", "wipe", direction="up", duration=540, ease="out", label="head1")
    tl.with_prev("head2", "wipe", direction="right", duration=540, delay=90, ease="out", label="head2")
    tl.with_prev("lead", "fade", duration=420, delay=200)
    tl.after_prev("art_borodino", "wipe", direction="left", duration=820, ease="inout", label="art")
    tl.with_prev("art_borodino", "path", dx=-0.004, duration=950, ease="inout")
    tl.with_prev("cap_borodino", "fade", duration=280, delay=500)
    tl.with_prev("pull", "fade", duration=380, delay=600)
    for i in range(3):
        tl.after_prev(f"bdot{i+1}", "zoom", duration=200, ease="out", label=f"beat{i+1}")
        tl.with_prev(f"bdate{i+1}", "wipe", direction="right", duration=260, delay=30, ease="out")
        tl.with_prev(f"btitle{i+1}", "fade", duration=240, delay=60)
        tl.with_prev(f"bbody{i+1}", "fade", duration=280, delay=100)
        if i < 2:
            tl.with_prev(f"bsep{i+1}", "wipe", direction="right", duration=260, delay=140)
    stagger(tl, ["tile1", "tile2", "tile3"], "fly", after=True, direction="bottom", duration=440, stagger_ms=110, label="tiles")
    tl.with_prev(["tval1", "tval2", "tval3"], "zoom", duration=260, stagger=110, delay=120, ease="out")
    tl.with_prev(["tlab1", "tlab2", "tlab3"], "fade", duration=220, stagger=110, delay=170)
    tl.after_prev("footnote", "fade", duration=360, label="fine")
    foot_in(tl)

    cues = [
        SoundCue("bass_drop", tick(tl, "head1", -20), gain=0.34, params={"dur": 1.2, "f0": 92, "f1": 46}),
        SoundCue("riser", 0, gain=0.20, params={"dur": 1.05, "f0": 100, "f1": 540}),
        SoundCue("impact", tick(tl, "art", -10), gain=0.46, params={"dur": 0.7}),
        SoundCue("thud", tick(tl, "art", 420), gain=0.28, params={"dur": 0.32, "freq": 58}),
        SoundCue("thud", tick(tl, "beat1", 40), gain=0.30, params={"dur": 0.3, "freq": 74}),
        SoundCue("thud", tick(tl, "beat2", 40), gain=0.28, params={"dur": 0.3, "freq": 66}),
        SoundCue("whoosh", tick(tl, "beat3", -40), gain=0.24, params={"dur": 0.45, "f0": 180, "f1": 900}),
        *[SoundCue("pop", tick(tl, "tiles", 30 + i * 110), gain=0.28, params={"freq": 340 + i * 70}) for i in range(3)],
        SoundCue("bass_drop", tick(tl, "fine", -30), gain=0.20, params={"dur": 0.9, "f0": 82, "f1": 49}),
        SoundCue("chime", tick(tl, "fine", 160), gain=0.24, params={"freq": 523.25, "dur": 1.3}),
    ]
    hold = 1650
    slide_sound(s, tl, cues, "n13_borodino", 65.41, hold, pad_gain=0.115, pad_chord=(1.0, 1.5, 2.0, 2.5))
    s.transition("fade", duration_ms=500, advance_after=hold)
    s.notes("BORODINO — 7 Sept 1812. Napoleon's Grande Armée (reinforced, roughly 125,000–135,000) fought Kutuzov's Russian army (roughly 150,000 including militia) near Borodino/Mozhaisk. "
            "The French took the field but failed to destroy the Russian army; combined casualties were enormous (commonly estimated ~70,000–80,000, with variations). "
            "Moscow was occupied 14 Sept 1812, burned, and abandoned by Napoleon 19 Oct 1812; the retreat began. Figures are approximate estimates.\n\n"
            + credits_note("borodino"))


# ===========================================================================
# SLIDE 14 — BEREZINA & THE RETREAT (NOV 1812)
# ===========================================================================
def slide_berezina(deck: Deck) -> None:
    s = deck.add_slide()
    add_bg(s, "berezina")
    kicker(s, "ACT III  ·  THE FALL  /  26–29 NOVEMBER 1812")
    s.text("Berezina.", 0.82, 0.76, 5.0, 0.80, size=48, bold=True, font=TH.font_display, color=GOLD2, name="head1")
    s.text("The last crossing.", 0.85, 1.48, 5.2, 0.44, size=25, italic=True, font=TH.font_display, color=TEXT, name="head2")
    s.text("What remained of the Grande Armée reached the Berezina in late November: perhaps 50,000 still under arms, "
           "trailed by tens of thousands of stragglers, wounded and civilians (estimates). Engineers bridged the icy river "
           "under fire; the rear guard held; then the bridges burned.",
           0.86, 2.02, 5.34, 1.24, size=12.9, color=MUTED, line_spacing=1.17, name="lead")
    # left art
    add_art(s, "berezina", 0.85, 3.52, 4.35, "art_berezina")
    pill(s, "BERÉZINA  ·  SUCHODOLSKI", 1.02, 6.40, 2.32, 0.27, STEEL, "cap_berezina", size=7.8, color="#DCE8F8")
    # map panel
    MX, MY, MW, MH = 6.38, 1.02, 6.10, 4.575
    s.image(MAPS / "map_russia.png", MX, MY, MW, MH, name="map",
            shadow={"blur": 24, "dist": 10, "dir": 90, "alpha": 0.42, "color": "#000000"})

    def MP(x: float, y: float) -> tuple[float, float]:
        return MX + x * MW, MY + y * MH

    def MK(key: str) -> tuple[float, float]:
        x, y = RUSSIA_NODES[key]
        return MP(x, y)

    # advance route
    adv_pairs = []
    for i, (a, b) in enumerate(RUSSIA_ADVANCE):
        adv_pairs.append(add_route(s, *MK(a), *MK(b), GOLD, f"adv{i+1}", width=2.4, halo=True))
    adv_keys = ["kovno", "vilna", "vitebsk", "smolensk", "borodino", "moscow"]
    adv_pts = [MK(k) for k in adv_keys]
    path_adv = path_polyline([((px - adv_pts[0][0]) / SW, (py - adv_pts[0][1]) / SH) for px, py in adv_pts])
    s.ellipse(adv_pts[0][0] - 0.08, adv_pts[0][1] - 0.08, 0.16, 0.16, fill=GOLD2, name="spark_adv",
              glow={"radius": 12, "color": GOLD2, "alpha": 0.9})
    # retreat route (dashed crimson, slightly offset so both lines read)
    ret_pairs = []
    ret_pts = [MP(x, y) for x, y in RUSSIA_RETREAT]
    for i in range(len(ret_pts) - 1):
        x1, y1 = ret_pts[i]
        x2, y2 = ret_pts[i + 1]
        ret_pairs.append(add_route(s, x1, y1, x2, y2, CRIM, f"ret{i+1}", width=2.0, halo=True, dash="dash"))
    path_ret = path_polyline([((px - ret_pts[0][0]) / SW, (py - ret_pts[0][1]) / SH) for px, py in ret_pts])
    s.ellipse(ret_pts[0][0] - 0.075, ret_pts[0][1] - 0.075, 0.15, 0.15, fill="#F08A82", name="spark_ret",
              glow={"radius": 11, "color": CRIM, "alpha": 0.9})
    # markers / rings
    mx, my = MK("moscow")
    bx, by = MK("borodino")
    zx, zy = MK("berezina")
    s.ellipse(mx - 0.22, my - 0.22, 0.44, 0.44, fill=None, line=GOLD2, line_width=1.3, line_alpha=0.75, name="mk_moscow",
              glow={"radius": 8, "color": GOLD2, "alpha": 0.5})
    s.ellipse(bx - 0.14, by - 0.14, 0.28, 0.28, fill=None, line=GOLD, line_width=1.2, line_alpha=0.75, name="mk_borodino")
    s.ellipse(zx - 0.25, zy - 0.25, 0.50, 0.50, fill=None, line="#F08A82", line_width=1.6, line_alpha=0.85, name="mk_berezina",
              glow={"radius": 9, "color": CRIM, "alpha": 0.6})
    # three info tiles under the map
    tiles = [
        ("JUNE 1812", "~600,000 cross the Niemen (est., incl. allies).", GOLD),
        ("SEP 1812", "Moscow occupied — and burning.", GOLD2),
        ("NOV 1812", "Berezina crossed; a fragment survives.", "#F0A39C"),
    ]
    for i, (title, body, col) in enumerate(tiles):
        x = 6.38 + i * 2.06
        s.rect(x, 5.76, 1.98, 0.94, fill=SURF, alpha=0.94, line=col, line_alpha=0.42, line_width=0.7, radius=0.15,
               gradient=[(0.0, mix(SURF, col, 0.09)), (1.0, "#0A1018")], name=f"tile{i+1}")
        s.text(title, x + 0.15, 5.86, 1.72, 0.22, size=8.1, bold=True, font=TH.font_mono, color=col, char_spacing=1.1, name=f"ttitle{i+1}")
        s.text(body, x + 0.15, 6.10, 1.70, 0.50, size=9.4, color=TEXT, line_spacing=1.06, name=f"tbody{i+1}")
    footer(s, "THE RUSSIAN CAMPAIGN  ·  1812  ·  NIEMEN TO MOSCOW AND BACK", "14", GOLD)

    tl = s.animate(auto=True)
    kin(tl)
    tl.after_prev("head1", "wipe", direction="up", duration=540, ease="out", label="head1")
    tl.with_prev("head2", "wipe", direction="right", duration=540, delay=90, ease="out", label="head2")
    tl.with_prev("lead", "fade", duration=420, delay=200)
    # map + art + advance route together
    tl.after_prev("map", "fade", duration=640, ease="out", label="map")
    tl.with_prev("art_berezina", "fly", direction="left", duration=600, delay=60, ease="out", label="art")
    tl.with_prev("art_berezina", "path", dx=0.004, dy=-0.003, duration=950, delay=60, ease="inout")
    tl.with_prev("cap_berezina", "fade", duration=280, delay=430)
    adv_names = [n for pair in adv_pairs for n in pair]
    tl.with_prev(adv_names, "wipe", direction="right", duration=300, stagger=48, delay=200, ease="out", label="advance")
    tl.with_prev("spark_adv", "zoom", duration=180, delay=180, ease="out")
    tl.with_prev("spark_adv", "path", path=path_adv, duration=1000, delay=180, ease="inout", label="spark_adv")
    tl.with_prev("mk_moscow", "zoom", duration=260, delay=1040, ease="out")
    tl.with_prev("mk_borodino", "zoom", duration=220, delay=900, ease="out")
    # retreat
    ret_names = [n for pair in ret_pairs for n in pair]
    stagger(tl, ret_names, "wipe", after=True, direction="left", duration=300, stagger_ms=45, delay=80, label="retreat")
    tl.with_prev("spark_ret", "zoom", duration=180, delay=70, ease="out")
    tl.with_prev("spark_ret", "path", path=path_ret, duration=1120, delay=70, ease="inout", label="spark_ret")
    tl.with_prev("mk_berezina", "zoom", duration=280, delay=860, ease="out", label="berezina_mark")
    tl.with_prev("mk_berezina", "pulse", duration=220, repeat=1.0, delay=1160)
    # info tiles
    stagger(tl, ["tile1", "tile2", "tile3"], "fly", after=True, direction="bottom", duration=440, stagger_ms=110, label="tiles")
    tl.with_prev(["ttitle1", "ttitle2", "ttitle3"], "fade", duration=200, stagger=110, delay=130)
    tl.with_prev(["tbody1", "tbody2", "tbody3"], "fade", duration=260, stagger=110, delay=180)
    foot_in(tl)

    cues = [
        SoundCue("whoosh", tick(tl, "head1", -50), gain=0.24, params={"dur": 0.48, "f0": 140, "f1": 700}),
        SoundCue("bass_drop", tick(tl, "head1", -20), gain=0.32, params={"dur": 1.1, "f0": 86, "f1": 44}),
        SoundCue("whoosh", tick(tl, "map", -50), gain=0.28, params={"dur": 0.52, "f0": 160, "f1": 1250}),
        SoundCue("whoosh", tick(tl, "art", -50), gain=0.24, params={"dur": 0.5, "f0": 150, "f1": 1100, "seed": 9}),
        SoundCue("whoosh", tick(tl, "advance", -20), gain=0.22, params={"dur": 0.42, "f0": 260, "f1": 1400}),
        SoundCue("thud", tick(tl, "spark_adv", 540), gain=0.22, params={"dur": 0.26, "freq": 78}),
        SoundCue("riser", tick(tl, "retreat", -220), gain=0.22, params={"dur": 0.55, "f0": 120, "f1": 480}),
        SoundCue("whoosh", tick(tl, "retreat", -30), gain=0.26, params={"dur": 0.52, "f0": 300, "f1": 900, "seed": 11}),
        SoundCue("bass_drop", tick(tl, "spark_ret", 520), gain=0.32, params={"dur": 1.0, "f0": 82, "f1": 42}),
        SoundCue("impact", tick(tl, "berezina_mark", 20), gain=0.40, params={"dur": 0.58}),
        *[SoundCue("pop", tick(tl, "tiles", 30 + i * 110), gain=0.26, params={"freq": 330 + i * 70}) for i in range(3)],
        SoundCue("chime", tick(tl, "tiles", 400), gain=0.22, params={"freq": 523.25, "dur": 1.2}),
    ]
    hold = 1650
    slide_sound(s, tl, cues, "n14_berezina", 55.0, hold, pad_gain=0.12, pad_chord=(1.0, 1.5, 2.0, 2.5))
    s.transition("fade", duration_ms=500, advance_after=hold)
    s.notes("BEREZINA — 26–29 Nov 1812. After abandoning Moscow (19 Oct) the Grande Armée retreated west; at the Berezina River near Borisov, engineers built bridges under fire while rear-guard forces (Oudinot, Victor, Ney) held off the Russians. "
            "Thousands of stragglers, wounded and civilians were trapped when the bridges were burned. Estimates of strength/casualties vary widely; commonly ~49,000–50,000 combatants plus tens of thousands of stragglers, with only a fraction still in the ranks afterwards.\n\n"
            "Map is an original schematic, not to scale.\n\n" + credits_note("berezina"))


# ===========================================================================
# SLIDE 15 — LEIPZIG (16–19 OCT 1813)
# ===========================================================================
def slide_leipzig(deck: Deck) -> None:
    s = deck.add_slide()
    add_bg(s, "leipzig")
    kicker(s, "ACT III  ·  THE FALL  /  16–19 OCTOBER 1813")
    s.text("Leipzig.", 0.82, 0.76, 2.70, 0.80, size=46, bold=True, font=TH.font_display, color=GOLD2, name="head1")
    s.text("The Battle of Nations.", 3.62, 0.84, 8.7, 0.66, size=36, italic=True, font=TH.font_display, color=TEXT, name="head2")
    s.text("The largest battle Europe had yet seen: Napoleon's shrinking empire against Russia, Prussia, Austria, Sweden and Britain.",
           0.86, 1.52, 11.6, 0.34, size=13.2, color=MUTED, name="sub")
    add_art(s, "leipzig", 0.88, 1.96, 11.57, "art_leipzig")
    pill(s, "LEIPZIG  ·  VLADIMIR MOSHKOV, 1815", 1.08, 4.94, 2.84, 0.27, GOLD, "cap_leipzig", size=7.8, color=GOLD2)
    # four cards
    CY0, CH, CW = 5.56, 1.28, 2.77
    xs = [0.90 + i * 2.91 for i in range(4)]
    # card 1: odds bars
    x = xs[0]
    s.rect(x, CY0, CW, CH, fill=SURF, alpha=0.95, line=GOLD, line_alpha=0.40, line_width=0.7, radius=0.16,
           gradient=[(0.0, "#1A1710"), (1.0, "#0A1018")], name="ocard1")
    s.rect(x + 0.18, CY0 + 0.17, 0.45, 0.05, fill=GOLD, radius=0.025, name="obar1")
    s.text("THE ODDS  ·  EST.", x + 0.18, CY0 + 0.26, 2.2, 0.20, size=7.8, bold=True, font=TH.font_mono, color=GOLD2, char_spacing=1.0, name="olab1")
    s.text("FRENCH", x + 0.18, CY0 + 0.48, 1.0, 0.18, size=7.2, bold=True, font=TH.font_mono, color=GOLD, char_spacing=0.9, name="bar_lab_fr")
    s.text("~190k", x + 1.65, CY0 + 0.44, 0.94, 0.22, size=8.4, bold=True, font=TH.font_mono, color=TEXT, align="right", name="bar_val_fr")
    s.rect(x + 0.18, CY0 + 0.66, 2.41, 0.11, fill="#0A1119", line=GOLD, line_alpha=0.22, line_width=0.5, radius=0.055, name="bar_track_fr")
    s.rect(x + 0.18, CY0 + 0.66, 2.41 * 190 / 400, 0.11, fill=GOLD, radius=0.055, name="bar_fr",
           glow={"radius": 5, "color": GOLD, "alpha": 0.45})
    s.text("ALLIES", x + 0.18, CY0 + 0.85, 1.2, 0.18, size=7.2, bold=True, font=TH.font_mono, color=STEEL, char_spacing=0.9, name="bar_lab_al")
    s.text("~380k+", x + 1.65, CY0 + 0.81, 0.94, 0.22, size=8.4, bold=True, font=TH.font_mono, color=TEXT, align="right", name="bar_val_al")
    s.rect(x + 0.18, CY0 + 1.03, 2.41, 0.11, fill="#0A1119", line=STEEL, line_alpha=0.22, line_width=0.5, radius=0.055, name="bar_track_al")
    s.rect(x + 0.18, CY0 + 1.03, 2.41 * 380 / 400, 0.11, fill=STEEL, radius=0.055, name="bar_al",
           glow={"radius": 5, "color": STEEL, "alpha": 0.45})
    # cards 2-4
    cards = [
        ("THE TURN", "16–18 OCT", "Three days of battle. Saxon troops change sides mid-fight; Allied reserves keep arriving.", GOLD2, "ocard2"),
        ("19 OCT", "The retreat", "A bridge is blown early, cutting off the rear guard; the French fall back toward the Rhine.", "#F0A39C", "ocard3"),
        ("THE AFTERMATH", "Germany is lost", "The Confederation of the Rhine collapses; Napoleon's German empire is gone.", STEEL, "ocard4"),
    ]
    for j, (lab, big, body, col, nm) in enumerate(cards):
        x = xs[j + 1]
        s.rect(x, CY0, CW, CH, fill=SURF, alpha=0.95, line=col, line_alpha=0.40, line_width=0.7, radius=0.16,
               gradient=[(0.0, mix(SURF, col, 0.10)), (1.0, "#0A1018")], name=nm)
        s.rect(x + 0.18, CY0 + 0.17, 0.45, 0.05, fill=col, radius=0.025, name=f"obar{j+2}")
        s.text(lab, x + 0.18, CY0 + 0.26, 2.3, 0.20, size=7.8, bold=True, font=TH.font_mono, color=col, char_spacing=1.0, name=f"olab{j+2}")
        s.text(big, x + 0.18, CY0 + 0.45, 2.40, 0.30, size=17.2, bold=True, font=TH.font_display, color=TEXT, name=f"otitle{j+2}")
        s.text(body, x + 0.18, CY0 + 0.78, 2.40, 0.42, size=9.2, color=MUTED, line_spacing=1.08, name=f"obody{j+2}")
    footer(s, "LEIPZIG  ·  16–19 OCTOBER 1813  ·  SAXONY", "15", GOLD)

    tl = s.animate(auto=True)
    kin(tl)
    tl.after_prev("head1", "wipe", direction="up", duration=520, ease="out", label="head1")
    tl.with_prev("head2", "wipe", direction="right", duration=560, delay=100, ease="out", label="head2")
    tl.with_prev("sub", "fade", duration=400, delay=220)
    tl.after_prev("art_leipzig", "wipe", direction="right", duration=920, ease="inout", label="art")
    tl.with_prev("art_leipzig", "path", dx=-0.004, duration=1000, ease="inout")
    tl.with_prev("cap_leipzig", "fade", duration=280, delay=620)
    stagger(tl, ["ocard1", "ocard2", "ocard3", "ocard4"], "fly", after=True, direction="bottom", duration=460, stagger_ms=110, label="cards")
    for j in range(4):
        d = j * 110
        tl.with_prev(f"obar{j+1}", "wipe", direction="right", duration=220, delay=100 + d)
        tl.with_prev(f"olab{j+1}", "fade", duration=200, delay=120 + d)
    tl.with_prev(["otitle2", "otitle3", "otitle4"], "wipe", direction="right", duration=300, stagger=110, delay=180, ease="out")
    tl.with_prev(["obody2", "obody3", "obody4"], "fade", duration=260, stagger=110, delay=240)
    tl.after_prev("bar_fr", "wipe", direction="right", duration=460, ease="out", label="bars")
    tl.with_prev("bar_val_fr", "fade", duration=240, delay=20)
    tl.with_prev("bar_track_fr", "fade", duration=220, delay=0)
    tl.with_prev("bar_lab_fr", "fade", duration=200, delay=20)
    tl.with_prev("bar_al", "wipe", direction="right", duration=540, delay=140, ease="out")
    tl.with_prev("bar_val_al", "fade", duration=240, delay=160)
    tl.with_prev("bar_track_al", "fade", duration=220, delay=130)
    tl.with_prev("bar_lab_al", "fade", duration=200, delay=140)
    tl.with_prev("bar_fr", "pulse", duration=220, repeat=1.0, delay=760)
    tl.with_prev("bar_al", "pulse", duration=220, repeat=1.0, delay=820)
    # tracks are needed before bars: make them visible at start of the bar block
    # (they are faint outlines; fading them with delay 0 matches the fill reveal)
    foot_in(tl)

    cues = [
        SoundCue("riser", 0, gain=0.22, params={"dur": 1.0, "f0": 110, "f1": 660}),
        SoundCue("impact", tick(tl, "head1", -10), gain=0.46, params={"dur": 0.7}),
        SoundCue("whoosh", tick(tl, "art", -60), gain=0.30, params={"dur": 0.6, "f0": 150, "f1": 1200}),
        SoundCue("thud", tick(tl, "cards", 280), gain=0.30, params={"dur": 0.32, "freq": 74}),
        SoundCue("thud", tick(tl, "cards", 420), gain=0.28, params={"dur": 0.32, "freq": 66}),
        SoundCue("thud", tick(tl, "cards", 540), gain=0.28, params={"dur": 0.32, "freq": 60}),
        *[SoundCue("ping", tick(tl, "cards", 160 + i * 110), gain=0.18, params={"freq": 700 + i * 110}) for i in range(4)],
        SoundCue("whoosh", tick(tl, "bars", -40), gain=0.24, params={"dur": 0.4, "f0": 240, "f1": 1500}),
        SoundCue("bass_drop", tick(tl, "bars", 420), gain=0.26, params={"dur": 1.0, "f0": 92, "f1": 48}),
        SoundCue("chime", tick(tl, "bars", 720), gain=0.24, params={"freq": 440.0, "dur": 1.4}),
    ]
    hold = 1650
    slide_sound(s, tl, cues, "n15_leipzig", 73.42, hold, pad_gain=0.115, pad_chord=(1.0, 1.5, 2.0, 2.5))
    s.transition("fade", duration_ms=500, advance_after=hold)
    s.notes("LEIPZIG — 16–19 Oct 1813, the 'Battle of Nations'. Coalition: Russia, Prussia, Austria, Sweden (plus German contingents; Britain allied). "
            "Approximate estimates vary widely: French ~160,000–190,000; Allies ~370,000–430,000. Saxon troops defected mid-battle; a bridge was blown prematurely during the retreat, trapping part of the rear guard. "
            "French retreated across the Rhine; Confederation of the Rhine dissolved; Napoleon's German empire ended.\n\n"
            + credits_note("leipzig"))


# ===========================================================================
# SLIDE 16 — 1814: MONTMIRAIL & PARIS
# ===========================================================================
def slide_1814(deck: Deck) -> None:
    s = deck.add_slide()
    add_bg(s, "france")
    kicker(s, "ACT III  ·  THE FALL  /  1814")
    s.text("The eagle's last flight.", 0.82, 0.78, 11.8, 0.72, size=42, bold=True, font=TH.font_display, color=TEXT, name="head")
    s.text("France invaded, Paris lost, the Emperor abdicates — but not before one final blaze of genius.",
           0.86, 1.48, 11.6, 0.34, size=13.4, color=MUTED, name="sub")
    # Montmirail + Paris cards
    add_art(s, "montmirail", 0.85, 2.08, 5.85, "art_montmirail")
    pill(s, "MONTMIRAIL  ·  HORACE VERNET, 1822", 1.02, 5.56, 2.66, 0.27, GOLD, "cap_montmirail", size=7.7, color=GOLD2)
    add_art(s, "paris", 5.42, 4.10, 3.00, "art_paris")
    pill(s, "PARIS  ·  30 MARCH 1814", 5.58, 6.02, 1.68, 0.27, GOLD, "cap_paris", size=7.6, color=GOLD2)
    s.text("The Six Days' Campaign: Champaubert, Montmirail, Château-Thierry, Vauchamps — four French victories in six days (10–15 Feb 1814).",
           0.86, 6.12, 4.42, 0.52, size=9.7, color=MUTED, line_spacing=1.12, name="fine")
    # right column
    s.text("After Leipzig the Sixth Coalition invades France. With a handful of raw recruits and exhausted veterans, Napoleon "
           "fights a dazzling campaign — then runs out of time and space.",
           8.68, 2.10, 3.76, 0.96, size=12.5, color=MUTED, line_spacing=1.17, name="lead")
    steps = [
        ("11 FEB 1814", "MONTMIRAIL", "Napoleon splits Blücher's scattered corps and destroys a Russian division.", GOLD2),
        ("30–31 MAR 1814", "PARIS FALLS", "The capital capitulates to the Coalition; Talleyrand turns to the Bourbons.", GOLD),
        ("6 APR 1814", "ABDICATION", "At Fontainebleau Napoleon abdicates; the Treaty of Fontainebleau exiles him to Elba.", "#F0A39C"),
        ("4 MAY 1814", "ELBA", "He arrives on the island; the Congress of Vienna meets that September.", STEEL),
    ]
    s.line(8.80, 3.20, 8.80, 6.42, color=GOLD, width=1.0, alpha=0.32, name="rail")
    for i, (date, title, body, col) in enumerate(steps):
        y = 3.14 + i * 0.81
        s.ellipse(8.705, y + 0.025, 0.19, 0.19, fill=BG0, line=col, line_width=1.3, name=f"node{i+1}",
                  glow={"radius": 6, "color": col, "alpha": 0.55})
        s.ellipse(8.755, y + 0.075, 0.09, 0.09, fill=col, name=f"nodec{i+1}")
        s.text(date, 9.04, y - 0.04, 2.0, 0.20, size=8.2, bold=True, font=TH.font_mono, color=col, char_spacing=1.1, name=f"sdate{i+1}")
        s.text(title, 9.04, y + 0.13, 3.1, 0.26, size=14.4, bold=True, font=TH.font_display, color=TEXT, name=f"stitle{i+1}")
        s.text(body, 9.04, y + 0.39, 3.38, 0.38, size=9.0, color=MUTED, line_spacing=1.04, name=f"sbody{i+1}")
    footer(s, "THE CAMPAIGN OF FRANCE  ·  1814  ·  MONTMIRAIL, PARIS, FONTAINEBLEAU", "16", GOLD)

    tl = s.animate(auto=True)
    kin(tl)
    tl.after_prev("head", "wipe", direction="up", duration=560, ease="out", label="head")
    tl.with_prev("sub", "fade", duration=400, delay=160)
    tl.after_prev("art_montmirail", "zoom", duration=760, ease="out", label="art")
    tl.with_prev("art_montmirail", "path", dx=-0.003, dy=-0.004, duration=900, ease="inout")
    tl.with_prev("cap_montmirail", "fade", duration=280, delay=420)
    tl.after_prev("art_paris", "fly", direction="bottom", duration=560, ease="out", label="paris")
    tl.with_prev("cap_paris", "fade", duration=280, delay=360)
    tl.with_prev("fine", "fade", duration=320, delay=240)
    tl.after_prev("rail", "wipe", direction="down", duration=640, ease="out", label="rail")
    tl.with_prev("lead", "fade", duration=360, delay=60)
    tl.with_prev(["node1", "node2", "node3", "node4"], "zoom", duration=240, stagger=175, delay=70, ease="out")
    tl.with_prev(["nodec1", "nodec2", "nodec3", "nodec4"], "zoom", duration=180, stagger=175, delay=100)
    tl.with_prev(["sdate1", "sdate2", "sdate3", "sdate4"], "fade", duration=200, stagger=175, delay=110)
    tl.with_prev(["stitle1", "stitle2", "stitle3", "stitle4"], "wipe", direction="right", duration=300, stagger=175, delay=140, ease="out")
    tl.with_prev(["sbody1", "sbody2", "sbody3", "sbody4"], "fade", duration=260, stagger=175, delay=190)
    foot_in(tl)

    cues = [
        SoundCue("whoosh", tick(tl, "head", -50), gain=0.24, params={"dur": 0.42, "f0": 200, "f1": 1100}),
        SoundCue("impact", tick(tl, "head", -10), gain=0.40, params={"dur": 0.58}),
        SoundCue("whoosh", tick(tl, "art", -50), gain=0.26, params={"dur": 0.5, "f0": 160, "f1": 1300}),
        SoundCue("whoosh", tick(tl, "paris", -40), gain=0.26, params={"dur": 0.46, "f0": 220, "f1": 1400, "seed": 5}),
        SoundCue("thud", tick(tl, "paris", 360), gain=0.28, params={"dur": 0.3, "freq": 64}),
        SoundCue("riser", tick(tl, "rail", -200), gain=0.16, params={"dur": 0.55, "f0": 180, "f1": 720}),
        *[SoundCue("pop", tick(tl, "rail", 100 + i * 175), gain=0.24, params={"freq": 340 + i * 70}) for i in range(4)],
        SoundCue("bass_drop", tick(tl, "rail", 560), gain=0.26, params={"dur": 1.0, "f0": 86, "f1": 46}),
        SoundCue("chime", tick(tl, "rail", 900), gain=0.22, params={"freq": 659.25, "dur": 1.3}),
    ]
    hold = 1600
    slide_sound(s, tl, cues, "n16_1814", 82.41, hold, pad_gain=0.115, pad_chord=(1.0, 1.5, 2.0, 2.5))
    s.transition("fade", duration_ms=500, advance_after=hold)
    s.notes("1814 — CAMPAIGN OF FRANCE. After Leipzig the Sixth Coalition invaded France. Six Days' Campaign (10–15 Feb 1814): French victories at Champaubert (10 Feb), Montmirail (11 Feb), Château-Thierry (12 Feb), Vauchamps (14 Feb). "
            "Paris capitulated 31 March 1814 (fighting 30 March); Napoleon abdicated 6 April 1814; Treaty of Fontainebleau 11 April; arrived on Elba 4 May 1814. Congress of Vienna convened Sept 1814.\n\n"
            + credits_note("montmirail", "paris"))


# ===========================================================================
# SLIDE 17 — WATERLOO (18 JUNE 1815) — full-bleed frame-rendered video
# ===========================================================================
def slide_waterloo(deck: Deck) -> None:
    s = deck.add_slide()
    s.video(MOTION / "waterloo_storm.mp4", 0, 0, SW, SH, autoplay=True, loop=True, volume=0.0, name="bg_video")
    kicker(s, "THE FINAL ACT  ·  18 JUNE 1815", GOLD, x=0.92, y=0.52, w=6.0)
    s.text("Waterloo.", 0.82, 0.72, 6.2, 1.14, size=68, bold=True, font=TH.font_display, color=WHITE, name="head")
    s.text("The Hundred Days end in a single afternoon.", 0.88, 1.80, 6.3, 0.38, size=19.2, italic=True,
           font=TH.font_display, color=GOLD2, name="sub")
    s.text("Napoleon returns from Elba in March 1815 and marches on Paris. For one hundred days the empire rises again. "
           "It ends on a ridge in Belgium, where mud, rain and the Prussians decide the day.",
           0.90, 2.28, 5.20, 0.94, size=13.3, color=TEXT, line_spacing=1.18, name="body")
    armies = [
        ("FRENCH  ·  ARMÉE DU NORD", "Napoleon ~72,000  ·  Grouchy detached with ~33,000 to hold the Prussians.", GOLD, GOLD2),
        ("COALITION  ·  WELLINGTON & BLÜCHER", "Wellington ~68,000  ·  Blücher's ~50,000 Prussians arrive late afternoon.", STEEL, "#DCE8F8"),
    ]
    for i, (lab, txt, col, tcol) in enumerate(armies):
        y = 3.48 + i * 0.64
        s.rect(0.90, y, 5.22, 0.56, fill=BG0, alpha=0.74, line=col, line_alpha=0.55, line_width=0.8, radius=0.16, name=f"army{i+1}")
        s.rect(0.90, y + 0.10, 0.07, 0.36, fill=col, radius=0.035, name=f"army_strip{i+1}")
        s.text(lab, 1.12, y + 0.075, 4.7, 0.20, size=8.2, bold=True, font=TH.font_mono, color=tcol, char_spacing=1.2, name=f"army_lab{i+1}")
        s.text(txt, 1.12, y + 0.28, 4.78, 0.22, size=9.3, color=TEXT, name=f"army_txt{i+1}")
    moments = [
        ("16 JUN", "Ligny & Quatre Bras: Napoleon beats Blücher but fails to destroy him; Wellington holds.", GOLD, "16 JUN"),
        ("18 JUN", "French assaults fail; the Prussians break the flank; the Imperial Guard recoils.", GOLD2, "18 JUN"),
        ("22 JUN", "Second abdication. Exile to Saint Helena — the Hundred Days are over.", "#F0A39C", "22 JUN"),
    ]
    for i, (date, body, col, lab) in enumerate(moments):
        x = 0.90 + i * 1.79
        s.rect(x, 4.94, 1.69, 0.92, fill=BG0, alpha=0.72, line=col, line_alpha=0.46, line_width=0.7, radius=0.15, name=f"mom{i+1}")
        s.text(date, x + 0.15, 5.04, 1.40, 0.24, size=10.8, bold=True, font=TH.font_mono, color=col, char_spacing=1.0, name=f"mom_date{i+1}")
        s.text(body, x + 0.15, 5.30, 1.42, 0.48, size=8.3, color=TEXT, line_spacing=1.04, name=f"mom_body{i+1}")
    # quote card on the right-hand battle painting
    s.rect(8.30, 6.34, 4.20, 0.55, fill=BG0, alpha=0.72, line=GOLD, line_alpha=0.40, line_width=0.7, radius=0.14, name="quote_bg")
    s.text("“The nearest-run thing you ever saw…” — Wellington", 8.46, 6.48, 3.90, 0.24, size=9.0,
           italic=True, font=TH.font_display, color=GOLD2, name="quote")
    s.line(0.92, 6.42, 6.18, 6.42, color=TEXT, width=0.8, alpha=0.24, name="foot_rule")
    s.text("WATERLOO  ·  18 JUNE 1815  ·  BELGIUM", 0.92, 6.50, 4.5, 0.25, size=9.2, font=TH.font_mono, color=MUTED,
           char_spacing=1.1, name="foot_left")
    s.text("17", 5.56, 6.50, 0.62, 0.25, size=9.2, bold=True, font=TH.font_mono, color=GOLD, align="right", name="foot_page")
    s.text("THE BATTLE OF WATERLOO  ·  WILLIAM SADLER II, 1815", 8.40, 7.12, 4.08, 0.20, size=7.8, font=TH.font_mono,
           color=MUTED, align="right", char_spacing=0.8, name="cap_waterloo")

    tl = s.animate(auto=True)
    kin(tl)
    tl.after_prev("head", "wipe", direction="up", duration=800, ease="out", label="head")
    tl.with_prev("sub", "wipe", direction="right", duration=640, delay=140, ease="out", label="sub")
    tl.with_prev("body", "fade", duration=460, delay=300)
    stagger(tl, ["army1", "army2"], "fly", after=True, direction="left", duration=520, stagger_ms=140, label="armies")
    for i in range(2):
        d = i * 140
        tl.with_prev(f"army_strip{i+1}", "wipe", direction="down", duration=260, delay=100 + d)
        tl.with_prev(f"army_lab{i+1}", "fade", duration=220, delay=120 + d)
        tl.with_prev(f"army_txt{i+1}", "fade", duration=260, delay=160 + d)
    stagger(tl, ["mom1", "mom2", "mom3"], "fly", after=True, direction="bottom", duration=460, stagger_ms=130, label="moments")
    tl.with_prev(["mom_date1", "mom_date2", "mom_date3"], "fade", duration=220, stagger=130, delay=120)
    tl.with_prev(["mom_body1", "mom_body2", "mom_body3"], "fade", duration=260, stagger=130, delay=170)
    tl.with_prev("mom2", "pulse", duration=220, repeat=1.0, delay=640)
    tl.after_prev("quote_bg", "fade", duration=360, label="quote")
    tl.with_prev("quote", "fade", duration=420, delay=100)
    tl.after_prev("foot_rule", "wipe", direction="right", duration=460, ease="out", label="foot")
    tl.with_prev("foot_left", "fade", duration=240, delay=60)
    tl.with_prev("foot_page", "fade", duration=240, delay=90)
    tl.with_prev("cap_waterloo", "fade", duration=280, delay=220)

    cues = [
        SoundCue("thud", 0.0, gain=0.24, params={"dur": 0.4, "freq": 46}),
        SoundCue("riser", 0, gain=0.26, params={"dur": 1.15, "f0": 95, "f1": 620}),
        SoundCue("impact", tick(tl, "head", -10), gain=0.58, params={"dur": 0.8}),
        SoundCue("whoosh", tick(tl, "sub", -70), gain=0.28, params={"dur": 0.55, "f0": 180, "f1": 1200}),
        SoundCue("whoosh", tick(tl, "armies", -50), gain=0.26, params={"dur": 0.45, "f0": 160, "f1": 1000, "seed": 14}),
        SoundCue("thud", tick(tl, "armies", 220), gain=0.30, params={"dur": 0.32, "freq": 70}),
        SoundCue("whoosh", tick(tl, "moments", -50), gain=0.26, params={"dur": 0.45, "f0": 200, "f1": 1300, "seed": 15}),
        SoundCue("impact", tick(tl, "moments", 140), gain=0.34, params={"dur": 0.5}),
        SoundCue("impact", tick(tl, "moments", 560), gain=0.38, params={"dur": 0.55}),
        SoundCue("bass_drop", tick(tl, "moments", 760), gain=0.30, params={"dur": 1.2, "f0": 86, "f1": 42}),
        SoundCue("chime", tick(tl, "quote", 80), gain=0.26, params={"freq": 523.25, "dur": 1.5}),
        SoundCue("chime", tick(tl, "foot", 80), gain=0.22, params={"freq": 392.0, "dur": 1.6}),
    ]
    hold = 1900
    slide_sound(s, tl, cues, "n17_waterloo", 65.41, hold, pad_gain=0.12, pad_chord=(1.0, 1.5, 2.0, 2.5))
    s.transition("fade", duration_ms=600, advance_after=hold)
    s.notes("WATERLOO — 18 June 1815. Napoleon's Armée du Nord (~72,000) attacked Wellington's Anglo-allied army (~68,000) south of Brussels; Blücher's Prussians (~50,000 engaged) arrived late in the day and broke the French right. "
            "Earlier, on 16 June, Napoleon defeated Blücher at Ligny but failed to destroy him; Grouchy with ~33,000 was detached to pursue the Prussians. The Imperial Guard's repulse ended French hopes. Second abdication 22 June; exile to Saint Helena. "
            "Background motion loop is frame-rendered from Sadler's painting (breathing crop, rain streaks, drifting smoke, glow pulses, left gradient for type).\n\n"
            + credits_note("waterloo"))


# ===========================================================================
# SLIDE 18 — LEGACY & CREDITS
# ===========================================================================
def slide_legacy(deck: Deck) -> None:
    s = deck.add_slide()
    s.video(MOTION / "finale_glow.mp4", 0, 0, SW, SH, autoplay=True, loop=True, volume=0.0, name="bg_video")
    # halo behind last painting
    s.ellipse(7.92, 0.52, 5.12, 5.12, fill=None, line=GOLD, line_width=1.0, line_alpha=0.20, name="halo_outer")
    s.ellipse(8.62, 1.22, 3.72, 3.72, fill=None, line=GOLD2, line_width=0.9, line_alpha=0.20, name="halo_inner",
              glow={"radius": 9, "color": GOLD, "alpha": 0.28})
    s.line(8.18, 0.92, 8.18, 6.00, color=GOLD, width=0.8, alpha=0.25, name="seam")
    kicker(s, "EPILOGUE  ·  1815–1821  →  TODAY", GOLD, x=0.92, y=0.46, w=6.2)
    s.text("The man is gone.", 0.82, 0.82, 7.0, 0.76, size=45, bold=True, font=TH.font_display, color=TEXT, name="head1")
    s.text("The age remains.", 0.82, 1.46, 7.0, 0.78, size=45, bold=True, font=TH.font_display, color=GOLD2, name="head2")
    s.text("Exiled to Saint Helena, Napoleon died on 5 May 1821, aged 51. His empire had lasted a decade; the order he helped "
           "create — legal, administrative, political — outlived him across Europe and the world.",
           0.86, 2.38, 5.62, 0.92, size=13.2, color=MUTED, line_spacing=1.18, name="lead")
    # legacy cards
    cards = [
        ("LAW", "The Civil Code travels — property, contract and equality before the law shape legal systems far beyond France.", GOLD),
        ("STATE", "Prefects, conscription, lycées and the Banque de France give the modern state its machinery.", GOLD2),
        ("MYTH", "The Romantic hero and the self-made Emperor become templates for ambition — and for European nationalism.", "#F0A39C"),
    ]
    for i, (title, body, col) in enumerate(cards):
        x = 0.86 + i * 1.98
        s.rect(x, 3.64, 1.86, 1.86, fill=SURF, alpha=0.88, line=col, line_alpha=0.44, line_width=0.8, radius=0.18,
               gradient=[(0.0, mix(SURF, col, 0.11)), (1.0, "#0A1018")], name=f"lcard{i+1}",
               shadow={"blur": 18, "dist": 7, "dir": 90, "alpha": 0.4, "color": "#000000"})
        s.rect(x + 0.17, 3.82, 0.44, 0.055, fill=col, radius=0.0275, name=f"lbar{i+1}")
        s.text(title, x + 0.17, 3.96, 1.52, 0.26, size=10.4, bold=True, font=TH.font_mono, color=col, char_spacing=1.7, name=f"ltitle{i+1}")
        s.text(body, x + 0.17, 4.30, 1.54, 1.02, size=9.2, color=TEXT, line_spacing=1.10, name=f"lbody{i+1}")
    s.text("He lost the last battle. He won the story.", 0.86, 5.62, 7.25, 0.46, size=21.5, italic=True,
           font=TH.font_display, color=GOLD2, name="quote")
    # right artwork + return card
    add_art(s, "death", 8.42, 1.06, 4.05, "art_death")
    pill(s, "DEATH OF NAPOLEON  ·  STEUBEN, 1826", 8.58, 3.50, 2.54, 0.27, GOLD, "cap_death", size=7.7, color=GOLD2)
    s.rect(8.42, 4.06, 4.05, 1.84, fill=SURF, alpha=0.92, line=GOLD, line_alpha=0.42, line_width=0.8, radius=0.18,
           gradient=[(0.0, "#1A1710"), (1.0, "#0A1018")], name="return_card",
           shadow={"blur": 18, "dist": 7, "dir": 90, "alpha": 0.38, "color": "#000000"})
    s.text("RETURN TO PARIS  ·  1840", 8.66, 4.20, 3.2, 0.22, size=8.4, bold=True, font=TH.font_mono, color=GOLD, char_spacing=1.5, name="return_lab")
    s.text("Les Invalides", 8.66, 4.38, 3.5, 0.34, size=19.5, bold=True, font=TH.font_display, color=TEXT, name="return_title")
    s.text("His remains are brought home from Saint Helena in 1840 and placed beneath the gilded dome of Les Invalides, where they still lie.",
           8.66, 4.76, 3.56, 0.72, size=9.8, color=MUTED, line_spacing=1.12, name="return_body")
    # credits block
    s.line(0.88, 6.14, 12.46, 6.14, color=GOLD, width=0.8, alpha=0.28, name="credit_rule")
    credits = [
        "ARTWORKS  ·  Wikimedia Commons, public domain: David, Vernet, Gros, Gérard, Lejeune, Goya, Watteau, Arnald, Bouchot, Philippoteaux, Moshkov, Suchodolski, Sadler, Steuben.",
        "Code civil photograph: DerHexer  ·  CC BY-SA 4.0 (creativecommons.org/licenses/by-sa/4.0)  ·  cropped and graded. All maps and schematics are original, not to scale.",
        "Built with KinetiDeck 0.2 — native OOXML animation, frame-rendered motion graphics and synthesized sound. Full credits and source notes in the speaker notes.",
    ]
    for i, txt in enumerate(credits):
        s.text(txt, 0.88, 6.21 + i * 0.185, 11.58, 0.20, size=7.8, font=TH.font_mono, color=MUTED, align="center",
               char_spacing=0.4, name=f"credit{i+1}")
    s.text("18 / 18", 11.20, 6.80, 1.28, 0.24, size=9.0, bold=True, font=TH.font_mono, color=GOLD, align="right", name="page")
    s.text("KINETIDECK CINEMATIC SERIES  ·  VOL. II", 0.88, 6.80, 5.0, 0.24, size=8.6, font=TH.font_mono, color=MUTED,
           char_spacing=1.1, name="series")

    tl = s.animate(auto=True)
    tl.click("kicker_bar", "wipe", direction="right", duration=360, ease="out", label="kicker")
    tl.with_prev("kicker", "fade", duration=300, delay=70)
    tl.with_prev("halo_outer", "zoom", duration=950, ease="out")
    tl.with_prev("halo_inner", "zoom", duration=850, delay=90, ease="out")
    tl.with_prev("art_death", "zoom", duration=900, delay=100, ease="out", label="art")
    tl.with_prev("seam", "wipe", direction="down", duration=700, delay=200, ease="out")
    tl.after_prev("head1", "wipe", direction="up", duration=540, ease="out", label="head1")
    tl.with_prev("head2", "wipe", direction="up", duration=540, delay=100, ease="out", label="head2")
    tl.with_prev("lead", "fade", duration=420, delay=220)
    tl.with_prev("cap_death", "fade", duration=280, delay=700)
    stagger(tl, ["lcard1", "lcard2", "lcard3"], "fly", after=True, direction="bottom", duration=460, stagger_ms=110, label="cards")
    for i in range(3):
        d = i * 110
        tl.with_prev(f"lbar{i+1}", "wipe", direction="right", duration=220, delay=100 + d)
        tl.with_prev(f"ltitle{i+1}", "fade", duration=220, delay=120 + d)
        tl.with_prev(f"lbody{i+1}", "fade", duration=280, delay=170 + d)
    tl.after_prev("quote", "wipe", direction="up", duration=560, ease="out", label="quote")
    tl.with_prev("return_card", "fly", direction="bottom", duration=520, delay=60, ease="out", label="return")
    tl.with_prev("return_lab", "fade", duration=220, delay=160)
    tl.with_prev("return_title", "wipe", direction="right", duration=340, delay=190, ease="out")
    tl.with_prev("return_body", "fade", duration=300, delay=250)
    tl.after_prev("credit_rule", "wipe", direction="right", duration=520, ease="out", label="credits")
    tl.with_prev("credit1", "fade", duration=260, delay=80)
    tl.with_prev("credit2", "fade", duration=260, delay=160)
    tl.with_prev("credit3", "fade", duration=260, delay=240)
    tl.after_prev("series", "fade", duration=320, label="series")
    tl.with_prev("page", "fade", duration=320, delay=60)
    tl.with_prev("art_death", "path", dy=-0.010, duration=1200, delay=0, ease="inout")

    cues = [
        SoundCue("riser", 0, gain=0.20, params={"dur": 1.0, "f0": 100, "f1": 540}),
        SoundCue("impact", tick(tl, "kicker", 480), gain=0.34, params={"dur": 0.65}),
        SoundCue("chime", tick(tl, "art", 300), gain=0.34, params={"freq": 523.25, "dur": 1.6}),
        SoundCue("sparkle", tick(tl, "head1", 80), gain=0.26, params={"dur": 1.1, "seed": 18}),
        *[SoundCue("pop", tick(tl, "cards", 30 + i * 110), gain=0.26, params={"freq": 392 + i * 66}) for i in range(3)],
        *[SoundCue("chime", tick(tl, "cards", 190 + i * 110), gain=0.20, params={"freq": (659.25, 783.99, 880.0)[i], "dur": 1.3}) for i in range(3)],
        SoundCue("riser", tick(tl, "quote", -220), gain=0.16, params={"dur": 0.5, "f0": 180, "f1": 700}),
        SoundCue("chime", tick(tl, "quote", 40), gain=0.34, params={"freq": 587.33, "dur": 1.7}),
        SoundCue("whoosh", tick(tl, "return", -50), gain=0.24, params={"dur": 0.46, "f0": 200, "f1": 1300}),
        SoundCue("chime", tick(tl, "return", 180), gain=0.26, params={"freq": 698.46, "dur": 1.5}),
        SoundCue("sparkle", tick(tl, "credits", 60), gain=0.22, params={"dur": 1.2, "seed": 21}),
        SoundCue("chime", tick(tl, "series", 40), gain=0.26, params={"freq": 440.0, "dur": 1.8}),
        SoundCue("chime", tick(tl, "series", 240), gain=0.18, params={"freq": 659.25, "dur": 1.8}),
    ]
    hold = 2200
    slide_sound(s, tl, cues, "n18_legacy", 87.31, hold, pad_gain=0.115, pad_chord=(1.0, 1.25, 1.5, 2.0, 2.5))
    s.transition("zoom", duration_ms=700, advance_after=hold)
    all_art = ("study", "alps", "toulon", "arcole", "pyramids", "nile", "brumaire", "marengo", "code", "coronation",
               "austerlitz", "jena", "eylau", "friedland", "mayo", "wagram", "borodino", "berezina", "leipzig",
               "montmirail", "paris", "waterloo", "death")
    s.notes("EPILOGUE — LEGACY. Napoleon died on Saint Helena 5 May 1821. His remains were returned to France in 1840 ('le retour des cendres') and placed under the dome of Les Invalides. "
            "Legacy: Civil Code and legal-institutional exports; centralized administration, prefects, education (lycées), conscription, Banque de France (1800); the Napoleonic legend and nationalism. "
            "The Congress of Vienna (1814–15) restored monarchies but could not undo all revolutionary changes.\n\n"
            "CREDITS / SOURCES — textual facts are standard narrative history (Napoleon's campaigns and reforms); battle figures are approximate public estimates and are marked as such. "
            "Maps, schematics, backgrounds, motion loops and soundtracks are original creations for this deck.\n\n"
            + credits_note(*all_art))


# ===========================================================================
# BUILD
# ===========================================================================
def build(force_assets: bool = False) -> Deck:
    NA.ensure_assets(force=force_assets)
    SND.mkdir(parents=True, exist_ok=True)
    deck = Deck("Napoléon — The Man Who Redrew Europe", subtitle="A cinematic history in 18 slides", theme=TH)
    slide_hero(deck)
    slide_prologue(deck)
    slide_italy(deck)
    slide_egypt(deck)
    slide_brumaire(deck)
    slide_marengo(deck)
    slide_code(deck)
    slide_austerlitz(deck)
    slide_jena(deck)
    slide_eylau_friedland(deck)
    slide_spain(deck)
    slide_wagram(deck)
    slide_borodino(deck)
    slide_berezina(deck)
    slide_leipzig(deck)
    slide_1814(deck)
    slide_waterloo(deck)
    slide_legacy(deck)
    return deck


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "out" / "napoleon.pptx"
    if "--assets" in sys.argv:
        NA.ensure_assets(force=True)
        print("Assets rebuilt in", ASSETS)
    else:
        build().save(out)
        print(f"Saved {out}")
