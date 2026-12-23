"""KinetiDeck cinematic 04 — VIETNAM: THE LONG WAR (14 slides, 1960s newspaper style).

Run:
    .venv\\Scripts\\kd.exe build examples\\04_vietnam.py --out out\\vietnam.pptx --review
    .venv\\Scripts\\kd.exe review out\\vietnam.pptx --out out\\vietnam_review --height 480 --fps 30 --sample-fps 2

Design
------
* off-white newsprint, black ink, muted stamp red + olive; black "late edition" pages for Tet & the Fall
* original archival photographs only (Wikimedia Commons public domain / CC0 / CC BY 2.5), graded to
  warm duotone and masked as postage stamps, torn clippings, arches, circles and ovals
* no maps: all graphics are typographic, photographic or original paper/stamp assets
* opening front page: fighter jet (cutout F-105D from a USAF photo) flies in from the left across the
  headline and settles at top right, while an ink contrail draws across the page
* native PowerPoint wipes/fly/zoom/spin/stagger effects on every slide + one synthesized soundtrack per slide
* every fact is sourced; full source list & photo credits on slide 14 and in speaker notes
"""
from __future__ import annotations

import math
import sys
from pathlib import Path
from typing import Any, Sequence

from kinetideck import Deck, Theme
from kinetideck.synth import SoundCue, make_soundtrack

import vietnam_art as VA
from vietnam_art import (
    ASSETS, PHOTOS, STAMPS, PAPER, PAPER_L, PAPER_D, INK, INK2, GRAY, RULE, RED, OLIVE, WHITE, COAL,
    F_SERIF, F_MAST, F_COND, F_MONO,
)

ROOT = Path(__file__).resolve().parent.parent
SND = ASSETS / "snd"
SW, SH = 13.3334, 7.5

TH = Theme(
    name="newsprint", bg=PAPER, bg2=PAPER, surface="#E5DED0", surface2="#DBD3C2",
    text=INK, muted=GRAY, accents=(RED, OLIVE, INK2, GRAY, "#7A6A4A"),
    font="Georgia", font_display="Georgia", font_mono="Courier New", on_accent=PAPER_L, dark=False,
)

DARK_MUTED = "#B8B09F"
LIGHT_RED = "#D9897C"

# ---------------------------------------------------------------------------
# Sources
# ---------------------------------------------------------------------------
SOURCES = [
    ("Encyclopaedia Britannica", "“Vietnam War”; “Tet Offensive”; “Geneva Accords”; “Gulf of Tonkin Resolution”; “My Lai Massacre”; “Kent State shooting”; “Vietnam Veterans Memorial”."),
    ("U.S. National Archives (NARA)", "“Vietnam War U.S. Military Fatal Casualty Statistics” — 58,220 records; yearly counts (1968: 16,899)."),
    ("U.S. Dept. of State, Office of the Historian", "Milestones: “The Gulf of Tonkin and Escalation, 1964”; “The Tet Offensive, 1968”; “Ending the Vietnam War, 1969–1973”."),
    ("Congressional Research Service", "“American War and Military Operations Casualties: Lists and Statistics” — 153,303 wounded; Southeast Asia service totals."),
    ("U.S. Senate / NARA", "“Tonkin Gulf Resolution (1964)” — Senate 88–2, House 416–0; signed 10 Aug 1964."),
    ("Wikipedia (cross-checked)", "“Vietnam War,” “First Indochina War,” “Battle of Dien Bien Phu,” “1954 Geneva Conference,” “Gulf of Tonkin incident,” “Operation Rolling Thunder,” “Battle of Ia Drang,” “Tet Offensive,” “My Lai massacre,” “Vietnamization,” “Cambodian campaign,” “Pentagon Papers,” “Kent State shootings,” “Moratorium to End the War in Vietnam,” “Operation Linebacker II,” “Paris Peace Accords,” “Fall of Saigon,” “Operation Frequent Wind,” “Agent Orange,” “Ho Chi Minh,” “Vietnam Veterans Memorial.”"),
    ("Stellman & Stellman (2018), PMC; CRS", "Herbicide spraying in Vietnam, 1961–71: more than 20 million gallons; Agent Orange / dioxin exposure."),
    ("Bunk History / “‘Bombing Missions of the Vietnam War’”", "More than 7.5 million tons of bombs dropped on Vietnam, Laos and Cambodia, 1965–75."),
    ("Vietnam Veterans Memorial Fund", "“The Final Act” — Paris Peace Accords, Operation Homecoming (591 POWs returned), last U.S. combat troops 29 March 1973."),
]
PHOTO_LICENSES = (
    "Archival photographs: Wikimedia Commons. All images are public-domain U.S. Government / service-branch photographs "
    "except: “Vietnam Veterans Memorial reflection” © Gary Todd, CC0; “Vietnam-memorial-soldier” © Meutia Chaerani – Indradi Soemardjan, CC BY 2.5. "
    "Cropping, duotone grading, torn / stamp / arch framing and titles are original to this deck."
)


# ===========================================================================
# HELPERS
# ===========================================================================
def add_bg(s, kind: str = "paper") -> None:
    fn = {"paper": "bg_paper.jpg", "paper2": "bg_paper2.jpg", "black": "bg_black.jpg"}[kind]
    s.image(ASSETS / fn, 0, 0, SW, SH, name="bg")


def ph(name: str, w: float) -> float:
    iw, ih = VA.photo_dims(name)
    return w * ih / iw


def add_photo(s, name: str, x: float, y: float, w: float, sname: str) -> float:
    h = ph(name, w)
    s.image(PHOTOS / f"{name}.png", x, y, w, h, name=sname)
    return h


def add_stamp(s, name: str, x: float, y: float, w: float, sname: str) -> float:
    from PIL import Image
    with Image.open(STAMPS / name) as im:
        iw, ih = im.size
    h = w * ih / iw
    s.image(STAMPS / name, x, y, w, h, name=sname)
    return h


def eyebrow(s, text: str, x: float, y: float, w: float = 7.0, col: str = RED, *, size: float = 10.0,
            name: str = "eyebrow", align: str = "left", spacing: float = 2.0, dark: bool = False):
    return s.text(text, x, y, w, 0.24, size=size, bold=True, font=F_COND, color=col if not dark else LIGHT_RED,
                  char_spacing=spacing, align=align, name=name)


def body(s, text: str, x: float, y: float, w: float, h: float, name: str, *, size: float = 9.8,
         color: str = INK2, line_spacing: float = 1.16, italic: bool = False, bold: bool = False,
         align: str = "left", font: str = F_SERIF, spacing: float = 0.0):
    return s.text(text, x, y, w, h, size=size, color=color, font=font, italic=italic, bold=bold,
                  line_spacing=line_spacing, align=align, char_spacing=spacing, name=name)


def cap(s, text: str, x: float, y: float, w: float, name: str, *, dark: bool = False, size: float = 8.3,
        align: str = "left", h: float = 0.52, color: str | None = None, italic: bool = True):
    return s.text(text, x, y, w, h, size=size, color=color or (DARK_MUTED if dark else GRAY),
                  font=F_SERIF, italic=italic, line_spacing=1.08, align=align, name=name)


def page_head(s, section: str, page: int, *, dark: bool = False) -> None:
    c_txt = PAPER_L if dark else INK
    c_soft = DARK_MUTED if dark else GRAY
    c_rule = PAPER_L if dark else INK
    s.text("THE SUNDAY LEDGER", 0.72, 0.20, 2.9, 0.22, size=11.0, bold=True, font=F_MAST, color=c_txt,
           char_spacing=1.2, name="mast")
    s.text(section, 3.15, 0.23, 7.0, 0.20, size=9.2, bold=True, font=F_COND, color=c_txt, align="center",
           char_spacing=1.9, name="sect")
    s.text(f"PAGE {page:02d}  ·  14", 9.5, 0.23, 3.11, 0.20, size=9.0, bold=True, font=F_COND, color=c_soft,
           align="right", char_spacing=1.3, name="pgn")
    s.line(0.72, 0.495, 12.61, 0.495, color=c_rule, width=1.8, alpha=0.90, name="hr1")
    s.line(0.72, 0.545, 12.61, 0.545, color=c_rule, width=0.7, alpha=0.70, name="hr2")
    s.line(0.72, 7.07, 12.61, 7.07, color=c_rule, width=0.8, alpha=0.45, name="frule")
    s.text("VIETNAM: THE LONG WAR  ·  A SPECIAL REPORT", 0.74, 7.14, 7.4, 0.20, size=8.0, bold=True,
           font=F_COND, color=c_soft, char_spacing=1.2, name="foot_l")
    s.text(f"{page:02d} / 14", 10.8, 7.14, 1.81, 0.20, size=8.2, bold=True, font=F_COND, color=c_txt,
           align="right", char_spacing=1.2, name="foot_r")


def anim_head(tl) -> None:
    tl.click("hr1", "wipe", direction="right", duration=420, ease="out", label="mast")
    tl.with_prev("hr2", "wipe", direction="right", duration=360, delay=70, ease="out")
    tl.with_prev("mast", "fade", duration=280, delay=40)
    tl.with_prev("sect", "fade", duration=280, delay=90)
    tl.with_prev("pgn", "fade", duration=280, delay=120)


def anim_foot(tl) -> None:
    tl.with_prev("frule", "wipe", direction="right", duration=420, ease="out")
    tl.with_prev("foot_l", "fade", duration=240, delay=60)
    tl.with_prev("foot_r", "fade", duration=240, delay=90)


def tick(tl, label: str, offset: float = 0.0, floor: float = 0.0) -> float:
    return max(floor, float(tl.cue_time(label)) + offset)


def slide_sound(s, tl, cues: list[SoundCue], name: str, root: float, hold_ms: int, *,
                volume: float = 0.86, pad_gain: float = 0.11, pad_chord=(1.0, 1.5, 2.0, 2.5)) -> None:
    SND.mkdir(parents=True, exist_ok=True)
    slide_ms = float(tl.total_ms) + float(hold_ms)
    pad = SoundCue("pad", 0.0, gain=pad_gain, params={"root": root, "dur": slide_ms / 1000.0 + 0.05, "chord": pad_chord})
    wav = SND / f"{name}.wav"
    make_soundtrack(wav, [pad, *cues], total_ms=slide_ms, tail_ms=80.0)
    s.audio(wav, autoplay=True, volume=volume)


def stag(tl, targets, effect, *, after: bool = False, duration: int = 420, stagger_ms: int = 70,
         ease: str = "out", label: str | None = None, delay: int = 0, **kw) -> None:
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


def photo_slideshow(s, tl, name: str, x: float, y: float, w: float, *, sname: str, caption: str,
                    cap_name: str, cap_w: float | None = None, dark: bool = False, effect: str = "zoom",
                    direction: str = "bottom", duration: int = 540, delay: int = 0, cap_delay: int = 360,
                    cap_offset: float = 0.02) -> float:
    """Place photo + caption and animate the photo as a new block ('name' label). Returns caption y."""
    h = add_photo(s, name, x, y, w, sname)
    cy = y + h + cap_offset
    cap(s, caption, x + 0.03, cy, cap_w or (w - 0.06), cap_name, dark=dark)
    if effect == "zoom":
        tl.after_prev(sname, "zoom", duration=duration, delay=delay, ease="out", label=name)
    elif effect == "fly":
        tl.after_prev(sname, "fly", direction=direction, duration=duration, delay=delay, ease="out", label=name)
    elif effect == "wipe":
        tl.after_prev(sname, "wipe", direction=direction, duration=duration, delay=delay, ease="out", label=name)
    tl.with_prev(cap_name, "fade", duration=300, delay=delay + cap_delay)
    return cy


def stamp_in(s, tl, stamp_file: str, x: float, y: float, w: float, sname: str, *, label: str | None = None,
             spin: float = 360, duration: int = 520, delay: int = 0, after: bool = True) -> float:
    h = add_stamp(s, stamp_file, x, y, w, sname)
    fn = tl.after_prev if after else tl.with_prev
    fn(sname, "zoom", duration=duration, delay=delay, ease="out", label=label)
    tl.with_prev(sname, "spin", by=spin, duration=duration + 60, delay=delay, ease="out")
    return h


# ===========================================================================
# SLIDE 1 — FRONT PAGE: THE LONG WAR
# ===========================================================================
def slide_front(deck: Deck) -> None:
    s = deck.add_slide()
    add_bg(s, "paper")
    # ink contrail behind the headline; wiped in while the jet flies by
    s.image(ASSETS / "contrail.png", 0, 0, SW, SH, name="trail")

    # --- masthead
    s.text("THE SUNDAY LEDGER", 0.72, 0.13, 11.89, 0.62, size=37, bold=True, font=F_MAST, color=INK,
           align="center", char_spacing=1.2, name="mast")
    s.text("SPECIAL REPORT", 0.74, 0.18, 2.2, 0.18, size=9.3, bold=True, font=F_COND, color=RED, char_spacing=1.5, name="ear_l1")
    s.text("14 PAGES  ·  1955–1975", 0.74, 0.36, 2.5, 0.18, size=8.0, bold=True, font=F_COND, color=GRAY, char_spacing=1.1, name="ear_l2")
    s.text("PRICE 10 CENTS", 10.4, 0.18, 2.21, 0.18, size=9.3, bold=True, font=F_COND, color=RED, align="right",
           char_spacing=1.5, name="ear_r1")
    s.text("WASHINGTON, D.C.", 10.4, 0.36, 2.21, 0.18, size=8.0, bold=True, font=F_COND, color=GRAY, align="right",
           char_spacing=1.1, name="ear_r2")
    s.line(0.72, 0.76, 12.61, 0.76, color=INK, width=2.2, alpha=0.92, name="mast_rule1")
    s.line(0.72, 0.815, 12.61, 0.815, color=INK, width=0.8, alpha=0.80, name="mast_rule2")
    s.text("VOL. XXVIII  ·  NO. 4", 0.74, 0.835, 2.6, 0.18, size=7.8, bold=True, font=F_COND, color=GRAY,
           char_spacing=1.1, name="dl_l")
    s.text("A SPECIAL REPORT ON THE VIETNAM WAR", 3.2, 0.835, 7.2, 0.18, size=7.8, bold=True, font=F_COND,
           color=GRAY, align="center", char_spacing=1.4, name="dl_c")
    s.text("1955 – 1975", 10.0, 0.835, 2.61, 0.18, size=7.8, bold=True, font=F_COND, color=GRAY, align="right",
           char_spacing=1.2, name="dl_r")

    # --- headline + deck (left 9.1in, leaving top-right for the jet)
    s.text("THE LONG WAR", 0.72, 1.10, 9.42, 1.00, size=72, bold=True, font=F_SERIF, color=INK,
           char_spacing=0.0, name="headline")
    s.text("America's war in Vietnam — from the fall of French Indochina to the last helicopter over Saigon.",
           0.76, 2.14, 9.02, 0.62, size=19.2, italic=True, font=F_SERIF, color=INK2, line_spacing=1.08, name="deck")
    s.text("BY OUR CORRESPONDENT  ·  SAIGON AND WASHINGTON", 0.76, 2.76, 6.6, 0.18, size=8.0, bold=True,
           font=F_COND, color=GRAY, char_spacing=1.5, name="byline")
    s.line(0.74, 2.98, 12.60, 2.98, color=INK, width=1.6, alpha=0.86, name="top_rule")

    # --- the flying jet (cutout from an original USAF photo); rests at top right after fly-by
    from PIL import Image
    with Image.open(ASSETS / "jet_flyby.png") as jim:
        jw, jh = jim.size
    jw_in = 3.05
    s.image(ASSETS / "jet_flyby.png", 9.86, 1.34, jw_in, jw_in * jh / jw, name="jet")

    # --- lead columns
    col1 = (
        "SAIGON — The war did not begin with an American bugle. It grew out of a colonial world collapsing after 1945, "
        "when Ho Chi Minh's Viet Minh declared independence and France fought to reclaim Indochina. By 1954, after the "
        "siege of Dien Bien Phu, French power was broken; the Geneva Accords split Vietnam near the 17th parallel and "
        "promised elections that never came.\n\n"
        "Washington inherited a divided country and a failing ally in Saigon. Advisers became combat troops; bombing "
        "became policy; body counts became the daily score."
    )
    col2 = (
        "By 1968 more than 500,000 Americans were in Vietnam. By the time the last U.S. combat units left in 1973, "
        "more than 58,000 Americans and an estimated 1.5 to 3.5 million Vietnamese had died. The war ended for America "
        "in a peace accord; for Vietnam it did not end until Saigon fell on 30 April 1975.\n\n"
        "This special report tells that story in photographs, headlines and numbers — from the colonial war to the "
        "wall in Washington where the names are still being read."
    )
    body(s, col1, 0.75, 3.16, 2.84, 3.45, "col1", size=9.6, line_spacing=1.15)
    body(s, col2, 3.88, 3.16, 2.84, 3.45, "col2", size=9.6, line_spacing=1.15)
    s.text("CONTINUED ON PAGE 2", 3.90, 6.64, 2.8, 0.20, size=7.8, bold=True, font=F_COND, color=RED,
           align="right", char_spacing=1.2, name="cont")

    # --- lead photograph (torn clipping)
    h_lead = add_photo(s, "hero_bombing", 7.06, 3.10, 3.46, "photo_lead")
    cap(s, "ABOVE THE CLOUDS — F-105 Thunderchiefs bomb a target through low clouds over North Vietnam, 14 June 1966. "
           "(USAF photo by Lt. Col. Cecil J. Poss)", 7.10, 3.10 + h_lead + 0.02, 3.42, "cap_lead", h=0.52, size=8.2)

    # --- inside index rail
    s.text("INSIDE", 10.78, 3.08, 1.83, 0.24, size=10.2, bold=True, font=F_COND, color=RED, char_spacing=2.2, name="inside_h")
    s.line(10.78, 3.35, 12.60, 3.35, color=INK, width=1.2, alpha=0.82, name="inside_r")
    items = [
        ("2", "A colony fights an empire"), ("3", "The paper war, 1954–64"), ("4", "1965: America goes in"),
        ("5", "The air war"), ("6", "The ground war"), ("7", "Hanoi's war"), ("8", "Tet: the turning point"),
        ("9", "The home front"), ("10", "Nixon's war"), ("11", "The peace that wasn't"), ("12", "What the war cost"),
        ("13", "Legacy & memory"), ("14", "Sources & credits"),
    ]
    for i, (pg, ttl) in enumerate(items):
        y = 3.45 + i * 0.255
        s.text(pg, 10.78, y, 0.32, 0.20, size=8.2, bold=True, font=F_COND, color=RED, name=f"in_p{i+1}")
        s.text(ttl, 11.12, y - 0.012, 1.50, 0.20, size=8.3, font=F_SERIF, color=INK2, name=f"in_t{i+1}")
        if i < len(items) - 1:
            s.line(10.78, y + 0.225, 12.60, y + 0.225, color=INK, width=0.4, alpha=0.22, name=f"in_r{i+1}")

    # --- footer
    s.line(0.72, 7.07, 12.61, 7.07, color=INK, width=0.8, alpha=0.50, name="frule")
    s.text("THE SUNDAY LEDGER  ·  VIETNAM: THE LONG WAR", 0.74, 7.14, 6.4, 0.20, size=8.0, bold=True,
           font=F_COND, color=GRAY, char_spacing=1.2, name="foot_l")
    s.text("FRONT PAGE  ·  01 / 14", 10.0, 7.14, 2.61, 0.20, size=8.2, bold=True, font=F_COND, color=INK,
           align="right", char_spacing=1.2, name="foot_r")

    tl = s.animate(auto=True)
    tl.click("mast_rule1", "wipe", direction="right", duration=520, ease="out", label="mast")
    tl.with_prev("mast_rule2", "wipe", direction="right", duration=460, delay=70, ease="out")
    tl.with_prev("mast", "fade", duration=360, delay=40)
    tl.with_prev(["ear_l1", "ear_l2", "ear_r1", "ear_r2"], "fade", duration=260, stagger=55, delay=150)
    tl.with_prev(["dl_l", "dl_c", "dl_r"], "fade", duration=260, stagger=60, delay=210)
    tl.after_prev("headline", "wipe", direction="up", duration=900, ease="out", label="headline")
    tl.with_prev("deck", "wipe", direction="right", duration=680, delay=140, ease="out", label="deck")
    tl.with_prev("byline", "fade", duration=260, delay=330)
    tl.with_prev("top_rule", "wipe", direction="right", duration=520, delay=400, ease="out")
    # the fly-by
    tl.after_prev("jet", "fly", direction="left", duration=1700, ease="smooth", label="jet")
    tl.with_prev("trail", "wipe", direction="right", duration=1850, delay=40, ease="inout", label="trail")
    tl.with_prev("jet", "path", dy=-0.010, delay=1680, duration=260, ease="out")
    # page furniture
    tl.after_prev("photo_lead", "fly", direction="bottom", duration=620, ease="out", label="photo")
    tl.with_prev("cap_lead", "fade", duration=320, delay=420)
    tl.with_prev("col1", "wipe", direction="up", duration=520, delay=80, ease="out", label="cols")
    tl.with_prev("col2", "wipe", direction="up", duration=520, delay=180, ease="out")
    tl.with_prev("cont", "fade", duration=240, delay=480)
    tl.with_prev("inside_h", "wipe", direction="right", duration=320, delay=100, ease="out", label="inside_h")
    tl.with_prev("inside_r", "wipe", direction="right", duration=420, delay=140, ease="out")
    for i in range(len(items)):
        d = 200 + i * 46
        tl.with_prev(f"in_p{i+1}", "fade", duration=200, delay=d)
        tl.with_prev(f"in_t{i+1}", "wipe", direction="right", duration=260, delay=d, ease="out")
        if i < len(items) - 1:
            tl.with_prev(f"in_r{i+1}", "wipe", direction="right", duration=260, delay=d + 10, ease="out")
    anim_foot(tl)

    t0 = tl.cue_time("jet")
    cues = [
        SoundCue("click", 40, gain=0.22, params={"freq": 1200, "dur": 0.04}),
        SoundCue("whoosh", tick(tl, "headline", -40), gain=0.30, params={"dur": 0.48, "f0": 180, "f1": 1100}),
        SoundCue("impact", tick(tl, "headline", -15), gain=0.46, params={"dur": 0.58}),
        SoundCue("riser", max(0.0, t0 - 280), gain=0.24, params={"dur": 0.7, "f0": 90, "f1": 480}),
        SoundCue("whoosh", t0 + 110, gain=0.55, params={"dur": 1.45, "f0": 520, "f1": 70, "seed": 4}),
        SoundCue("thud", t0 + 1520, gain=0.42, params={"dur": 0.36, "freq": 52}),
        SoundCue("impact", t0 + 1590, gain=0.24, params={"dur": 0.42}),
        SoundCue("whoosh", tick(tl, "photo", -50), gain=0.26, params={"dur": 0.45, "f0": 180, "f1": 1200}),
        SoundCue("whoosh", tick(tl, "cols", -40), gain=0.20, params={"dur": 0.4, "f0": 240, "f1": 1200, "seed": 7}),
        SoundCue("chime", tick(tl, "photo", 480), gain=0.24, params={"freq": 523.25, "dur": 1.4}),
        SoundCue("ping", tick(tl, "inside_h", 320), gain=0.18, params={"freq": 1046.5}),
        SoundCue("sparkle", tick(tl, "inside_h", 520), gain=0.16, params={"dur": 0.9, "seed": 6}),
    ]
    hold = 1750
    slide_sound(s, tl, cues, "v01_front", 65.41, hold, pad_gain=0.115)
    s.transition("fade", duration_ms=550, advance_after=hold)
    s.notes("FRONT PAGE — VIETNAM: THE LONG WAR. Opening fly-by: a Republic F-105D Thunderchief, cut out from a USAF photograph "
            "(F-105Ds of the 34th Tactical Fighter Squadron, 388th TFW, dropping bombs during Operation Rolling Thunder), enters from the "
            "left and crosses the headline to its resting spot at top right while the ink contrail wipes across the page. "
            "The newspaper is a fictional edition ('The Sunday Ledger') designed for this deck; the record inside follows the sources on page 14.\n\n"
            + VA.credit_note(["hero_bombing", "f105_bombs"]))


# ===========================================================================
# SLIDE 2 — A COLONY FIGHTS AN EMPIRE (1945–54)
# ===========================================================================
def slide_colonial(deck: Deck) -> None:
    s = deck.add_slide()
    add_bg(s, "paper2")
    page_head(s, "THE COLONIAL WAR  ·  1945–1954", 2)
    eyebrow(s, "BEFORE AMERICA  /  FRENCH INDOCHINA", 0.75, 0.74, 5.0)
    s.text("A colony fights an empire.", 0.73, 0.98, 5.15, 1.34, size=43, bold=True, font=F_SERIF, color=INK,
           line_spacing=0.98, name="headline")
    s.text("In the vacuum left by Japan's surrender, Ho Chi Minh declares a nation — and France decides to take it back.",
           0.76, 2.28, 4.72, 0.70, size=15.2, italic=True, font=F_SERIF, color=INK2, line_spacing=1.10, name="deck")
    b1 = ("France returned to Indochina after World War II, determined to restore its colony. The Viet Minh — a "
          "communist-led nationalist front under Ho Chi Minh and General Vo Nguyen Giap — answered with a people's war: "
          "ambush, sabotage and supply lines carried on foot and by bicycle.")
    b2 = ("The climax came at Dien Bien Phu, where some 13,000 French troops were besieged in a valley. After a 55-day "
          "siege, the garrison surrendered on 7 May 1954. France's defeat opened the conference table at Geneva.")
    body(s, b1, 0.75, 3.08, 4.42, 1.06, "body1", size=10.2, line_spacing=1.15)
    body(s, b2, 0.75, 4.14, 4.42, 1.06, "body2", size=10.2, line_spacing=1.15)

    # timeline ledger (left-bottom)
    rule_y = 5.36
    s.line(0.75, rule_y, 5.12, rule_y, color=INK, width=1.6, alpha=0.85, name="tl_rule")
    steps = [
        ("1945", "Ho Chi Minh proclaims the Democratic Republic of Vietnam, 2 September."),
        ("1946", "Full-scale war erupts between France and the Viet Minh, December."),
        ("1954", "Dien Bien Phu falls, 7 May. Geneva Accords divide Vietnam at the 17th parallel."),
        ("1956", "All-Vietnam elections promised at Geneva are never held."),
    ]
    for i, (yr, txt) in enumerate(steps):
        x = 0.75 + i * 1.11
        s.text(yr, x, rule_y + 0.08, 1.05, 0.30, size=17.5, bold=True, font=F_SERIF, color=RED if yr == "1954" else INK, name=f"yr{i+1}")
        s.text(txt, x, rule_y + 0.42, 1.00, 0.86, size=8.2, color=INK2, font=F_SERIF, line_spacing=1.10, name=f"yrt{i+1}")
    s.line(0.75, 6.78, 5.12, 6.78, color=INK, width=0.8, alpha=0.55, name="tl_rule_b")

    # right photos
    h1 = add_photo(s, "dienbienphu", 5.78, 0.82, 3.62, "p_dien")
    cap(s, "DIEN BIEN PHU — Viet Minh troops raise their flag over the captured French headquarters, May 1954. "
           "(Vietnam People's Army)", 5.88, 0.82 + h1 + 0.01, 3.52, "cap_dien", h=0.50, size=8.2)
    h2 = add_photo(s, "hochiminh", 9.86, 0.78, 2.34, "p_ho")
    cap(s, "HO CHI MINH — portrait, 1946. He declared independence on 2 September 1945, quoting the American Declaration.",
        9.92, 0.78 + h2 + 0.02, 2.62, "cap_ho", h=0.58, size=8.2)
    h3 = add_photo(s, "geneva", 8.72, 3.62, 3.36, "p_geneva")
    cap(s, "GENEVA, 1954 — negotiators meet after seven weeks of talks; the accords are signed on 21 July. (U.S. Army)",
        8.84, 3.62 + h3 + 0.01, 3.46, "cap_geneva", h=0.48, size=8.2)

    # pull quote on Ho Chi Minh's 1945 Declaration
    s.line(5.86, 4.48, 8.68, 4.48, color=INK, width=1.0, alpha=0.65, name="q_rule")
    s.text("“", 5.76, 4.32, 0.6, 0.6, size=62, bold=True, font=F_MAST, color=RED, name="q_mark")
    s.text("All men are created equal… This immortal statement was made in the Declaration of Independence of the United "
           "States of America in 1776.",
           6.22, 4.78, 2.34, 1.22, size=12.6, italic=True, font=F_SERIF, color=INK, line_spacing=1.08, name="quote")
    s.text("— HO CHI MINH, DECLARATION OF INDEPENDENCE, 2 SEPT. 1945", 6.22, 6.06, 2.46, 0.36, size=7.4, bold=True,
           font=F_COND, color=GRAY, char_spacing=0.8, line_spacing=1.08, name="q_attrib")

    tl = s.animate(auto=True)
    anim_head(tl)
    tl.after_prev("eyebrow", "fade", duration=280, ease="out", label="eyebrow")
    tl.with_prev("headline", "wipe", direction="up", duration=640, delay=60, ease="out", label="headline")
    tl.with_prev("deck", "wipe", direction="right", duration=560, delay=200, ease="out")
    tl.after_prev("p_dien", "zoom", duration=520, ease="out", label="dien")
    tl.with_prev("p_dien", "spin", by=-360, duration=580, ease="out")
    tl.with_prev("cap_dien", "fade", duration=300, delay=380)
    tl.with_prev("p_ho", "zoom", duration=540, delay=160, ease="out", label="ho")
    tl.with_prev("cap_ho", "fade", duration=300, delay=460)
    tl.with_prev("p_geneva", "fly", direction="bottom", duration=580, delay=120, ease="out", label="geneva")
    tl.with_prev("cap_geneva", "fade", duration=300, delay=520)
    tl.with_prev("q_rule", "wipe", direction="right", duration=420, delay=260, ease="out")
    tl.with_prev("q_mark", "zoom", duration=340, delay=300, ease="out")
    tl.with_prev("quote", "wipe", direction="up", duration=560, delay=360, ease="out", label="quote")
    tl.with_prev("q_attrib", "fade", duration=280, delay=760)
    tl.with_prev("body1", "wipe", direction="up", duration=420, delay=80, ease="out", label="body")
    tl.with_prev("body2", "fade", duration=360, delay=220)
    tl.with_prev("tl_rule", "wipe", direction="right", duration=520, delay=120, ease="out")
    tl.with_prev("tl_rule_b", "wipe", direction="right", duration=440, delay=200, ease="out")
    for i in range(4):
        tl.with_prev(f"yr{i+1}", "wipe", direction="up", duration=300, delay=180 + i * 90, ease="out")
        tl.with_prev(f"yrt{i+1}", "fade", duration=260, delay=230 + i * 90)
    anim_foot(tl)

    cues = [
        SoundCue("whoosh", tick(tl, "headline", -30), gain=0.24, params={"dur": 0.42}),
        SoundCue("thud", tick(tl, "headline", -10), gain=0.26, params={"dur": 0.30, "freq": 66}),
        SoundCue("whoosh", tick(tl, "dien", -50), gain=0.26, params={"dur": 0.46, "f0": 180, "f1": 1200}),
        SoundCue("chime", tick(tl, "dien", 260), gain=0.24, params={"freq": 440.0, "dur": 1.4}),
        SoundCue("whoosh", tick(tl, "ho", -40), gain=0.22, params={"dur": 0.42, "f0": 240, "f1": 1400, "seed": 5}),
        SoundCue("whoosh", tick(tl, "geneva", -40), gain=0.24, params={"dur": 0.46, "f0": 200, "f1": 1300}),
        SoundCue("riser", tick(tl, "quote", -260), gain=0.16, params={"dur": 0.5, "f0": 170, "f1": 700}),
        SoundCue("ping", tick(tl, "quote", 60), gain=0.24, params={"freq": 880.0}),
        *[SoundCue("pop", tick(tl, "body", 80 + i * 100), gain=0.22, params={"freq": 300 + i * 60}) for i in range(4)],
        SoundCue("chime", tick(tl, "body", 420), gain=0.20, params={"freq": 587.33, "dur": 1.2}),
    ]
    hold = 2400
    slide_sound(s, tl, cues, "v02_colonial", 65.41, hold, pad_gain=0.11)
    s.transition("fade", duration_ms=460, advance_after=hold)
    s.notes("A COLONY FIGHTS AN EMPIRE (1945–1954). Ho Chi Minh proclaimed the Democratic Republic of Vietnam on 2 September 1945; "
            "his declaration opened by quoting the U.S. Declaration of Independence. France reoccupied Indochina; full-scale war began December 1946. "
            "The Viet Minh under Vo Nguyen Giap besieged the French garrison at Dien Bien Phu (13 March–7 May 1954; 55 days); the French surrendered 7 May 1954. "
            "The Geneva Conference (26 April–21 July 1954) established a provisional military demarcation near the 17th parallel and called for all-Vietnam elections by July 1956; they were never held. "
            "Sources: Britannica, “Geneva Accords” and “Vietnam War”; Wikipedia, “1954 Geneva Conference,” “Battle of Dien Bien Phu,” “First Indochina War”; Ho Chi Minh, Declaration of Independence (2 Sept 1945).\n\n"
            + VA.credit_note(["dienbienphu", "hochiminh", "geneva"]))


# ===========================================================================
# SLIDE 3 — THE PAPER WAR (1954–1964)
# ===========================================================================
def slide_paperwar(deck: Deck) -> None:
    s = deck.add_slide()
    add_bg(s, "paper")
    page_head(s, "THE PAPER WAR  ·  1954–1964", 3)
    eyebrow(s, "WASHINGTON & SAIGON  /  A NATION DIVIDED", 0.76, 0.74, 6.8)
    s.text("The paper war.", 0.73, 0.95, 6.4, 0.84, size=52, bold=True, font=F_SERIF, color=INK, name="headline")
    s.text("Geneva draws a line. Saigon loses a president. One resolution hands a president a war.",
           0.76, 1.82, 6.55, 0.54, size=15.6, italic=True, font=F_SERIF, color=INK2, line_spacing=1.08, name="deck")

    # domino-theory callout
    s.line(7.75, 0.94, 10.18, 0.94, color=INK, width=0.9, alpha=0.6, name="dom_rule")
    s.text("THE DOMINO THEORY", 7.76, 1.02, 2.5, 0.22, size=8.8, bold=True, font=F_COND, color=RED, char_spacing=1.6, name="dom_lab")
    s.text("Washington believed that if South Vietnam fell, its neighbours would follow — and that the credibility of "
           "American power was on the line.", 7.76, 1.30, 2.40, 1.10, size=11.4, italic=True, font=F_SERIF, color=INK,
           line_spacing=1.10, name="dom_txt")

    # Diem portrait
    h_d = add_photo(s, "diem", 10.72, 0.76, 1.66, "p_diem")
    cap(s, "NGO DINH DIEM — president of South Vietnam, 1955–63. (RVN Embassy photo)", 10.15, 0.76 + h_d + 0.01, 2.44,
        "cap_diem", h=0.46, size=7.8)

    # timeline band
    TL_Y = 3.36
    events = [
        ("1954", "GENEVA", "Vietnam is split near the 17th parallel; reunification elections are promised for July 1956."),
        ("1955", "DIEM", "Ngo Dinh Diem, backed by Washington, proclaims the Republic of Vietnam and blocks the elections."),
        ("1960", "NLF FOUNDED", "The National Liberation Front (Viet Cong) is founded to overthrow Diem and reunify Vietnam."),
        ("1963", "BUDDHIST CRISIS", "Monks self-immolate; Diem's crackdown shocks Washington and the world."),
        ("NOV 1963", "COUP", "Diem is overthrown and killed in a coup backed by U.S. officials."),
        ("AUG 1964", "GULF OF TONKIN", "Reported attacks on U.S. destroyers lead to a resolution passed 7 August: Senate 88–2, House 416–0."),
    ]
    s.line(0.75, TL_Y, 12.60, TL_Y, color=INK, width=1.6, alpha=0.82, name="tl_line")
    for i, (yr, label, desc) in enumerate(events):
        x = 0.75 + i * 1.985
        s.ellipse(x + 0.02, TL_Y - 0.065, 0.13, 0.13, fill=RED if i == 5 else INK, line=PAPER_L, line_width=1.0, name=f"tl_dot{i+1}")
        s.text(yr, x, TL_Y + 0.12, 1.86, 0.30, size=17.5 if len(yr) < 6 else 15.5, bold=True, font=F_SERIF,
               color=RED if i == 5 else INK, name=f"tl_yr{i+1}")
        s.text(label, x, TL_Y + 0.44, 1.86, 0.24, size=8.8, bold=True, font=F_COND, color=RED if i == 5 else INK2,
               char_spacing=1.1, name=f"tl_lab{i+1}")
        s.text(desc, x, TL_Y + 0.68, 1.84, 0.92, size=8.9, color=INK2, font=F_SERIF, line_spacing=1.10, name=f"tl_txt{i+1}")

    # bottom: LBJ signing, vote result, Tonkin boats
    h_lbj = add_photo(s, "lbj_tonkin", 0.78, 5.08, 1.56, "p_lbj")
    cap(s, "LBJ signs the Gulf of Tonkin Resolution, 10 Aug. 1964. (Cecil W. Stoughton)", 0.82, 5.08 + h_lbj + 0.01, 1.74,
        "cap_lbj", h=0.28, size=6.9)
    eyebrow(s, "THE RESOLUTION  ·  7 AUGUST 1964", 2.74, 5.08, 4.8, size=9.4, name="res_lab")
    s.text("88–2  ·  416–0", 2.70, 5.28, 3.8, 0.48, size=29, bold=True, font=F_SERIF, color=INK, name="res_vote")
    s.text("SENATE  ·  HOUSE", 6.56, 5.49, 1.6, 0.20, size=8.2, bold=True, font=F_COND, color=GRAY, char_spacing=1.3, name="res_note")
    s.line(2.74, 5.80, 8.42, 5.80, color=INK, width=0.7, alpha=0.5, name="res_rule")
    body(s, "On 2 August 1964, North Vietnamese torpedo boats clashed with the destroyer USS Maddox. A reported second attack "
            "two nights later was later questioned. On 7 August Congress passed the Gulf of Tonkin Resolution, authorizing "
            "President Johnson to “take all necessary measures” — and, critics later said, handing him a blank check for escalation.",
         2.74, 5.92, 5.66, 0.92, "res_body", size=9.7, line_spacing=1.13)
    h_tk = add_photo(s, "tonkin_boats", 9.40, 5.02, 2.72, "p_tonkin")
    cap(s, "North Vietnamese torpedo boats close on the USS Maddox, 2 August 1964. (Photographed from the Maddox)",
        9.42, 5.02 + h_tk + 0.01, 3.12, "cap_tonkin", h=0.28, size=6.9)

    tl = s.animate(auto=True)
    anim_head(tl)
    tl.after_prev("eyebrow", "fade", duration=280, label="eyebrow")
    tl.with_prev("headline", "wipe", direction="up", duration=620, delay=40, ease="out", label="headline")
    tl.with_prev("deck", "wipe", direction="right", duration=560, delay=160, ease="out")
    tl.after_prev("p_diem", "zoom", duration=520, ease="out", label="diem")
    tl.with_prev("cap_diem", "fade", duration=280, delay=380)
    tl.with_prev("dom_rule", "wipe", direction="right", duration=360, delay=80, ease="out")
    tl.with_prev("dom_lab", "fade", duration=240, delay=140)
    tl.with_prev("dom_txt", "fade", duration=320, delay=190)
    tl.after_prev("tl_line", "wipe", direction="right", duration=900, ease="out", label="timeline")
    for i in range(6):
        tl.with_prev(f"tl_dot{i+1}", "zoom", duration=240, delay=60 + i * 150, ease="out")
        tl.with_prev(f"tl_yr{i+1}", "wipe", direction="up", duration=320, delay=90 + i * 150, ease="out")
        tl.with_prev(f"tl_lab{i+1}", "fade", duration=240, delay=140 + i * 150)
        tl.with_prev(f"tl_txt{i+1}", "fade", duration=300, delay=190 + i * 150)
    tl.after_prev("p_lbj", "zoom", duration=540, ease="out", label="lbj")
    tl.with_prev("cap_lbj", "fade", duration=260, delay=360)
    tl.with_prev("res_lab", "fade", duration=260, delay=80)
    tl.with_prev("res_vote", "wipe", direction="right", duration=520, delay=110, ease="out", label="vote")
    tl.with_prev("res_note", "fade", duration=240, delay=320)
    tl.with_prev("res_rule", "wipe", direction="right", duration=420, delay=160, ease="out")
    tl.with_prev("res_body", "fade", duration=360, delay=240)
    tl.with_prev("p_tonkin", "fly", direction="bottom", duration=560, delay=160, ease="out", label="boats")
    tl.with_prev("cap_tonkin", "fade", duration=260, delay=520)
    anim_foot(tl)

    t_vote = tick(tl, "vote", 100)
    cues = [
        SoundCue("whoosh", tick(tl, "headline", -30), gain=0.24, params={"dur": 0.42}),
        SoundCue("thud", tick(tl, "headline", -10), gain=0.26, params={"dur": 0.30, "freq": 66}),
        SoundCue("whoosh", tick(tl, "diem", -40), gain=0.24, params={"dur": 0.44, "f0": 220, "f1": 1400}),
        SoundCue("whoosh", tick(tl, "timeline", -50), gain=0.24, params={"dur": 0.5, "f0": 170, "f1": 1100}),
        *[SoundCue("pop", tick(tl, "timeline", 100 + i * 150), gain=0.22, params={"freq": 320 + i * 48}) for i in range(6)],
        SoundCue("whoosh", tick(tl, "lbj", -50), gain=0.24, params={"dur": 0.44, "f0": 200, "f1": 1300}),
        SoundCue("impact", t_vote - 10, gain=0.42, params={"dur": 0.55}),
        SoundCue("chime", t_vote + 160, gain=0.24, params={"freq": 440.0, "dur": 1.4}),
        SoundCue("whoosh", tick(tl, "boats", -40), gain=0.24, params={"dur": 0.46, "f0": 180, "f1": 1100}),
        SoundCue("click", tick(tl, "boats", 480), gain=0.24, params={"freq": 1400, "dur": 0.04}),
    ]
    hold = 1600
    slide_sound(s, tl, cues, "v03_paperwar", 73.42, hold, pad_gain=0.11)
    s.transition("fade", duration_ms=460, advance_after=hold)
    s.notes("THE PAPER WAR (1954–1964). Geneva Accords (21 July 1954) established a provisional demarcation line near the 17th parallel and called for unifying elections by July 1956; South Vietnam's Ngo Dinh Diem (backed by Washington) refused to hold them and proclaimed the Republic of Vietnam in October 1955. "
            "The National Liberation Front (Viet Cong) formed in December 1960. The Buddhist crisis of 1963 and Diem's crackdown led to a U.S.-backed coup in November 1963 in which Diem was killed. "
            "Gulf of Tonkin: 2 Aug 1964 clash between USS Maddox and North Vietnamese torpedo boats; reported 4 Aug attack was later questioned; Congress passed the Gulf of Tonkin Resolution 7 Aug 1964 (Senate 88–2, House 416–0), signed 10 Aug. "
            "“Take all necessary measures” is from the resolution text; “blank check” is a common characterization by critics/historians. Domino theory is described in general terms.\n\n"
            + VA.credit_note(["diem", "lbj_tonkin", "tonkin_boats"]))


# ===========================================================================
# SLIDE 4 — 1965: AMERICA GOES IN
# ===========================================================================
def slide_1965(deck: Deck) -> None:
    s = deck.add_slide()
    add_bg(s, "paper2")
    page_head(s, "1965  ·  AMERICA GOES IN", 4)
    eyebrow(s, "ESCALATION  /  THE FIRST YEAR OF COMBAT", 0.75, 0.73, 4.6)
    s.text("1965.", 0.70, 0.98, 2.20, 0.88, size=64, bold=True, font=F_SERIF, color=INK, name="headline")
    s.text("THE YEAR\nAMERICA\nGOES IN", 3.22, 1.02, 1.80, 1.04, size=16.8, bold=True, font=F_COND, color=RED,
           char_spacing=1.4, line_spacing=1.02, name="headline2")
    s.line(3.02, 1.04, 3.02, 1.92, color=RED, width=1.2, alpha=0.7, name="head_vr")
    s.text("After the Gulf of Tonkin, Washington chose escalation. Within months, advisers became battalions and "
           "bombing became a daily routine.", 0.76, 2.06, 4.24, 0.72, size=12.6, italic=True, font=F_SERIF, color=INK2,
           line_spacing=1.12, name="deck")

    rows = [
        ("2 MAR 1965", "ROLLING THUNDER", "Sustained bombing of North Vietnam begins; it will run until 1 November 1968."),
        ("8 MAR 1965", "DA NANG LANDS", "3,500 Marines of the 9th Expeditionary Brigade come ashore — the first U.S. combat troops."),
        ("JUL 1965", "THE BUILDUP", "Johnson commits 125,000 troops; by December about 184,000 are in South Vietnam (est.)."),
        ("14–18 NOV 1965", "IA DRANG", "U.S. air-mobile troops and North Vietnamese regulars fight their first major battle."),
    ]
    RY0, RSTEP = 2.98, 0.94
    for i, (date, title, desc) in enumerate(rows):
        y = RY0 + i * RSTEP
        s.line(0.75, y, 5.05, y, color=INK, width=0.9, alpha=0.60, name=f"row_r{i+1}")
        s.text(date, 0.75, y + 0.09, 1.55, 0.22, size=8.8, bold=True, font=F_COND, color=RED, char_spacing=1.2, name=f"row_d{i+1}")
        s.text(title, 2.22, y + 0.05, 2.7, 0.30, size=15.8, bold=True, font=F_SERIF, color=INK, name=f"row_t{i+1}")
        s.text(desc, 0.75, y + 0.38, 4.24, 0.48, size=9.4, color=INK2, font=F_SERIF, line_spacing=1.10, name=f"row_x{i+1}")

    # photos
    h_f = add_photo(s, "f105_bombs", 5.36, 0.78, 4.24, "p_f105")
    cap(s, "F-105D THUNDERCHIEFS of the 34th Tactical Fighter Squadron drop bombs over Vietnam, 1966–69. (USAF)",
        5.44, 0.78 + h_f + 0.01, 4.25, "cap_f105", h=0.30, size=8.2)
    h_h = add_photo(s, "ia_drang_huey", 9.82, 0.86, 2.96, "p_huey")
    cap(s, "IA DRANG — a UH-1D Huey and wounded troopers, November 1965. (U.S. Army)", 9.86, 0.86 + h_h + 0.02, 2.78,
        "cap_huey", h=0.52, size=8.2)

    # ledger band
    s.line(5.36, 4.14, 12.60, 4.14, color=INK, width=2.0, alpha=0.88, name="led_rule1")
    s.text("THE LEDGER  ·  1965", 5.40, 4.23, 4.0, 0.22, size=9.2, bold=True, font=F_COND, color=RED, char_spacing=1.8, name="led_lab")
    stats = [
        ("184,000", "U.S. TROOPS BY DECEMBER (EST.)", "Up from roughly 23,000 military personnel in South Vietnam a year earlier."),
        ("3,500", "MARINES AT DA NANG, 8 MARCH", "The first U.S. ground combat troops; more brigades followed."),
        ("125,000", "TROOPS AUTHORIZED IN JULY", "The buildup accelerated through the summer and autumn."),
    ]
    for i, (val, lab, desc) in enumerate(stats):
        x = 5.42 + i * 2.40
        s.text(val, x, 4.52, 2.25, 0.50, size=31, bold=True, font=F_SERIF, color=INK, name=f"led_v{i+1}")
        s.text(lab, x, 5.04, 2.20, 0.22, size=8.0, bold=True, font=F_COND, color=RED, char_spacing=1.1, name=f"led_l{i+1}")
        s.text(desc, x, 5.28, 2.14, 0.62, size=8.9, color=INK2, font=F_SERIF, line_spacing=1.10, name=f"led_d{i+1}")
        if i < 2:
            s.line(x + 2.26, 4.54, x + 2.26, 5.84, color=INK, width=0.5, alpha=0.24, name=f"led_vr{i+1}")
    s.line(5.36, 5.98, 12.60, 5.98, color=INK, width=0.8, alpha=0.55, name="led_rule2")
    s.text("The buildup changed the war's character: helicopter assault, search-and-destroy patrols and B-52 strikes from "
           "Guam and Thailand. By year's end, America was fighting a land war in Asia.",
           5.40, 6.09, 7.10, 0.58, size=10.0, italic=True, font=F_SERIF, color=INK2, line_spacing=1.14, name="led_note")

    tl = s.animate(auto=True)
    anim_head(tl)
    tl.after_prev("eyebrow", "fade", duration=260, label="eyebrow")
    tl.with_prev("headline", "wipe", direction="up", duration=620, delay=30, ease="out", label="headline")
    tl.with_prev("head_vr", "wipe", direction="down", duration=360, delay=140, ease="out")
    tl.with_prev("headline2", "wipe", direction="up", duration=520, delay=180, ease="out", label="headline2")
    tl.with_prev("deck", "fade", duration=380, delay=300)
    tl.after_prev("p_f105", "fly", direction="bottom", duration=600, ease="out", label="f105")
    tl.with_prev("cap_f105", "fade", duration=300, delay=420)
    tl.after_prev("p_huey", "zoom", duration=520, ease="out", label="huey")
    tl.with_prev("p_huey", "spin", by=360, duration=560, ease="out")
    tl.with_prev("cap_huey", "fade", duration=280, delay=380)
    for i in range(4):
        tl.after_prev(f"row_r{i+1}", "wipe", direction="right", duration=340, ease="out", label=f"row{i+1}")
        tl.with_prev(f"row_d{i+1}", "fade", duration=220, delay=50)
        tl.with_prev(f"row_t{i+1}", "wipe", direction="right", duration=360, delay=80, ease="out")
        tl.with_prev(f"row_x{i+1}", "fade", duration=300, delay=130)
    tl.after_prev("led_rule1", "wipe", direction="right", duration=520, ease="out", label="ledger")
    tl.with_prev("led_lab", "fade", duration=240, delay=80)
    tl.with_prev("led_rule2", "wipe", direction="right", duration=480, delay=120, ease="out")
    tl.with_prev("led_note", "fade", duration=360, delay=220)
    for i in range(3):
        d = 100 + i * 110
        tl.with_prev(f"led_v{i+1}", "zoom", duration=340, delay=d, ease="out")
        tl.with_prev(f"led_l{i+1}", "fade", duration=220, delay=d + 80)
        tl.with_prev(f"led_d{i+1}", "fade", duration=300, delay=d + 130)
        if i < 2:
            tl.with_prev(f"led_vr{i+1}", "wipe", direction="down", duration=360, delay=d, ease="out")
    anim_foot(tl)

    cues = [
        SoundCue("whoosh", tick(tl, "headline", -30), gain=0.22, params={"dur": 0.4}),
        SoundCue("thud", tick(tl, "headline", -10), gain=0.28, params={"dur": 0.30, "freq": 64}),
        SoundCue("whoosh", tick(tl, "f105", -50), gain=0.26, params={"dur": 0.48, "f0": 180, "f1": 1200}),
        SoundCue("whoosh", tick(tl, "huey", -50), gain=0.26, params={"dur": 0.46, "f0": 180, "f1": 1200, "seed": 8}),
        SoundCue("thud", tick(tl, "huey", 360), gain=0.26, params={"dur": 0.30, "freq": 70}),
        *[SoundCue("thud", tick(tl, f"row{i+1}", 60), gain=0.22, params={"dur": 0.26, "freq": 76 - i * 3}) for i in range(4)],
        SoundCue("click", tick(tl, "row1", 80), gain=0.20, params={"freq": 1400, "dur": 0.04}),
        SoundCue("whoosh", tick(tl, "ledger", -40), gain=0.26, params={"dur": 0.44, "f0": 220, "f1": 1400}),
        SoundCue("pop", tick(tl, "ledger", 110), gain=0.26, params={"freq": 360}),
        SoundCue("pop", tick(tl, "ledger", 220), gain=0.26, params={"freq": 430}),
        SoundCue("pop", tick(tl, "ledger", 330), gain=0.26, params={"freq": 520}),
        SoundCue("chime", tick(tl, "ledger", 520), gain=0.22, params={"freq": 523.25, "dur": 1.4}),
    ]
    hold = 1550
    slide_sound(s, tl, cues, "v04_1965", 65.41, hold, pad_gain=0.115)
    s.transition("fade", duration_ms=460, advance_after=hold)
    s.notes("1965 — AMERICA GOES IN. Operation Rolling Thunder began 2 March 1965 and ran until 1 November 1968. On 8 March 1965, 3,500 Marines of the 9th Marine Expeditionary Brigade landed at Da Nang — the first U.S. ground combat troops. "
            "In July President Johnson announced additional forces (commonly cited as 125,000); U.S. strength in South Vietnam reached roughly 184,300 by year's end. "
            "The Battle of Ia Drang (14–18 November 1965) was the first major battle between U.S. Army troops (1st Cavalry Division, air-mobile) and PAVN regulars. Approx. troop figures vary by source.\n\n"
            + VA.credit_note(["f105_bombs", "ia_drang_huey"]))


# ===========================================================================
# SLIDE 5 — THE AIR WAR
# ===========================================================================
def slide_airwar(deck: Deck) -> None:
    s = deck.add_slide()
    add_bg(s, "paper")
    page_head(s, "THE AIR WAR  ·  1965–1973", 5)
    eyebrow(s, "ROLLING THUNDER  /  ARC LIGHT  /  LINEBACKER", 0.76, 0.72, 6.2)
    s.text("The air war.", 0.73, 0.92, 6.2, 0.84, size=54, bold=True, font=F_SERIF, color=INK, name="headline")
    s.text("B-52s, Navy strike wings and fighter-bombers turn the skies over Indochina into a permanent front.",
           0.76, 1.80, 6.12, 0.54, size=15.2, italic=True, font=F_SERIF, color=INK2, line_spacing=1.08, name="deck")
    a1 = ("From March 1965 to November 1968, Operation Rolling Thunder tried to bomb Hanoi to the negotiating table. "
          "Pilots flew thousands of sorties through some of the densest air defences on earth. F-105 Thunderchiefs and "
          "Navy jets struck bridges, depots and power plants — and kept returning.")
    a2 = ("Below the DMZ, B-52s flying from Guam and Thailand dropped strings of bombs on suspected bases and supply routes. "
          "Napalm, cluster munitions and defoliants widened the war's reach. Air power destroyed much; it did not close "
          "the Ho Chi Minh Trail for long — or force Hanoi to surrender.")
    body(s, a1, 0.75, 2.48, 2.94, 1.78, "body1", size=9.8, line_spacing=1.16)
    body(s, a2, 3.88, 2.48, 2.94, 1.78, "body2", size=9.8, line_spacing=1.16)

    # big arch photo
    h_in = add_photo(s, "intruders", 7.42, 0.78, 4.72, "p_intruders")
    cap(s, "A-6A INTRUDERS of VA-196 drop Mk 82 bombs over Vietnam, 20 December 1968. (U.S. Navy)", 7.48, 0.78 + h_in + 0.01,
        4.62, "cap_intruders", h=0.30, size=8.2)

    # lower photos
    h_sk = add_photo(s, "skyhawks_bridge", 0.78, 4.52, 1.82, "p_skyhawks")
    cap(s, "A-4E Skyhawks attack the Phuong Dinh bridge, 1967. (LCDR Jerry Breast, USN)", 0.76, 4.52 + h_sk + 0.01, 2.15,
        "cap_skyhawks", h=0.50, size=7.8)
    h_sa = add_photo(s, "f105_sa2", 2.94, 4.44, 2.08, "p_sa2")
    cap(s, "An F-105 hit by an SA-2 surface-to-air missile, 1968. (USAF)", 2.84, 4.44 + h_sa + 0.02, 2.62, "cap_sa2", h=0.44,
        size=7.8)

    # ledger
    s.line(5.34, 4.42, 12.60, 4.42, color=INK, width=2.0, alpha=0.88, name="led_rule1")
    s.text("THE LEDGER  ·  AIR WAR", 5.38, 4.51, 4.0, 0.22, size=9.2, bold=True, font=F_COND, color=RED, char_spacing=1.8, name="led_lab")
    stats = [
        ("7.5M TONS", "BOMBS ON INDOCHINA, 1965–75", "More than 7.5 million tons dropped on Vietnam, Laos and Cambodia."),
        ("1965–1968", "OPERATION ROLLING THUNDER", "Sustained bombing of North Vietnam, 2 March 1965 to 1 November 1968."),
        ("11 DAYS", "LINEBACKER II, DEC. 1972", "More than 20,000 tons of ordnance on Hanoi and Haiphong, 18–29 December."),
    ]
    for i, (val, lab, desc) in enumerate(stats):
        x = 5.38 + i * 2.42
        s.text(val, x, 4.80, 2.25, 0.48, size=27.5, bold=True, font=F_SERIF, color=INK, name=f"led_v{i+1}")
        s.text(lab, x, 5.32, 2.18, 0.22, size=8.0, bold=True, font=F_COND, color=RED, char_spacing=0.9, name=f"led_l{i+1}")
        s.text(desc, x, 5.56, 2.15, 0.64, size=8.8, color=INK2, font=F_SERIF, line_spacing=1.10, name=f"led_d{i+1}")
        if i < 2:
            s.line(x + 2.27, 4.80, x + 2.27, 6.12, color=INK, width=0.5, alpha=0.24, name=f"led_vr{i+1}")
    s.line(5.34, 6.26, 12.60, 6.26, color=INK, width=0.8, alpha=0.55, name="led_rule2")
    s.text("Air power could destroy bridges, depots and cities. It could not close the Ho Chi Minh Trail for long — or force "
           "Hanoi to surrender.", 5.58, 6.37, 7.02, 0.42, size=10.0, italic=True, font=F_SERIF, color=INK2, line_spacing=1.12,
           name="led_note")

    tl = s.animate(auto=True)
    anim_head(tl)
    tl.after_prev("eyebrow", "fade", duration=260, label="eyebrow")
    tl.with_prev("headline", "wipe", direction="up", duration=600, delay=30, ease="out", label="headline")
    tl.with_prev("deck", "wipe", direction="right", duration=560, delay=140, ease="out")
    tl.after_prev("p_intruders", "fly", direction="bottom", duration=620, ease="out", label="intruders")
    tl.with_prev("cap_intruders", "fade", duration=300, delay=420)
    tl.with_prev("body1", "wipe", direction="up", duration=440, delay=80, ease="out", label="body")
    tl.with_prev("body2", "wipe", direction="up", duration=440, delay=180, ease="out")
    tl.after_prev("p_skyhawks", "zoom", duration=520, ease="out", label="skyhawks")
    tl.with_prev("p_skyhawks", "spin", by=360, duration=560, ease="out")
    tl.with_prev("cap_skyhawks", "fade", duration=280, delay=380)
    tl.after_prev("p_sa2", "zoom", duration=480, ease="out", label="sa2")
    tl.with_prev("p_sa2", "spin", by=-360, duration=520, ease="out")
    tl.with_prev("cap_sa2", "fade", duration=280, delay=340)
    tl.after_prev("led_rule1", "wipe", direction="right", duration=520, ease="out", label="ledger")
    tl.with_prev("led_lab", "fade", duration=240, delay=80)
    tl.with_prev("led_rule2", "wipe", direction="right", duration=460, delay=110, ease="out")
    tl.with_prev("led_note", "fade", duration=340, delay=200)
    for i in range(3):
        d = 100 + i * 105
        tl.with_prev(f"led_v{i+1}", "zoom", duration=320, delay=d, ease="out")
        tl.with_prev(f"led_l{i+1}", "fade", duration=220, delay=d + 70)
        tl.with_prev(f"led_d{i+1}", "fade", duration=280, delay=d + 120)
        if i < 2:
            tl.with_prev(f"led_vr{i+1}", "wipe", direction="down", duration=340, delay=d, ease="out")
    anim_foot(tl)

    cues = [
        SoundCue("whoosh", tick(tl, "headline", -30), gain=0.22, params={"dur": 0.4}),
        SoundCue("thud", tick(tl, "headline", -10), gain=0.28, params={"dur": 0.30, "freq": 64}),
        SoundCue("whoosh", tick(tl, "intruders", -50), gain=0.28, params={"dur": 0.5, "f0": 160, "f1": 1100}),
        SoundCue("thud", tick(tl, "intruders", 420), gain=0.28, params={"dur": 0.30, "freq": 58}),
        SoundCue("whoosh", tick(tl, "skyhawks", -40), gain=0.24, params={"dur": 0.44, "f0": 220, "f1": 1400}),
        SoundCue("whoosh", tick(tl, "sa2", -40), gain=0.26, params={"dur": 0.42, "f0": 260, "f1": 1600, "seed": 9}),
        SoundCue("impact", tick(tl, "sa2", 240), gain=0.26, params={"dur": 0.45}),
        SoundCue("whoosh", tick(tl, "ledger", -40), gain=0.26, params={"dur": 0.44, "f0": 220, "f1": 1400}),
        *[SoundCue("pop", tick(tl, "ledger", 120 + i * 110), gain=0.24, params={"freq": 340 + i * 70}) for i in range(3)],
        SoundCue("chime", tick(tl, "ledger", 520), gain=0.22, params={"freq": 440.0, "dur": 1.4}),
    ]
    hold = 1600
    slide_sound(s, tl, cues, "v05_airwar", 61.74, hold, pad_gain=0.115)
    s.transition("fade", duration_ms=460, advance_after=hold)
    s.notes("THE AIR WAR. Operation Rolling Thunder ran 2 March 1965–1 November 1968. U.S. and allied aircraft dropped more than 7.5 million tons of bombs on Vietnam, Laos and Cambodia between 1965 and 1975 (Bunk History / bombing missions survey). "
            "Operation Linebacker II (the 'Christmas bombing') flew 18–29 December 1972 and dropped more than 20,000 tons of ordnance, mainly on Hanoi and Haiphong (Wikipedia, citing published accounts). Agent Orange and other herbicides are covered on slide 12. "
            "Air power could not permanently cut the Ho Chi Minh Trail or force Hanoi to surrender.\n\n"
            + VA.credit_note(["intruders", "skyhawks_bridge", "f105_sa2"]))


# ===========================================================================
# SLIDE 6 — THE GROUND WAR
# ===========================================================================
def slide_groundwar(deck: Deck) -> None:
    s = deck.add_slide()
    add_bg(s, "paper2")
    page_head(s, "THE GROUND WAR  ·  1965–1972", 6)
    eyebrow(s, "SEARCH & DESTROY  /  HELICOPTER WAR  /  BODY COUNTS", 3.98, 0.72, 5.6)
    s.text("The ground war.", 3.95, 0.96, 5.45, 0.80, size=46, bold=True, font=F_SERIF, color=INK, name="headline")
    s.text("Search-and-destroy. Helicopters. Body counts. A war of attrition fought in rice paddies and jungle.",
           3.98, 1.76, 5.16, 0.56, size=15.2, italic=True, font=F_SERIF, color=INK2, line_spacing=1.08, name="deck")

    # feature portrait
    h_m = add_photo(s, "marine_danang", 0.78, 0.76, 2.95, "p_marine")
    cap(s, "A YOUNG MARINE waits on the beach during the landing at Da Nang, 3 August 1965. (USMC / National Archives)",
        0.78, 0.76 + h_m + 0.02, 2.86, "cap_marine", h=0.64, size=8.2)
    s.line(0.78, 5.62, 3.64, 5.62, color=INK, width=1.6, alpha=0.85, name="stat_rule")
    s.text("16,899", 0.78, 5.72, 2.80, 0.48, size=31, bold=True, font=F_SERIF, color=RED, name="stat_val")
    s.text("AMERICANS KILLED IN 1968", 0.78, 6.22, 2.85, 0.22, size=8.4, bold=True, font=F_COND, color=INK, char_spacing=1.2, name="stat_lab")
    s.text("The war's deadliest year, according to National Archives casualty records.", 0.78, 6.46, 2.82, 0.38, size=8.8, color=INK2,
           font=F_SERIF, italic=True, line_spacing=1.08, name="stat_desc")

    # top right photo
    h_hue = add_photo(s, "hueys_insert", 9.50, 0.80, 3.06, "p_hueys")
    cap(s, "UH-1H Hueys insert ARVN troops at Kham Duc, 12 July 1970. (U.S. Air Force)", 9.52, 0.80 + h_hue + 0.01, 3.04,
        "cap_hueys", h=0.46, size=7.9)

    body(s, "General William Westmoreland's strategy was attrition: inflict more casualties than Hanoi could replace. Patrols "
            "swept villages and jungles, counted bodies and withdrew; ground held mattered less than the tally. For soldiers, "
            "the war was heat, booby traps, ambushes — and the tour clock.",
         3.98, 2.40, 5.10, 0.86, "lead", size=9.9, line_spacing=1.14)

    items = [
        ("01", "AIR MOBILITY", "The UH-1 Huey made the battlefield three-dimensional: a battalion could drop into a landing zone within minutes."),
        ("02", "SEARCH & DESTROY", "Units swept areas, destroyed caches and counted bodies — then withdrew. Villages caught in between paid the price."),
        ("03", "TUNNELS & TRAPS", "Viet Cong forces lived underground, fought at close range and booby-trapped trails, blunting American firepower."),
        ("04", "THE OTHER WAR", "Medics, nurses and civic-action teams treated villagers and built schools — while pacification remained fragile."),
    ]
    for i, (num, ttl, desc) in enumerate(items):
        x = 3.98 + (i % 2) * 2.62
        y = 3.64 + (i // 2) * 1.34
        s.line(x, y, x + 2.42, y, color=INK, width=0.9, alpha=0.65, name=f"item_r{i+1}")
        s.text(num, x, y + 0.09, 0.36, 0.2, size=8.0, bold=True, font=F_COND, color=RED, char_spacing=1.0, name=f"item_n{i+1}")
        s.text(ttl, x + 0.40, y + 0.08, 2.04, 0.22, size=9.3, bold=True, font=F_COND, color=INK, char_spacing=1.2, name=f"item_t{i+1}")
        s.text(desc, x, y + 0.36, 2.38, 0.72, size=8.8, color=INK2, font=F_SERIF, line_spacing=1.10, name=f"item_d{i+1}")

    # nurse oval
    h_n = add_photo(s, "nurse_child", 9.74, 3.62, 2.08, "p_nurse")
    cap(s, "Lt. Kathleen M. Sullivan treats a Vietnamese child, 1967. (U.S. Air Force)", 9.60, 3.62 + h_n + 0.02, 2.96,
        "cap_nurse", h=0.50, size=7.9)

    tl = s.animate(auto=True)
    anim_head(tl)
    tl.after_prev("p_marine", "zoom", duration=620, ease="out", label="marine")
    tl.with_prev("cap_marine", "fade", duration=300, delay=420)
    tl.with_prev("stat_rule", "wipe", direction="right", duration=420, delay=160, ease="out")
    tl.with_prev("stat_val", "zoom", duration=380, delay=200, ease="out", label="stat_val")
    tl.with_prev("stat_lab", "fade", duration=240, delay=300)
    tl.with_prev("stat_desc", "fade", duration=300, delay=340)
    tl.after_prev("eyebrow", "fade", duration=260, label="eyebrow")
    tl.with_prev("headline", "wipe", direction="up", duration=600, delay=30, ease="out", label="headline")
    tl.with_prev("deck", "wipe", direction="right", duration=540, delay=140, ease="out")
    tl.with_prev("lead", "fade", duration=380, delay=260)
    tl.with_prev("p_hueys", "fly", direction="right", duration=600, delay=180, ease="out", label="hueys")
    tl.with_prev("cap_hueys", "fade", duration=280, delay=560)
    for i in range(4):
        tl.after_prev(f"item_r{i+1}", "wipe", direction="right", duration=320, ease="out", label=f"item{i+1}")
        tl.with_prev(f"item_n{i+1}", "fade", duration=200, delay=40)
        tl.with_prev(f"item_t{i+1}", "wipe", direction="right", duration=300, delay=70, ease="out")
        tl.with_prev(f"item_d{i+1}", "fade", duration=280, delay=110)
    tl.after_prev("p_nurse", "zoom", duration=560, ease="out", label="nurse")
    tl.with_prev("p_nurse", "spin", by=360, duration=600, ease="out")
    tl.with_prev("cap_nurse", "fade", duration=280, delay=400)
    anim_foot(tl)

    cues = [
        SoundCue("whoosh", tick(tl, "marine", -50), gain=0.26, params={"dur": 0.48, "f0": 180, "f1": 1200}),
        SoundCue("thud", tick(tl, "marine", 300), gain=0.24, params={"dur": 0.30, "freq": 62}),
        SoundCue("chime", tick(tl, "stat_val", 20), gain=0.22, params={"freq": 349.23, "dur": 1.4}),
        SoundCue("whoosh", tick(tl, "headline", -30), gain=0.22, params={"dur": 0.4}),
        SoundCue("whoosh", tick(tl, "hueys", -50), gain=0.28, params={"dur": 0.5, "f0": 140, "f1": 1000, "seed": 6}),
        SoundCue("thud", tick(tl, "hueys", 380), gain=0.26, params={"dur": 0.32, "freq": 58}),
        *[SoundCue("ping", tick(tl, f"item{i+1}", 30), gain=0.18, params={"freq": 740 + i * 95}) for i in range(4)],
        SoundCue("click", tick(tl, "item1", 60), gain=0.18, params={"freq": 1400, "dur": 0.04}),
        SoundCue("whoosh", tick(tl, "nurse", -40), gain=0.24, params={"dur": 0.44, "f0": 240, "f1": 1400}),
        SoundCue("chime", tick(tl, "nurse", 260), gain=0.24, params={"freq": 587.33, "dur": 1.4}),
    ]
    hold = 1600
    slide_sound(s, tl, cues, "v06_groundwar", 65.41, hold, pad_gain=0.115)
    s.transition("fade", duration_ms=460, advance_after=hold)
    s.notes("THE GROUND WAR. General William C. Westmoreland commanded U.S. forces in Vietnam (1964–68) and pursued attrition/body-count strategy. "
            "The UH-1 Iroquois (Huey) enabled air-mobile operations; the 1st Cavalry Division's Ia Drang battle (Nov 1965) was the first large-scale helicopter air assault. "
            "Viet Cong tunnel networks (e.g. Cu Chi) and booby traps were a hallmark of the insurgency. U.S. military medical and civic-action teams (MEDCAP) treated Vietnamese civilians. "
            "National Archives casualty data: 16,899 U.S. military deaths in 1968, the deadliest year of the war. Photo captions identify marines/units where known.\n\n"
            + VA.credit_note(["marine_danang", "hueys_insert", "nurse_child"]))


# ===========================================================================
# SLIDE 7 — HANOI'S WAR
# ===========================================================================
def slide_hanoi(deck: Deck) -> None:
    s = deck.add_slide()
    add_bg(s, "paper")
    page_head(s, "HANOI'S WAR  ·  THE OTHER SIDE", 7)
    eyebrow(s, "THE OTHER SIDE  /  HANOI & THE NATIONAL LIBERATION FRONT", 0.76, 0.72, 7.4)
    s.text("Hanoi's war.", 0.73, 0.92, 7.0, 0.84, size=52, bold=True, font=F_SERIF, color=INK, name="headline")
    s.text("For North Vietnam, this was a war of national reunification — fought with patience, organization and supply lines.",
           0.76, 1.78, 7.0, 0.54, size=15.2, italic=True, font=F_SERIF, color=INK2, line_spacing=1.08, name="deck")

    h_gh = add_photo(s, "giap_ho", 10.06, 0.78, 2.18, "p_giapho")
    cap(s, "Ho Chi Minh and Vo Nguyen Giap, 1960s. (Wikimedia Commons)", 9.92, 0.78 + h_gh + 0.02, 2.56, "cap_giapho", h=0.40, size=7.9)

    b1 = ("North Vietnam was the smaller, poorer state. Its advantage was organization: the Lao Dong Party, the Viet Cong "
          "insurgency in the South, and a narrative of independence that outlasted successive American strategies.")
    b2 = ("Supplies moved south on the Ho Chi Minh Trail — a web of roads, paths and river crossings through Laos and "
          "Cambodia. Hanoi called it the Truong Son Strategic Supply Route; Washington called it the trail. Neither bombs "
          "nor defoliants closed it for long.")
    body(s, b1, 0.75, 2.44, 3.36, 1.42, "body1", size=9.9, line_spacing=1.16)
    body(s, b2, 4.32, 2.44, 3.36, 1.54, "body2", size=9.9, line_spacing=1.16)

    # right lower photos
    h_nlf = add_photo(s, "nlf_troops", 7.82, 3.82, 2.78, "p_nlf")
    cap(s, "NLF Main Force troops, 1968. (U.S. Army / Combined Arms Research Library)", 7.84, 3.82 + h_nlf + 0.02, 2.76,
        "cap_nlf", h=0.50, size=7.6)
    h_tr = add_photo(s, "trail_supplies", 10.88, 3.86, 1.52, "p_trail")
    cap(s, "Supplies move south on the Ho Chi Minh Trail, c. 1965. (Wikimedia Commons)", 10.62, 3.86 + h_tr + 0.02, 1.98,
        "cap_trail", h=0.52, size=7.1)

    # pull quote / why Hanoi kept fighting
    s.line(0.75, 4.16, 7.72, 4.16, color=INK, width=1.6, alpha=0.85, name="q_rule")
    s.text("WHY HANOI KEPT FIGHTING", 0.78, 4.25, 4.0, 0.22, size=9.2, bold=True, font=F_COND, color=RED, char_spacing=1.6, name="q_lab")
    s.text("“", 0.72, 4.30, 0.6, 0.6, size=58, bold=True, font=F_MAST, color=RED, name="q_mark")
    s.text("Nothing is more precious than independence and freedom.", 1.22, 4.62, 4.25, 0.82, size=18.5, italic=True, font=F_SERIF,
           color=INK, line_spacing=1.10, name="quote")
    s.text("— ATTRIBUTED TO HO CHI MINH, 1966", 1.22, 5.50, 4.2, 0.20, size=7.8, bold=True, font=F_COND, color=GRAY, char_spacing=1.0, name="q_attrib")
    s.text("Hanoi's aim was never a single decisive battlefield victory. It was to make the war long enough — and costly "
           "enough — that Washington would leave.", 5.70, 4.46, 2.02, 1.40, size=9.3, color=INK2, font=F_SERIF, line_spacing=1.14, name="q_note")

    # bottom notes
    notes = [
        ("THE ALLIES  ·  SOVIET UNION & CHINA", "Arms, advisers, anti-aircraft guns, fuel and economic aid kept Hanoi in the war — and made it a Cold War test of wills.", 0.76),
        ("THE FRONT  ·  VIET CONG", "Founded 20 December 1960, the National Liberation Front united communist and nationalist opposition to Diem and Saigon.", 4.32),
    ]
    for i, (lab, txt, x) in enumerate(notes):
        s.line(x, 5.86, x + 3.34, 5.86, color=INK, width=0.9, alpha=0.62, name=f"note_r{i+1}")
        s.text(lab, x, 5.95, 3.3, 0.20, size=8.4, bold=True, font=F_COND, color=RED, char_spacing=1.2, name=f"note_l{i+1}")
        s.text(txt, x, 6.18, 3.30, 0.56, size=8.9, color=INK2, font=F_SERIF, line_spacing=1.11, name=f"note_t{i+1}")

    tl = s.animate(auto=True)
    anim_head(tl)
    tl.after_prev("eyebrow", "fade", duration=260, label="eyebrow")
    tl.with_prev("headline", "wipe", direction="up", duration=600, delay=30, ease="out", label="headline")
    tl.with_prev("deck", "wipe", direction="right", duration=560, delay=140, ease="out")
    tl.after_prev("p_giapho", "zoom", duration=560, ease="out", label="giap")
    tl.with_prev("cap_giapho", "fade", duration=280, delay=400)
    tl.with_prev("body1", "wipe", direction="up", duration=420, delay=80, ease="out", label="body")
    tl.with_prev("body2", "wipe", direction="up", duration=420, delay=170, ease="out")
    tl.after_prev("p_nlf", "fly", direction="bottom", duration=580, ease="out", label="nlf")
    tl.with_prev("cap_nlf", "fade", duration=280, delay=400)
    tl.after_prev("p_trail", "zoom", duration=500, ease="out", label="trail")
    tl.with_prev("p_trail", "spin", by=360, duration=540, ease="out")
    tl.with_prev("cap_trail", "fade", duration=280, delay=360)
    tl.after_prev("q_rule", "wipe", direction="right", duration=520, ease="out", label="quote")
    tl.with_prev("q_lab", "fade", duration=240, delay=70)
    tl.with_prev("q_mark", "zoom", duration=320, delay=100, ease="out")
    tl.with_prev("quote", "wipe", direction="up", duration=560, delay=140, ease="out")
    tl.with_prev("q_attrib", "fade", duration=260, delay=520)
    tl.with_prev("q_note", "fade", duration=340, delay=240)
    for i in range(2):
        tl.with_prev(f"note_r{i+1}", "wipe", direction="right", duration=380, delay=120 + i * 120, ease="out")
        tl.with_prev(f"note_l{i+1}", "fade", duration=220, delay=160 + i * 120)
        tl.with_prev(f"note_t{i+1}", "fade", duration=280, delay=200 + i * 120)
    anim_foot(tl)

    cues = [
        SoundCue("whoosh", tick(tl, "headline", -30), gain=0.22, params={"dur": 0.4}),
        SoundCue("thud", tick(tl, "headline", -10), gain=0.26, params={"dur": 0.30, "freq": 64}),
        SoundCue("whoosh", tick(tl, "giap", -40), gain=0.24, params={"dur": 0.44, "f0": 220, "f1": 1400}),
        SoundCue("whoosh", tick(tl, "nlf", -40), gain=0.24, params={"dur": 0.46, "f0": 180, "f1": 1200}),
        SoundCue("whoosh", tick(tl, "trail", -40), gain=0.24, params={"dur": 0.44, "f0": 220, "f1": 1400, "seed": 11}),
        SoundCue("ping", tick(tl, "quote", 100), gain=0.22, params={"freq": 740.0}),
        SoundCue("chime", tick(tl, "quote", 320), gain=0.24, params={"freq": 440.0, "dur": 1.5}),
        SoundCue("pop", tick(tl, "quote", 180), gain=0.20, params={"freq": 300}),
        SoundCue("click", tick(tl, "quote", 420), gain=0.18, params={"freq": 1300, "dur": 0.04}),
    ]
    hold = 1550
    slide_sound(s, tl, cues, "v07_hanoi", 73.42, hold, pad_gain=0.11)
    s.transition("fade", duration_ms=460, advance_after=hold)
    s.notes("HANOI'S WAR. North Vietnam (DRV) was led by Ho Chi Minh; Vo Nguyen Giap was its principal military commander. The Lao Dong (Workers') Party directed the war; the National Liberation Front (NLF), founded 20 December 1960, served as the political front for the Viet Cong insurgency in the South. "
            "The Ho Chi Minh Trail (Truong Son Strategic Supply Route) ran through Laos and Cambodia; U.S. bombing and defoliation slowed but did not stop the flow. "
            "“Nothing is more precious than independence and freedom” is a famous slogan attributed to Ho Chi Minh (1966 appeal); treated here as an attributed quotation. Soviet Union and China supplied arms, advisers, air defences and economic aid.\n\n"
            + VA.credit_note(["giap_ho", "nlf_troops", "trail_supplies"]))


# ===========================================================================
# SLIDE 8 — TET (dark late edition)
# ===========================================================================
def slide_tet(deck: Deck) -> None:
    s = deck.add_slide()
    add_bg(s, "black")
    page_head(s, "TET  ·  30–31 JANUARY 1968", 8, dark=True)
    eyebrow(s, "THE TURNING POINT  /  LUNAR NEW YEAR", 0.78, 0.74, 5.8, dark=True, name="eyebrow")
    s.text("Tet.", 0.70, 0.94, 3.5, 1.18, size=98, bold=True, font=F_SERIF, color=PAPER_L, name="headline")
    s.text("The offensive that changed the story.", 0.78, 2.13, 5.55, 0.40, size=20.5, italic=True, font=F_SERIF, color=PAPER_L, name="sub")
    s.text("In the early hours of the Lunar New Year, tens of thousands of communist fighters attacked more than 100 towns "
           "and cities across South Vietnam.", 0.78, 2.64, 5.20, 0.62, size=12.6, italic=True, font=F_SERIF, color="#E1DACB",
           line_spacing=1.12, name="lead")
    c1 = ("They struck Saigon, Hue, Da Nang and 36 of 44 provincial capitals. A Viet Cong squad breached the U.S. embassy "
          "compound; Marines fought room to room in Hue for nearly a month; Khe Sanh was under siege in the north.")
    c2 = ("Militarily, Tet failed: the Viet Cong and North Vietnamese forces took enormous losses and were driven back. "
          "Politically, it succeeded. The images on American television shattered the Johnson administration's claim that "
          "victory was near.")
    body(s, c1, 0.78, 3.50, 2.44, 1.46, "body1", size=9.2, color="#DAD3C5", line_spacing=1.14)
    body(s, c2, 3.40, 3.50, 2.48, 1.46, "body2", size=9.2, color="#DAD3C5", line_spacing=1.14)

    # stats
    s.line(0.78, 5.18, 6.02, 5.18, color=PAPER_L, width=1.8, alpha=0.55, name="led_rule")
    s.text("THE LEDGER  ·  TET", 0.80, 5.26, 3.0, 0.20, size=8.8, bold=True, font=F_COND, color=LIGHT_RED, char_spacing=1.7, name="led_lab")
    stats = [
        ("~80,000", "FIGHTERS IN THE FIRST WAVE", "Coordinated strikes on more than 100 towns and cities."),
        ("36 / 44", "PROVINCIAL CAPITALS HIT", "Saigon, Hue and Da Nang were also attacked."),
        ("31 MAR", "LBJ LEAVES THE RACE", "“I shall not seek… another term as your President.”"),
    ]
    for i, (val, lab, desc) in enumerate(stats):
        x = 0.80 + i * 1.78
        s.text(val, x, 5.42, 1.70, 0.42, size=24.5, bold=True, font=F_SERIF, color=PAPER_L, name=f"led_v{i+1}")
        s.text(lab, x, 5.88, 1.66, 0.20, size=7.5, bold=True, font=F_COND, color=LIGHT_RED, char_spacing=0.8, name=f"led_l{i+1}")
        s.text(desc, x, 6.10, 1.66, 0.56, size=8.2, color=DARK_MUTED, font=F_SERIF, line_spacing=1.08, name=f"led_d{i+1}")
    s.line(0.78, 6.76, 6.02, 6.76, color=PAPER_L, width=0.8, alpha=0.4, name="led_rule2")

    # photos
    h_arvn = add_photo(s, "arvn_saigon_tet", 6.34, 0.78, 3.95, "p_arvn")
    cap(s, "ARVN Rangers defend Saigon during the Tet Offensive, 1968. (U.S. military photograph)", 6.38, 0.78 + h_arvn + 0.01, 3.95,
        "cap_arvn", dark=True, h=0.32, size=7.9)
    h_sm = add_photo(s, "saigon_smoke", 10.78, 0.78, 1.72, "p_smoke")
    cap(s, "Black smoke over Saigon during the Tet attacks, 1968. (U.S. Army photograph / NARA)", 10.42, 0.78 + h_sm + 0.02, 2.18,
        "cap_smoke", dark=True, h=0.58, size=7.8)
    # EXTRA stamp overlaps the upper-right corner of the battlefield photo
    from PIL import Image
    with Image.open(STAMPS / "stamp_extra.png") as sim:
        sw_, sh_ = sim.size
    s.image(STAMPS / "stamp_extra.png", 8.46, 0.72, 1.86, 1.86 * sh_ / sw_, name="stamp_extra")

    # lower right: siege note + Khe Sanh photo
    eyebrow(s, "THE SIEGE", 6.38, 4.34, 2.3, dark=True, size=9.0, name="siege_lab")
    s.text("Khe Sanh: Marines and ARVN troops held a besieged combat base for months while B-52s pounded the hills around it. "
           "Washington feared a second Dien Bien Phu. The base held — but the siege became a symbol of how long the war might last.",
           6.38, 4.64, 2.38, 1.46, size=9.0, color="#DAD3C5", font=F_SERIF, line_spacing=1.12, name="siege_txt")
    s.line(6.38, 6.18, 8.70, 6.18, color=PAPER_L, width=0.8, alpha=0.4, name="siege_rule")
    s.text("Hue: street fighting from 31 January to late February left much of the old imperial city in ruins.",
           6.38, 6.28, 2.34, 0.52, size=8.8, color=DARK_MUTED, font=F_SERIF, italic=True, line_spacing=1.10, name="hue_txt")
    h_ks = add_photo(s, "khesanh_lapes", 8.98, 4.24, 3.26, "p_khesanh")
    cap(s, "KHE SANH — a C-130 makes a low-altitude parachute drop, 1968. (USAF)", 8.98, 4.24 + h_ks + 0.01, 3.28, "cap_khesanh",
        dark=True, h=0.32, size=7.9)

    tl = s.animate(auto=True)
    anim_head(tl)
    tl.after_prev("stamp_extra", "zoom", duration=420, ease="out", label="stamp")
    tl.with_prev("stamp_extra", "spin", by=-360, duration=480, ease="out")
    tl.with_prev("eyebrow", "fade", duration=260, delay=120)
    tl.with_prev("headline", "wipe", direction="up", duration=700, delay=180, ease="out", label="headline")
    tl.with_prev("sub", "wipe", direction="right", duration=560, delay=320, ease="out", label="sub")
    tl.with_prev("lead", "fade", duration=380, delay=480)
    tl.after_prev("p_arvn", "zoom", duration=640, ease="out", label="arvn")
    tl.with_prev("p_arvn", "path", dy=-0.012, delay=640, duration=900, ease="inout")
    tl.with_prev("cap_arvn", "fade", duration=280, delay=420)
    tl.with_prev("p_smoke", "zoom", duration=520, delay=160, ease="out", label="smoke")
    tl.with_prev("p_smoke", "spin", by=360, duration=580, delay=160, ease="out")
    tl.with_prev("cap_smoke", "fade", duration=280, delay=520)
    tl.with_prev("siege_lab", "fade", duration=240, delay=120)
    tl.with_prev("siege_txt", "fade", duration=340, delay=160)
    tl.with_prev("siege_rule", "wipe", direction="right", duration=360, delay=280, ease="out")
    tl.with_prev("hue_txt", "fade", duration=300, delay=360)
    tl.with_prev("p_khesanh", "fly", direction="bottom", duration=600, delay=120, ease="out", label="khesanh")
    tl.with_prev("cap_khesanh", "fade", duration=260, delay=520)
    tl.after_prev("body1", "wipe", direction="up", duration=460, delay=40, ease="out", label="cols")
    tl.with_prev("body2", "wipe", direction="up", duration=460, delay=120, ease="out")
    tl.with_prev("led_rule", "wipe", direction="right", duration=520, delay=100, ease="out", label="ledger")
    tl.with_prev("led_rule2", "wipe", direction="right", duration=460, delay=150, ease="out")
    tl.with_prev("led_lab", "fade", duration=240, delay=150)
    for i in range(3):
        d = 180 + i * 110
        tl.with_prev(f"led_v{i+1}", "zoom", duration=340, delay=d, ease="out")
        tl.with_prev(f"led_l{i+1}", "fade", duration=220, delay=d + 80)
        tl.with_prev(f"led_d{i+1}", "fade", duration=300, delay=d + 130)
    anim_foot(tl)

    cues = [
        SoundCue("riser", 0, gain=0.24, params={"dur": 1.05, "f0": 90, "f1": 520}),
        SoundCue("impact", tick(tl, "headline", -10), gain=0.52, params={"dur": 0.72}),
        SoundCue("bass_drop", tick(tl, "headline", 40), gain=0.30, params={"dur": 1.1, "f0": 92, "f1": 44}),
        SoundCue("whoosh", tick(tl, "stamp", -30), gain=0.22, params={"dur": 0.36, "f0": 320, "f1": 1300}),
        SoundCue("thud", tick(tl, "stamp", 250), gain=0.34, params={"dur": 0.32, "freq": 66}),
        SoundCue("whoosh", tick(tl, "sub", -40), gain=0.24, params={"dur": 0.44, "f0": 220, "f1": 1400}),
        SoundCue("whoosh", tick(tl, "arvn", -50), gain=0.28, params={"dur": 0.56, "f0": 150, "f1": 1100}),
        SoundCue("thud", tick(tl, "arvn", 460), gain=0.30, params={"dur": 0.34, "freq": 54}),
        SoundCue("whoosh", tick(tl, "smoke", -40), gain=0.24, params={"dur": 0.44, "f0": 240, "f1": 1200, "seed": 8}),
        SoundCue("thud", tick(tl, "khesanh", 420), gain=0.28, params={"dur": 0.32, "freq": 58}),
        SoundCue("whoosh", tick(tl, "cols", -30), gain=0.20, params={"dur": 0.4, "f0": 240, "f1": 1100}),
        *[SoundCue("pop", tick(tl, "ledger", 200 + i * 110), gain=0.24, params={"freq": 330 + i * 60}) for i in range(3)],
        SoundCue("bass_drop", tick(tl, "ledger", 420), gain=0.22, params={"dur": 1.0, "f0": 86, "f1": 46}),
    ]
    hold = 1700
    slide_sound(s, tl, cues, "v08_tet", 49.0, hold, pad_gain=0.125, pad_chord=(1.0, 1.5, 2.0, 2.5))
    s.transition("fade", duration_ms=520, advance_after=hold)
    s.notes("TET OFFENSIVE — 30–31 January 1968. During the Tet (Lunar New Year) truce, some 80,000–85,000 PAVN/Viet Cong troops attacked more than 100 towns and cities, including 36 of 44 provincial capitals, Saigon, Hue and Da Nang; a Viet Cong squad breached the U.S. embassy compound. "
            "Hue was fought over for nearly a month (31 Jan–late Feb 1968); Khe Sanh was besieged from 21 January. Militarily the offensive failed with heavy communist losses; politically it shocked the U.S. public, undercut claims of imminent victory and helped persuade President Johnson to halt bombing and withdraw from the 1968 race (31 March 1968: “I shall not seek, and I will not accept, the nomination of my party for another term as your President.”). "
            "Casualty/strength figures are approximate estimates (Britannica; Office of the Historian; Wikipedia).\n\n"
            + VA.credit_note(["arvn_saigon_tet", "saigon_smoke", "khesanh_lapes"]))


# ===========================================================================
# SLIDE 9 — THE HOME FRONT
# ===========================================================================
def slide_homefront(deck: Deck) -> None:
    s = deck.add_slide()
    add_bg(s, "paper2")
    page_head(s, "THE HOME FRONT  ·  1965–1973", 9)
    eyebrow(s, "AMERICA DIVIDED  /  THE WAR AT HOME", 0.76, 0.72, 6.2)
    s.text("The war comes home.", 0.73, 0.98, 6.55, 0.68, size=40, bold=True, font=F_SERIF, color=INK, name="headline")
    s.text("Body counts on the evening news. Draft notices in the mail. Millions in the streets.",
           0.76, 1.68, 6.5, 0.52, size=14.6, italic=True, font=F_SERIF, color=INK2, line_spacing=1.08, name="deck")

    # top-right photos
    h_fl = add_photo(s, "flower_power", 7.28, 0.78, 2.16, "p_flower")
    cap(s, "A demonstrator offers a flower to military police at the Pentagon, 21 Oct. 1967. (U.S. Army)", 7.16, 0.78 + h_fl + 0.02, 2.55,
        "cap_flower", h=0.54, size=7.7)
    h_pm = add_photo(s, "pentagon_march", 9.96, 0.74, 2.10, "p_pentagon")
    cap(s, "Anti-war demonstrators at the March on the Pentagon, 21 October 1967. (Frank Wolfe / LBJ Library)", 9.88, 0.74 + h_pm + 0.02, 2.74,
        "cap_pentagon", h=0.62, size=7.7)

    b1 = ("Television brought the war into living rooms: nightly footage of patrols, wounded and body counts. A "
          "“credibility gap” opened between official optimism and what Americans saw and read. The draft made the war "
          "personal for millions of families.")
    b2 = ("Protest grew from teach-ins to mass marches. On 15 October 1969 the Moratorium drew huge crowds; a month later "
          "hundreds of thousands marched on Washington. On 4 May 1970, after the Cambodia incursion, Ohio National Guard "
          "troops killed four students at Kent State.")
    body(s, b1, 0.75, 2.44, 2.92, 1.78, "body1", size=9.6, line_spacing=1.15)
    body(s, b2, 3.88, 2.44, 2.94, 1.86, "body2", size=9.6, line_spacing=1.15)

    # lower left photo
    h_dn = add_photo(s, "dnc_1968", 0.78, 4.52, 2.84, "p_dnc")
    cap(s, "Illinois delegates react at the 1968 Democratic National Convention, Chicago. (Warren K. Leffler / Library of Congress)",
        0.80, 4.52 + h_dn + 0.02, 2.86, "cap_dnc", h=0.40, size=7.6)

    # turning points ledger
    s.text("THE TURNING POINTS", 3.88, 4.22, 3.0, 0.22, size=9.2, bold=True, font=F_COND, color=RED, char_spacing=1.6, name="turn_lab")
    s.line(3.88, 4.48, 6.82, 4.48, color=INK, width=1.4, alpha=0.82, name="turn_rule")
    turns = [
        ("15 OCT 1969", "MORATORIUM", "Nationwide anti-war strike; a second mass march follows in November."),
        ("4 MAY 1970", "KENT STATE", "Ohio National Guard fires on protesters: four students killed, nine wounded."),
        ("13 JUN 1971", "PENTAGON PAPERS", "The New York Times begins publishing the secret Defense Department history."),
    ]
    for i, (date, ttl, desc) in enumerate(turns):
        y = 4.62 + i * 0.76
        s.text(date, 3.88, y, 1.4, 0.20, size=8.2, bold=True, font=F_COND, color=RED, char_spacing=1.2, name=f"turn_d{i+1}")
        s.text(ttl, 3.88, y + 0.16, 2.90, 0.24, size=13.2, bold=True, font=F_SERIF, color=INK, name=f"turn_t{i+1}")
        s.text(desc, 3.88, y + 0.39, 2.96, 0.32, size=8.2, color=INK2, font=F_SERIF, line_spacing=1.06, name=f"turn_x{i+1}")
        s.line(3.88, y + 0.72, 6.82, y + 0.72, color=INK, width=0.6, alpha=0.40, name=f"turn_r{i+1}")

    # quote + note
    s.text("“", 7.08, 4.12, 0.6, 0.6, size=58, bold=True, font=F_MAST, color=RED, name="q_mark")
    s.text("For it seems now more certain than ever that the bloody experience of Vietnam is to end in a stalemate.",
           7.62, 4.38, 4.88, 1.06, size=19.0, italic=True, font=F_SERIF, color=INK, line_spacing=1.10, name="quote")
    s.text("— WALTER CRONKITE, CBS EVENING NEWS, 27 FEBRUARY 1968", 7.64, 5.48, 4.8, 0.20, size=8.2, bold=True, font=F_COND,
           color=GRAY, char_spacing=1.0, name="q_attrib")
    s.line(7.64, 5.78, 12.52, 5.78, color=INK, width=0.9, alpha=0.6, name="q_rule")
    s.text("After Tet, the most trusted anchor in America went on air and called the war a stalemate. President Johnson "
           "reportedly said: “If I've lost Cronkite, I've lost Middle America.” Within weeks, he dropped out of the race.",
           7.64, 5.90, 4.86, 0.80, size=9.7, color=INK2, font=F_SERIF, line_spacing=1.13, name="q_note")

    tl = s.animate(auto=True)
    anim_head(tl)
    tl.after_prev("eyebrow", "fade", duration=260, label="eyebrow")
    tl.with_prev("headline", "wipe", direction="up", duration=600, delay=30, ease="out", label="headline")
    tl.with_prev("deck", "wipe", direction="right", duration=540, delay=140, ease="out")
    tl.with_prev("body1", "wipe", direction="up", duration=420, delay=240, ease="out", label="body")
    tl.with_prev("body2", "wipe", direction="up", duration=420, delay=330, ease="out")
    tl.after_prev("p_flower", "zoom", duration=520, ease="out", label="flower")
    tl.with_prev("p_flower", "spin", by=360, duration=560, ease="out")
    tl.with_prev("cap_flower", "fade", duration=280, delay=380)
    tl.after_prev("p_pentagon", "zoom", duration=540, ease="out", label="pentagon")
    tl.with_prev("p_pentagon", "spin", by=-360, duration=580, ease="out")
    tl.with_prev("cap_pentagon", "fade", duration=280, delay=400)
    tl.after_prev("p_dnc", "fly", direction="bottom", duration=580, ease="out", label="dnc")
    tl.with_prev("cap_dnc", "fade", duration=280, delay=400)
    tl.after_prev("turn_lab", "fade", duration=240, label="turns")
    tl.with_prev("turn_rule", "wipe", direction="right", duration=420, delay=40, ease="out")
    for i in range(3):
        d = 80 + i * 120
        tl.with_prev(f"turn_d{i+1}", "fade", duration=220, delay=d)
        tl.with_prev(f"turn_t{i+1}", "wipe", direction="right", duration=320, delay=d + 30, ease="out")
        tl.with_prev(f"turn_x{i+1}", "fade", duration=280, delay=d + 80)
        tl.with_prev(f"turn_r{i+1}", "wipe", direction="right", duration=300, delay=d + 60, ease="out")
    tl.after_prev("q_mark", "zoom", duration=320, ease="out", label="quote")
    tl.with_prev("quote", "wipe", direction="up", duration=600, delay=50, ease="out", label="qt")
    tl.with_prev("q_attrib", "fade", duration=260, delay=420)
    tl.with_prev("q_rule", "wipe", direction="right", duration=420, delay=300, ease="out")
    tl.with_prev("q_note", "fade", duration=340, delay=380)
    anim_foot(tl)

    cues = [
        SoundCue("whoosh", tick(tl, "headline", -30), gain=0.22, params={"dur": 0.4}),
        SoundCue("thud", tick(tl, "headline", -10), gain=0.26, params={"dur": 0.30, "freq": 64}),
        SoundCue("whoosh", tick(tl, "flower", -40), gain=0.24, params={"dur": 0.44, "f0": 220, "f1": 1400}),
        SoundCue("whoosh", tick(tl, "pentagon", -40), gain=0.24, params={"dur": 0.44, "f0": 200, "f1": 1200, "seed": 5}),
        SoundCue("whoosh", tick(tl, "dnc", -40), gain=0.24, params={"dur": 0.46, "f0": 180, "f1": 1200}),
        *[SoundCue("pop", tick(tl, "turns", 80 + i * 120), gain=0.24, params={"freq": 320 + i * 60}) for i in range(3)],
        SoundCue("click", tick(tl, "turns", 160), gain=0.18, params={"freq": 1400, "dur": 0.04}),
        SoundCue("ping", tick(tl, "quote", 60), gain=0.24, params={"freq": 587.33}),
        SoundCue("chime", tick(tl, "qt", 120), gain=0.24, params={"freq": 440.0, "dur": 1.5}),
        SoundCue("click", tick(tl, "qt", 420), gain=0.18, params={"freq": 1300, "dur": 0.04}),
    ]
    hold = 1600
    slide_sound(s, tl, cues, "v09_homefront", 73.42, hold, pad_gain=0.11)
    s.transition("fade", duration_ms=460, advance_after=hold)
    s.notes("THE HOME FRONT. Television coverage and the nightly body count created what critics called a 'credibility gap' between official claims and perceived reality. "
            "The Moratorium to End the War in Vietnam (15 October 1969) was a nationwide anti-war strike, followed by a large march in Washington on 15 November 1969. "
            "Kent State: 4 May 1970, Ohio National Guard fired on students protesting the Cambodia incursion; four killed, nine wounded. The Pentagon Papers were first published by The New York Times on 13 June 1971. "
            "Walter Cronkite's CBS Evening News editorial of 27 February 1968 said the war was 'mired in stalemate'; the exact line quoted here is from the broadcast. "
            "The Johnson remark 'If I've lost Cronkite...' is widely reported but not documented verbatim; the deck labels it 'reportedly'. LBJ announced 31 March 1968 he would not seek re-election.\n\n"
            + VA.credit_note(["flower_power", "pentagon_march", "dnc_1968"]))


# ===========================================================================
# SLIDE 10 — NIXON'S WAR (1969–72)
# ===========================================================================
def slide_nixon(deck: Deck) -> None:
    s = deck.add_slide()
    add_bg(s, "paper")
    page_head(s, "NIXON'S WAR  ·  1969–1972", 10)
    eyebrow(s, "PEACE WITH HONOR  /  VIETNAMIZATION & ESCALATION", 0.76, 0.72, 7.2)
    s.text("Nixon's war.", 0.73, 0.92, 5.6, 0.84, size=52, bold=True, font=F_SERIF, color=INK, name="headline")
    s.text("Vietnamization at home, secret bombing abroad — and the Christmas strikes that finally brought Hanoi to sign.",
           0.76, 1.78, 6.22, 0.56, size=15.0, italic=True, font=F_SERIF, color=INK2, line_spacing=1.08, name="deck")

    b1 = ("Richard Nixon took office promising “peace with honor.” His answer was Vietnamization: train and equip South "
          "Vietnam's army, then steadily bring Americans home. U.S. troop strength fell from more than half a million to "
          "a few tens of thousands.")
    b2 = ("But the war widened first. Nixon secretly bombed North Vietnamese sanctuaries in Cambodia from 1969 and sent "
          "U.S. and South Vietnamese troops across the border in 1970. Protests erupted on campuses across America; at "
          "Kent State, four students were killed.")
    body(s, b1, 0.75, 2.46, 2.96, 1.48, "body1", size=9.6, line_spacing=1.15)
    body(s, b2, 3.88, 2.46, 2.96, 1.52, "body2", size=9.6, line_spacing=1.15)

    # top right photos
    h_nc = add_photo(s, "nixon_cambodia", 7.04, 0.80, 3.95, "p_cambodia")
    cap(s, "NIXON ON CAMBODIA — the president points to the border on national television, 30 April 1970. (Jack E. Kightlinger / White House)",
        7.08, 0.80 + h_nc + 0.01, 3.08, "cap_cambodia", h=0.50, size=7.6)
    h_ns = add_photo(s, "nixon_soldier", 11.28, 0.82, 1.36, "p_nsoldier")
    cap(s, "Nixon greets a 1st Infantry Division soldier, 30 July 1969. (Nixon Library)", 11.14, 0.82 + h_ns + 0.02, 1.60,
        "cap_nsoldier", h=0.58, size=7.3)

    # TOP SECRET stamp overlapping the photo's top-right corner
    from PIL import Image
    with Image.open(STAMPS / "stamp_topsecret.png") as sim:
        sw_, sh_ = sim.size
    s.image(STAMPS / "stamp_topsecret.png", 9.66, 0.66, 1.50, 1.50 * sh_ / sw_, name="stamp_secret")

    # troop chart
    s.line(0.75, 4.06, 6.86, 4.06, color=INK, width=1.8, alpha=0.86, name="chart_rule")
    s.text("U.S. TROOP STRENGTH IN SOUTH VIETNAM", 0.78, 4.14, 4.4, 0.22, size=9.0, bold=True, font=F_COND, color=RED, char_spacing=1.4, name="chart_lab")
    s.text("YEAR-END, APPROX.", 5.10, 4.16, 1.72, 0.20, size=7.6, bold=True, font=F_COND, color=GRAY, align="right", char_spacing=1.0, name="chart_unit")
    bars = [("1969", 475, "475k"), ("1970", 335, "335k"), ("1971", 157, "157k"), ("1972", 24, "24k")]
    X0, X1 = 1.46, 6.08
    for i, (yr, val, txt) in enumerate(bars):
        y = 4.60 + i * 0.42
        s.text(yr, 0.78, y - 0.04, 0.60, 0.22, size=9.8, bold=True, font=F_COND, color=INK, char_spacing=0.8, name=f"bar_yr{i+1}")
        s.line(X0, y + 0.07, X1, y + 0.07, color=INK, width=0.6, alpha=0.16, name=f"bar_tr{i+1}")
        s.rect(X0, y, (X1 - X0) * val / 500.0, 0.14, fill=INK if i else RED, radius=0.0, name=f"bar{i+1}")
        s.text(txt, 6.16, y - 0.045, 0.68, 0.22, size=9.4, bold=True, font=F_COND, color=INK, align="right", name=f"bar_val{i+1}")
    s.line(X1 + 0.04, 4.54, X1 + 0.04, 6.18, color=INK, width=0.6, alpha=0.40, name="bar_axis")
    s.text("Year-end totals, approx. Peak in-country strength: 543,482 on 30 April 1969. After the Paris Accords (Jan. 1973), "
           "the last U.S. combat troops left on 29 March 1973.", 0.78, 6.36, 6.02, 0.42, size=7.8, italic=True, font=F_SERIF,
           color=GRAY, line_spacing=1.10, name="chart_note")

    # escalation file
    s.line(7.06, 4.06, 12.60, 4.06, color=INK, width=1.8, alpha=0.86, name="file_rule")
    s.text("THE ESCALATION FILE", 7.10, 4.14, 3.6, 0.22, size=9.0, bold=True, font=F_COND, color=RED, char_spacing=1.4, name="file_lab")
    rows = [
        ("18 MAR 1969", "OPERATION MENU", "Secret B-52 bombing of North Vietnamese bases in Cambodia begins."),
        ("30 APR 1970", "CAMBODIA INCURSION", "U.S. and South Vietnamese troops cross the border; campuses erupt."),
        ("30 MAR 1972", "EASTER OFFENSIVE", "Hanoi's biggest conventional attack since Tet; Linebacker air campaign answers."),
        ("18–29 DEC 1972", "LINEBACKER II", "Eleven days of B-52 strikes on Hanoi and Haiphong; 20,000+ tons dropped."),
    ]
    for i, (date, ttl, desc) in enumerate(rows):
        y = 4.48 + i * 0.60
        s.text(date, 7.10, y + 0.04, 1.36, 0.20, size=8.0, bold=True, font=F_COND, color=RED, char_spacing=0.8, name=f"file_d{i+1}")
        s.text(ttl, 8.54, y, 4.0, 0.24, size=12.6, bold=True, font=F_SERIF, color=INK, name=f"file_t{i+1}")
        s.text(desc, 8.54, y + 0.24, 4.02, 0.34, size=8.6, color=INK2, font=F_SERIF, line_spacing=1.08, name=f"file_x{i+1}")
        s.line(7.10, y + 0.56, 12.52, y + 0.56, color=INK, width=0.5, alpha=0.35, name=f"file_r{i+1}")

    tl = s.animate(auto=True)
    anim_head(tl)
    tl.after_prev("eyebrow", "fade", duration=260, label="eyebrow")
    tl.with_prev("headline", "wipe", direction="up", duration=600, delay=30, ease="out", label="headline")
    tl.with_prev("deck", "wipe", direction="right", duration=540, delay=140, ease="out")
    tl.after_prev("p_cambodia", "zoom", duration=620, ease="out", label="cambodia")
    tl.with_prev("cap_cambodia", "fade", duration=280, delay=420)
    tl.with_prev("body1", "wipe", direction="up", duration=420, delay=100, ease="out", label="body")
    tl.with_prev("body2", "wipe", direction="up", duration=420, delay=190, ease="out")
    tl.after_prev("p_nsoldier", "zoom", duration=500, ease="out", label="nsoldier")
    tl.with_prev("p_nsoldier", "spin", by=360, duration=540, ease="out")
    tl.with_prev("cap_nsoldier", "fade", duration=280, delay=360)
    tl.with_prev("stamp_secret", "zoom", duration=340, delay=120, ease="out", label="secret")
    tl.with_prev("stamp_secret", "spin", by=-360, duration=400, delay=120, ease="out")
    tl.after_prev("chart_rule", "wipe", direction="right", duration=460, ease="out", label="chart")
    tl.with_prev("chart_lab", "fade", duration=240, delay=70)
    tl.with_prev("chart_unit", "fade", duration=240, delay=100)
    tl.with_prev("bar_axis", "wipe", direction="down", duration=460, delay=80, ease="out")
    tl.with_prev("chart_note", "fade", duration=320, delay=260)
    for i in range(4):
        d = 120 + i * 90
        tl.with_prev(f"bar_yr{i+1}", "fade", duration=220, delay=d)
        tl.with_prev(f"bar_tr{i+1}", "wipe", direction="right", duration=360, delay=d, ease="out")
        tl.with_prev(f"bar{i+1}", "wipe", direction="right", duration=560, delay=d + 40, ease="out")
        tl.with_prev(f"bar_val{i+1}", "fade", duration=220, delay=d + 360)
    tl.after_prev("file_rule", "wipe", direction="right", duration=480, ease="out", label="file")
    tl.with_prev("file_lab", "fade", duration=240, delay=70)
    for i in range(4):
        d = 90 + i * 100
        tl.with_prev(f"file_d{i+1}", "fade", duration=220, delay=d)
        tl.with_prev(f"file_t{i+1}", "wipe", direction="right", duration=300, delay=d + 20, ease="out")
        tl.with_prev(f"file_x{i+1}", "fade", duration=280, delay=d + 70)
        tl.with_prev(f"file_r{i+1}", "wipe", direction="right", duration=320, delay=d + 40, ease="out")
    anim_foot(tl)

    cues = [
        SoundCue("whoosh", tick(tl, "headline", -30), gain=0.22, params={"dur": 0.4}),
        SoundCue("thud", tick(tl, "headline", -10), gain=0.28, params={"dur": 0.30, "freq": 64}),
        SoundCue("whoosh", tick(tl, "cambodia", -50), gain=0.28, params={"dur": 0.5, "f0": 160, "f1": 1100}),
        SoundCue("whoosh", tick(tl, "nsoldier", -40), gain=0.24, params={"dur": 0.44, "f0": 220, "f1": 1400}),
        SoundCue("thud", tick(tl, "secret", 80), gain=0.32, params={"dur": 0.3, "freq": 64}),
        SoundCue("whoosh", tick(tl, "chart", -40), gain=0.24, params={"dur": 0.44, "f0": 200, "f1": 1200}),
        *[SoundCue("pop", tick(tl, "chart", 130 + i * 90), gain=0.22, params={"freq": 330 + i * 40}) for i in range(4)],
        SoundCue("chime", tick(tl, "chart", 560), gain=0.20, params={"freq": 523.25, "dur": 1.3}),
        SoundCue("whoosh", tick(tl, "file", -40), gain=0.24, params={"dur": 0.44, "f0": 220, "f1": 1300}),
        *[SoundCue("click", tick(tl, "file", 90 + i * 100), gain=0.20, params={"freq": 1300 + i * 80, "dur": 0.04}) for i in range(4)],
        SoundCue("bass_drop", tick(tl, "file", 90 + 3 * 100), gain=0.24, params={"dur": 1.0, "f0": 86, "f1": 46}),
    ]
    hold = 1600
    slide_sound(s, tl, cues, "v10_nixon", 65.41, hold, pad_gain=0.115)
    s.transition("fade", duration_ms=460, advance_after=hold)
    s.notes("NIXON'S WAR (1969–1972). Nixon's 'peace with honor' and Vietnamization: announced 1969; withdrawal began with the first increment ordered at Midway (8 June 1969); U.S. troop strength fell from a peak of 543,482 (30 April 1969) to about 24,200 at the end of 1972. "
            "Secret bombing of Cambodia (Operation Menu) began 18 March 1969; U.S. and ARVN ground incursion into Cambodia ran 29 April–30 June 1970, sparking nationwide protests and the Kent State shootings (4 May 1970). "
            "The Easter Offensive began 30 March 1972; Nixon answered with Operation Linebacker (May–Oct 1972). Operation Linebacker II, 18–29 December 1972, dropped more than 20,000 tons of ordnance, mainly on Hanoi and Haiphong (Wikipedia). "
            "Year-end troop totals are approximate public figures (approx. 475,200 in 1969; 334,600 in 1970; 156,800 in 1971; 24,200 in 1972) and vary slightly by source.\n\n"
            + VA.credit_note(["nixon_cambodia", "nixon_soldier"]))


# ===========================================================================
# SLIDE 11 — THE PEACE THAT WASN'T (1973–75, dark late edition)
# ===========================================================================
def slide_fall(deck: Deck) -> None:
    s = deck.add_slide()
    add_bg(s, "black")
    page_head(s, "THE FALL  ·  1973–1975", 11, dark=True)
    eyebrow(s, "PARIS TO SAIGON  /  THE PEACE THAT WASN'T", 0.78, 0.72, 6.2, dark=True)
    s.text("The peace\nthat wasn't.", 0.72, 0.94, 6.1, 1.34, size=46, bold=True, font=F_SERIF, color=PAPER_L,
           line_spacing=0.98, name="headline")
    s.text("Two years after the last American combat troops left, Saigon fell.", 0.78, 2.38, 5.45, 0.40, size=13.6,
           italic=True, font=F_SERIF, color="#E1DACB", name="deck")
    b1 = ("The Paris Peace Accords of 27 January 1973 let North Vietnamese troops stay in the South and promised elections. "
          "Within two years, fighting resumed. Congress slashed aid to Saigon; in March 1975 Hanoi launched its final offensive.")
    b2 = ("South Vietnam's army collapsed faster than anyone expected. On 29 April, Operation Frequent Wind began lifting "
          "Americans and Vietnamese by helicopter. By noon on 30 April, North Vietnamese troops were in Saigon. The war was "
          "over; Vietnam was reunified in 1976.")
    body(s, b1, 0.78, 2.96, 2.42, 1.34, "body1", size=8.8, color="#DAD3C5", line_spacing=1.12)
    body(s, b2, 3.36, 2.96, 2.42, 1.34, "body2", size=8.8, color="#DAD3C5", line_spacing=1.12)

    # quote
    s.line(0.78, 4.30, 6.44, 4.30, color=PAPER_L, width=1.0, alpha=0.45, name="q_rule")
    s.text("“The war that divided America ended not with a treaty signed in Paris, but with a helicopter lifting off a "
           "rooftop in Saigon.”", 0.78, 4.50, 5.68, 0.94, size=19.0, italic=True, font=F_SERIF, color=PAPER_L,
           line_spacing=1.08, name="quote")
    s.text("— EDITORIAL, THE SUNDAY LEDGER", 0.80, 5.52, 4.2, 0.20, size=7.6, bold=True, font=F_COND, color=LIGHT_RED,
           char_spacing=1.2, name="q_attrib")

    # bottom ledger
    s.line(0.78, 5.74, 6.44, 5.74, color=PAPER_L, width=1.4, alpha=0.45, name="led_rule")
    s.text("591", 0.80, 5.86, 1.8, 0.42, size=24.5, bold=True, font=F_SERIF, color=PAPER_L, name="led_v1")
    s.text("AMERICAN POWs RETURNED, FEB.–MAR. 1973", 0.80, 6.30, 2.60, 0.20, size=7.4, bold=True, font=F_COND, color=LIGHT_RED, char_spacing=0.8, name="led_l1")
    s.text("Operation Homecoming brought the prisoners home; more than 1,500 Americans remained listed as missing.",
           0.80, 6.52, 2.52, 0.34, size=7.8, color=DARK_MUTED, font=F_SERIF, line_spacing=1.06, name="led_d1")
    s.text("30 APR 1975", 3.58, 5.86, 2.8, 0.42, size=21.0, bold=True, font=F_SERIF, color=PAPER_L, name="led_v2")
    s.text("SAIGON FALLS · THE WAR ENDS", 3.58, 6.30, 2.70, 0.20, size=7.4, bold=True, font=F_COND, color=LIGHT_RED, char_spacing=0.8, name="led_l2")
    s.text("North Vietnamese troops enter the city; South Vietnam surrenders. Reunification follows in 1976.",
           3.58, 6.52, 2.70, 0.34, size=7.8, color=DARK_MUTED, font=F_SERIF, line_spacing=1.06, name="led_d2")

    # right photo cluster
    h_ps = add_photo(s, "paris_signing", 6.78, 0.80, 3.12, "p_paris")
    cap(s, "Paris Peace Accords signed, 27 January 1973. (Robert LeRoy Knudsen / U.S. Army)", 6.82, 0.80 + h_ps + 0.01, 3.08,
        "cap_paris", dark=True, h=0.30, size=7.6)
    from PIL import Image
    with Image.open(STAMPS / "stamp_ceasefire.png") as sim:
        cw_, ch_ = sim.size
    s.image(STAMPS / "stamp_ceasefire.png", 9.94, 0.74, 2.08, 2.08 * ch_ / cw_, name="stamp_cease")
    h_rf = add_photo(s, "refugees_carrier", 10.44, 1.98, 1.66, "p_refugees")
    cap(s, "South Vietnamese refugees aboard a U.S. carrier during Operation Frequent Wind, April 1975. (U.S. Marines)",
        9.94, 1.98 + h_rf + 0.02, 2.66, "cap_refugees", dark=True, h=0.44, size=7.3)
    h_c1 = add_photo(s, "c130_burning", 6.82, 3.66, 3.38, "p_c130")
    cap(s, "A South Vietnamese C-130 burns on the runway at Tan Son Nhut, 29 April 1975. (USMC)", 6.86, 3.66 + h_c1 + 0.01, 3.44,
        "cap_c130", dark=True, h=0.28, size=7.6)

    # last days column
    s.line(10.30, 4.10, 12.58, 4.10, color=PAPER_L, width=1.4, alpha=0.5, name="days_rule")
    s.text("THE LAST DAYS", 10.32, 4.18, 2.2, 0.20, size=8.8, bold=True, font=F_COND, color=LIGHT_RED, char_spacing=1.4, name="days_lab")
    days = [
        ("27 JAN 1973", "Paris Peace Accords signed in Paris."),
        ("29 MAR 1973", "Last U.S. combat troops leave South Vietnam."),
        ("MAR 1975", "Hanoi's Spring Offensive; South Vietnam's army retreats in chaos."),
        ("29–30 APR 1975", "Operation Frequent Wind evacuates Saigon; the city falls on 30 April."),
    ]
    for i, (date, txt) in enumerate(days):
        y = 4.46 + i * 0.55
        s.text(date, 10.32, y, 2.22, 0.18, size=7.8, bold=True, font=F_COND, color=LIGHT_RED, char_spacing=0.9, name=f"day_d{i+1}")
        s.text(txt, 10.32, y + 0.17, 2.26, 0.34, size=8.1, color="#DAD3C5", font=F_SERIF, line_spacing=1.06, name=f"day_t{i+1}")
        s.line(10.32, y + 0.52, 12.56, y + 0.52, color=PAPER_L, width=0.5, alpha=0.28, name=f"day_r{i+1}")

    tl = s.animate(auto=True)
    anim_head(tl)
    tl.after_prev("eyebrow", "fade", duration=260, label="eyebrow")
    tl.with_prev("headline", "wipe", direction="up", duration=680, delay=30, ease="out", label="headline")
    tl.with_prev("deck", "wipe", direction="right", duration=540, delay=160, ease="out")
    tl.after_prev("p_paris", "fly", direction="bottom", duration=600, ease="out", label="paris")
    tl.with_prev("cap_paris", "fade", duration=280, delay=400)
    tl.with_prev("stamp_cease", "zoom", duration=360, delay=100, ease="out", label="cease")
    tl.with_prev("stamp_cease", "spin", by=-360, duration=420, delay=100, ease="out")
    tl.with_prev("p_refugees", "zoom", duration=500, delay=220, ease="out", label="refugees")
    tl.with_prev("p_refugees", "spin", by=360, duration=540, delay=220, ease="out")
    tl.with_prev("cap_refugees", "fade", duration=280, delay=660)
    tl.with_prev("body1", "wipe", direction="up", duration=420, delay=100, ease="out", label="body")
    tl.with_prev("body2", "wipe", direction="up", duration=420, delay=180, ease="out")
    tl.after_prev("p_c130", "zoom", duration=620, ease="out", label="c130")
    tl.with_prev("cap_c130", "fade", duration=280, delay=420)
    tl.with_prev("q_rule", "wipe", direction="right", duration=460, delay=100, ease="out")
    tl.with_prev("quote", "wipe", direction="up", duration=560, delay=140, ease="out", label="quote")
    tl.with_prev("q_attrib", "fade", duration=260, delay=520)
    tl.with_prev("led_rule", "wipe", direction="right", duration=460, delay=220, ease="out")
    tl.with_prev("led_v1", "zoom", duration=320, delay=280, ease="out")
    tl.with_prev("led_v2", "zoom", duration=320, delay=380, ease="out")
    tl.with_prev("led_l1", "fade", duration=220, delay=360)
    tl.with_prev("led_d1", "fade", duration=280, delay=420)
    tl.with_prev("led_l2", "fade", duration=220, delay=460)
    tl.with_prev("led_d2", "fade", duration=280, delay=520)
    tl.with_prev("days_rule", "wipe", direction="right", duration=440, delay=140, ease="out", label="days")
    tl.with_prev("days_lab", "fade", duration=240, delay=180)
    anim_foot(tl)
    # note: last-days rows were added to the same block via with_prev below (after elements are built)
    for i in range(4):
        d = 240 + i * 100
        tl.with_prev(f"day_d{i+1}", "fade", duration=200, delay=d)
        tl.with_prev(f"day_t{i+1}", "fade", duration=260, delay=d + 30)
        tl.with_prev(f"day_r{i+1}", "wipe", direction="right", duration=260, delay=d + 20, ease="out")

    cues = [
        SoundCue("riser", 0, gain=0.22, params={"dur": 1.05, "f0": 90, "f1": 500}),
        SoundCue("impact", tick(tl, "headline", -10), gain=0.46, params={"dur": 0.68}),
        SoundCue("whoosh", tick(tl, "paris", -50), gain=0.24, params={"dur": 0.46, "f0": 180, "f1": 1200}),
        SoundCue("thud", tick(tl, "cease", 90), gain=0.30, params={"dur": 0.3, "freq": 62}),
        SoundCue("whoosh", tick(tl, "refugees", -40), gain=0.26, params={"dur": 0.46, "f0": 140, "f1": 1000}),
        SoundCue("bass_drop", tick(tl, "body", 160), gain=0.26, params={"dur": 1.0, "f0": 86, "f1": 44}),
        SoundCue("whoosh", tick(tl, "c130", -50), gain=0.28, params={"dur": 0.5, "f0": 160, "f1": 1100, "seed": 13}),
        SoundCue("thud", tick(tl, "c130", 380), gain=0.30, params={"dur": 0.32, "freq": 56}),
        SoundCue("chime", tick(tl, "quote", 100), gain=0.26, params={"freq": 440.0, "dur": 1.6}),
        *[SoundCue("click", tick(tl, "days", 240 + i * 100), gain=0.18, params={"freq": 1300 + i * 70, "dur": 0.04}) for i in range(4)],
        SoundCue("bass_drop", tick(tl, "days", 620), gain=0.24, params={"dur": 1.0, "f0": 82, "f1": 44}),
    ]
    hold = 2400
    slide_sound(s, tl, cues, "v11_fall", 49.0, hold, pad_gain=0.12, pad_chord=(1.0, 1.5, 2.0, 2.5))
    s.transition("fade", duration_ms=520, advance_after=hold)
    s.notes("THE PEACE THAT WASN'T (1973–1975). Paris Peace Accords signed 27 January 1973 by the U.S., North Vietnam, South Vietnam and the Provisional Revolutionary Government: cease-fire, U.S. withdrawal, North Vietnamese troops allowed to remain. "
            "Last U.S. combat troops left 29 March 1973; 591 American POWs were returned in Operation Homecoming (Feb.–Mar. 1973). Fighting resumed almost immediately and North Vietnam launched its 1975 Spring Offensive. "
            "Saigon fell 30 April 1975; Operation Frequent Wind (29–30 April) evacuated U.S. personnel and tens of thousands of Vietnamese by helicopter. Vietnam was reunified in 1976. "
            "“More than 1,500 Americans remained listed as missing” reflects DPAA/VVMF figures of ~1,500+ unaccounted-for at recent counts; exact totals change as identifications proceed. The closing quote is the deck's editorial line, clearly labelled.\n\n"
            + VA.credit_note(["paris_signing", "refugees_carrier", "c130_burning"]))


# ===========================================================================
# SLIDE 12 — THE COST
# ===========================================================================
def slide_cost(deck: Deck) -> None:
    s = deck.add_slide()
    add_bg(s, "paper")
    page_head(s, "THE COST  ·  1955–1975", 12)
    eyebrow(s, "THE BILL  /  WHAT THE WAR COST", 0.76, 0.72, 6.0)
    s.text("What the war cost.", 0.73, 0.92, 7.2, 0.84, size=50, bold=True, font=F_SERIF, color=INK, name="headline")
    s.text("Numbers cannot hold a war. But they can keep it from being forgotten.", 0.76, 1.78, 7.0, 0.36,
           size=15.2, italic=True, font=F_SERIF, color=INK2, name="deck")

    # photo right
    h_hw = add_photo(s, "hue_wounded", 8.06, 0.80, 4.14, "p_wounded")
    cap(s, "U.S. Marines wounded in Hue, February 1968. (Sgt. William F. Dickman / U.S. Marine Corps)", 8.10, 0.80 + h_hw + 0.01,
        4.08, "cap_wounded", h=0.30, size=7.8)

    # numbers grid (left)
    s.line(0.75, 2.44, 7.78, 2.44, color=INK, width=1.9, alpha=0.88, name="num_rule1")
    s.text("THE HUMAN LEDGER  ·  U.S. & VIETNAM", 0.78, 2.52, 4.5, 0.22, size=9.0, bold=True, font=F_COND, color=RED, char_spacing=1.4, name="num_lab")
    row1 = [
        ("58,220", "U.S. MILITARY DEATHS", "National Archives records: 47,434 hostile, 10,786 non-hostile."),
        ("153,303", "U.S. WOUNDED IN ACTION", "Wounded, not mortal (Congressional Research Service)."),
        ("16,899", "U.S. DEAD IN 1968", "The war's deadliest year (National Archives)."),
    ]
    for i, (val, lab, desc) in enumerate(row1):
        x = 0.78 + i * 2.36
        s.text(val, x, 2.78, 2.24, 0.50, size=32.5, bold=True, font=F_SERIF, color=INK, name=f"n1_v{i+1}")
        s.text(lab, x, 3.28, 2.20, 0.20, size=8.0, bold=True, font=F_COND, color=RED, char_spacing=1.0, name=f"n1_l{i+1}")
        s.text(desc, x, 3.50, 2.16, 0.42, size=8.6, color=INK2, font=F_SERIF, line_spacing=1.08, name=f"n1_d{i+1}")
    s.line(0.75, 4.02, 7.78, 4.02, color=INK, width=0.8, alpha=0.55, name="num_rule2")
    row2 = [
        ("1.5–3.5M", "VIETNAMESE DEATHS, ALL SIDES", "Estimates vary widely: about 2m civilians, 1.1m NVA/VC and 200,000–250,000 ARVN troops (Britannica)."),
        ("7.5M TONS", "BOMBS DROPPED, 1965–75", "On Vietnam, Laos and Cambodia, by U.S. and allied aircraft (estimated)."),
        ("20M+ GALS", "HERBICIDES SPRAYED, 1962–71", "Agent Orange was the most widely used; its dioxin remains a health legacy."),
    ]
    for i, (val, lab, desc) in enumerate(row2):
        x = 0.78 + i * 2.36
        s.text(val, x, 4.14, 2.24, 0.46, size=25.5, bold=True, font=F_SERIF, color=INK, name=f"n2_v{i+1}")
        s.text(lab, x, 4.62, 2.20, 0.20, size=8.0, bold=True, font=F_COND, color=RED, char_spacing=0.9, name=f"n2_l{i+1}")
        s.text(desc, x, 4.84, 2.16, 0.56, size=8.5, color=INK2, font=F_SERIF, line_spacing=1.08, name=f"n2_d{i+1}")
    s.line(0.75, 5.48, 7.78, 5.48, color=INK, width=1.4, alpha=0.70, name="num_rule3")

    # bottom text two columns
    s.text("THE HUMAN COST", 0.78, 5.60, 3.4, 0.20, size=8.8, bold=True, font=F_COND, color=RED, char_spacing=1.3, name="hc_lab")
    s.text("Agent Orange and other herbicides stripped forests and poisoned soil and people; dioxin has been linked to cancers and birth defects among Vietnamese and U.S. veterans. Unexploded ordnance still kills in the countryside decades later.",
           0.78, 5.82, 3.38, 0.92, size=8.8, color=INK2, font=F_SERIF, line_spacing=1.12, name="hc_txt")
    s.text("THE LONG SHADOW", 4.20, 5.60, 3.4, 0.20, size=8.8, bold=True, font=F_COND, color=RED, char_spacing=1.3, name="ls_lab")
    s.text("For American veterans the war did not end on the flight home: post-traumatic stress, disability and a long fight for recognition followed. Vietnam's reconstruction was slow — the U.S. embargo lasted until 1994; diplomatic ties returned in 1995.",
           4.20, 5.82, 3.44, 0.92, size=8.8, color=INK2, font=F_SERIF, line_spacing=1.12, name="ls_txt")

    # right lower: Agent Orange
    h_rh = add_photo(s, "ranchhand", 8.18, 4.24, 1.64, "p_ranchhand")
    cap(s, "Defoliant spraying during Operation Ranch Hand, 1969. (SPC5 Brian K. Grigsby / U.S. Army)", 8.04, 4.24 + h_rh + 0.02,
        1.98, "cap_ranchhand", h=0.56, size=7.4)
    eyebrow(s, "AGENT ORANGE  /  OPERATION RANCH HAND", 10.04, 4.24, 2.56, size=8.4, name="ao_lab")
    s.text("The war's longest shadow.", 10.00, 4.48, 2.56, 0.50, size=17.5, bold=True, font=F_SERIF, color=INK, line_spacing=1.0, name="ao_title")
    s.text("Between 1962 and 1971, U.S. aircraft sprayed millions of gallons of herbicides over South Vietnam to deny cover "
           "and destroy crops. Agent Orange contained dioxin, a persistent toxin linked to cancers and birth defects. "
           "Vietnamese and American veterans are still pressing for recognition and care.",
           10.02, 5.04, 2.52, 1.18, size=9.0, color=INK2, font=F_SERIF, line_spacing=1.12, name="ao_txt")
    s.line(10.04, 6.32, 12.56, 6.32, color=INK, width=0.7, alpha=0.5, name="ao_rule")
    s.text("More than 20 million gallons of herbicides were sprayed in Vietnam, 1961–71 (est.).", 10.04, 6.40, 2.52, 0.34,
           size=8.2, italic=True, font=F_SERIF, color=GRAY, name="ao_note")

    tl = s.animate(auto=True)
    anim_head(tl)
    tl.after_prev("eyebrow", "fade", duration=260, label="eyebrow")
    tl.with_prev("headline", "wipe", direction="up", duration=620, delay=30, ease="out", label="headline")
    tl.with_prev("deck", "wipe", direction="right", duration=540, delay=140, ease="out")
    tl.after_prev("p_wounded", "fly", direction="bottom", duration=620, ease="out", label="photo")
    tl.with_prev("cap_wounded", "fade", duration=300, delay=420)
    tl.with_prev("num_rule1", "wipe", direction="right", duration=520, delay=80, ease="out", label="ledger")
    tl.with_prev("num_lab", "fade", duration=240, delay=140)
    tl.with_prev("num_rule2", "wipe", direction="right", duration=460, delay=180, ease="out")
    tl.with_prev("num_rule3", "wipe", direction="right", duration=460, delay=260, ease="out")
    for i in range(3):
        d = 200 + i * 110
        tl.with_prev(f"n1_v{i+1}", "zoom", duration=320, delay=d, ease="out")
        tl.with_prev(f"n1_l{i+1}", "fade", duration=220, delay=d + 70)
        tl.with_prev(f"n1_d{i+1}", "fade", duration=280, delay=d + 120)
    for i in range(3):
        d = 480 + i * 110
        tl.with_prev(f"n2_v{i+1}", "zoom", duration=320, delay=d, ease="out")
        tl.with_prev(f"n2_l{i+1}", "fade", duration=220, delay=d + 70)
        tl.with_prev(f"n2_d{i+1}", "fade", duration=280, delay=d + 120)
    tl.with_prev("hc_lab", "fade", duration=220, delay=420)
    tl.with_prev("hc_txt", "fade", duration=320, delay=450)
    tl.with_prev("ls_lab", "fade", duration=220, delay=480)
    tl.with_prev("ls_txt", "fade", duration=320, delay=510)
    tl.after_prev("p_ranchhand", "zoom", duration=540, ease="out", label="ranch")
    tl.with_prev("p_ranchhand", "spin", by=360, duration=580, ease="out")
    tl.with_prev("cap_ranchhand", "fade", duration=280, delay=400)
    tl.with_prev("ao_lab", "fade", duration=240, delay=120)
    tl.with_prev("ao_title", "wipe", direction="up", duration=420, delay=150, ease="out", label="ao_title")
    tl.with_prev("ao_txt", "fade", duration=340, delay=220)
    tl.with_prev("ao_rule", "wipe", direction="right", duration=380, delay=300, ease="out", label="ao_rule")
    tl.with_prev("ao_note", "fade", duration=300, delay=360)
    anim_foot(tl)

    cues = [
        SoundCue("whoosh", tick(tl, "headline", -30), gain=0.22, params={"dur": 0.4}),
        SoundCue("bass_drop", tick(tl, "headline", -10), gain=0.28, params={"dur": 1.0, "f0": 86, "f1": 46}),
        SoundCue("whoosh", tick(tl, "photo", -50), gain=0.26, params={"dur": 0.5, "f0": 160, "f1": 1100}),
        SoundCue("thud", tick(tl, "photo", 360), gain=0.28, params={"dur": 0.32, "freq": 58}),
        SoundCue("whoosh", tick(tl, "ledger", -40), gain=0.24, params={"dur": 0.44, "f0": 220, "f1": 1200}),
        *[SoundCue("pop", tick(tl, "ledger", 210 + i * 110), gain=0.22, params={"freq": 300 + i * 50}) for i in range(3)],
        *[SoundCue("pop", tick(tl, "ledger", 490 + i * 110), gain=0.22, params={"freq": 390 + i * 50}) for i in range(3)],
        SoundCue("bass_drop", tick(tl, "ledger", 820), gain=0.24, params={"dur": 1.1, "f0": 82, "f1": 44}),
        SoundCue("whoosh", tick(tl, "ranch", -40), gain=0.24, params={"dur": 0.44, "f0": 220, "f1": 1300}),
        SoundCue("chime", tick(tl, "ao_title", 80), gain=0.24, params={"freq": 349.23, "dur": 1.6}),
        SoundCue("ping", tick(tl, "ao_rule", 100), gain=0.18, params={"freq": 740.0}),
    ]
    hold = 2500
    slide_sound(s, tl, cues, "v12_cost", 55.0, hold, pad_gain=0.12)
    s.transition("fade", duration_ms=480, advance_after=hold)
    s.notes("THE COST. U.S. military fatal casualties: 58,220 records in the National Archives Vietnam Conflict Extract Data File (47,434 hostile; 10,786 non-hostile; 16,899 in 1968, the deadliest year). Wounded: 153,303 (not mortal) per Congressional Research Service. "
            "Vietnamese deaths: estimates vary widely; Britannica cites about 2 million civilians and 1.1 million North Vietnamese/Viet Cong fighters, with 200,000–250,000 South Vietnamese soldiers killed — hence the 1.5–3.5 million range used on the slide. "
            "Bombs: more than 7.5 million tons on Vietnam, Laos and Cambodia, 1965–75 (Bunk History). Herbicides: more than 20 million gallons sprayed 1961–71 (Stellman & Stellman; CRS); Agent Orange/dioxin health effects remain a legacy issue. "
            "All-volunteer force began 1973; U.S. trade embargo lifted 1994; diplomatic relations restored 1995.\n\n"
            + VA.credit_note(["hue_wounded", "ranchhand"]))


# ===========================================================================
# SLIDE 13 — LEGACY
# ===========================================================================
def slide_legacy(deck: Deck) -> None:
    s = deck.add_slide()
    add_bg(s, "paper2")
    page_head(s, "LEGACY  ·  1975–TODAY", 13)
    eyebrow(s, "MEMORY & AFTERMATH  /  AFTER THE WAR", 0.76, 0.72, 6.4)
    s.text("After the war.", 0.73, 0.92, 6.2, 0.84, size=52, bold=True, font=F_SERIF, color=INK, name="headline")
    s.text("Defeat, reckoning and memory — how Vietnam still shapes America and the world.", 0.76, 1.78, 6.3, 0.54,
           size=15.2, italic=True, font=F_SERIF, color=INK2, line_spacing=1.08, name="deck")
    b1 = ("More than 58,000 names are etched into Maya Lin's black granite wall in Washington, dedicated in 1982. The "
          "memorial became a place of pilgrimage — and a national argument about how to remember a war that ended "
          "without a victory parade.")
    b2 = ("The war's aftershocks reshaped U.S. foreign policy: the “Vietnam syndrome” made presidents wary of open-ended "
          "ground wars, even as the draft was abolished in 1973 and the all-volunteer military was born. Vietnam's "
          "reconstruction was slow; the U.S. embargo lasted until 1994 and diplomatic relations returned in 1995.")
    body(s, b1, 0.75, 2.46, 2.95, 1.42, "body1", size=9.6, line_spacing=1.15)
    body(s, b2, 3.88, 2.46, 2.95, 1.50, "body2", size=9.6, line_spacing=1.15)

    # right photos
    h_mv = add_photo(s, "memorial_veteran", 8.14, 0.78, 2.02, "p_wall")
    cap(s, "A Marine at the Vietnam Veterans Memorial, Washington, D.C., 2002. (Meutia Chaerani & Indradi Soemardjan, CC BY 2.5)",
        8.02, 0.78 + h_mv + 0.02, 2.22, "cap_wall", h=0.64, size=7.5)
    h_mr = add_photo(s, "memorial_reflection", 10.38, 0.88, 2.20, "p_reflect")
    cap(s, "The Vietnam Veterans Memorial, Washington, D.C. (Gary Todd, CC0)", 10.14, 0.88 + h_mr + 0.02, 2.46, "cap_reflect",
        h=0.44, size=7.5)

    # four aftershocks
    s.line(0.75, 4.18, 7.92, 4.18, color=INK, width=1.7, alpha=0.86, name="af_rule")
    s.text("FOUR AFTERSHOCKS", 0.78, 4.26, 4.0, 0.22, size=9.0, bold=True, font=F_COND, color=RED, char_spacing=1.5, name="af_lab")
    afs = [
        ("THE DRAFT ENDS · 1973", "Conscription ended; the all-volunteer force began on 1 July 1973."),
        ("THE WALL · 1982", "Maya Lin's memorial dedicated in Washington; more than 58,000 names."),
        ("THE SYNDROME", "“No more Vietnams” became a watchword of U.S. foreign policy for a generation."),
        ("NORMALIZATION · 1995", "U.S. embargo lifted in 1994; full diplomatic relations restored in 1995."),
    ]
    for i, (ttl, desc) in enumerate(afs):
        x = 0.78 + i * 1.82
        s.line(x, 4.60, x + 1.68, 4.60, color=INK, width=0.7, alpha=0.55, name=f"af_t{i+1}")
        s.text(ttl, x, 4.70, 1.68, 0.38, size=11.6, bold=True, font=F_SERIF, color=INK, line_spacing=1.0, name=f"af_h{i+1}")
        s.text(desc, x, 5.12, 1.68, 0.86, size=8.4, color=INK2, font=F_SERIF, line_spacing=1.10, name=f"af_d{i+1}")
    s.line(0.75, 6.12, 7.92, 6.12, color=INK, width=0.7, alpha=0.4, name="af_rule2")
    s.text("The war’s living legacies: a memorial that receives millions of visitors a year; a military that fights without "
           "a draft; and a foreign-policy debate in which “another Vietnam” is still a warning.", 0.78, 6.22, 7.06, 0.50,
           size=9.2, italic=True, font=F_SERIF, color=INK2, line_spacing=1.12, name="af_note")

    # right bottom quote block
    s.line(8.14, 4.24, 12.58, 4.24, color=INK, width=1.6, alpha=0.84, name="leg_rule")
    s.text("“", 8.08, 4.18, 0.6, 0.6, size=56, bold=True, font=F_MAST, color=RED, name="leg_qmark")
    s.text("The war ended in 1975. The argument over what it meant never did.", 8.58, 4.48, 4.02, 0.98, size=19.2,
           italic=True, font=F_SERIF, color=INK, line_spacing=1.08, name="leg_quote")
    s.text("— EDITORIAL, THE SUNDAY LEDGER", 9.36, 5.46, 3.2, 0.20, size=7.8, bold=True, font=F_COND, color=GRAY, char_spacing=1.1, align="right", name="leg_attrib")
    s.line(8.58, 5.84, 12.56, 5.84, color=INK, width=0.7, alpha=0.5, name="leg_rule2")
    s.text("Vietnam remains a benchmark for debates over intervention, military credibility and the gap between what "
           "governments say and what citizens believe. For the Vietnamese diaspora and for American veterans, memory is "
           "still lived — not settled.", 8.58, 5.94, 3.98, 0.78, size=9.2, color=INK2, font=F_SERIF, line_spacing=1.12,
           name="leg_body")

    tl = s.animate(auto=True)
    anim_head(tl)
    tl.after_prev("eyebrow", "fade", duration=260, label="eyebrow")
    tl.with_prev("headline", "wipe", direction="up", duration=600, delay=30, ease="out", label="headline")
    tl.with_prev("deck", "wipe", direction="right", duration=540, delay=140, ease="out")
    tl.after_prev("p_wall", "zoom", duration=600, ease="out", label="wall")
    tl.with_prev("cap_wall", "fade", duration=280, delay=420)
    tl.with_prev("body1", "wipe", direction="up", duration=420, delay=100, ease="out", label="body")
    tl.with_prev("body2", "wipe", direction="up", duration=420, delay=190, ease="out")
    tl.after_prev("p_reflect", "zoom", duration=520, ease="out", label="reflect")
    tl.with_prev("p_reflect", "spin", by=360, duration=560, ease="out")
    tl.with_prev("cap_reflect", "fade", duration=280, delay=380)
    tl.after_prev("af_rule", "wipe", direction="right", duration=520, ease="out", label="aftershocks")
    tl.with_prev("af_lab", "fade", duration=240, delay=80)
    tl.with_prev("af_rule2", "wipe", direction="right", duration=460, delay=120, ease="out")
    tl.with_prev("af_note", "fade", duration=320, delay=200)
    for i in range(4):
        d = 100 + i * 100
        tl.with_prev(f"af_t{i+1}", "wipe", direction="right", duration=300, delay=d, ease="out")
        tl.with_prev(f"af_h{i+1}", "wipe", direction="up", duration=340, delay=d + 30, ease="out")
        tl.with_prev(f"af_d{i+1}", "fade", duration=280, delay=d + 80)
    tl.after_prev("leg_rule", "wipe", direction="right", duration=480, ease="out", label="quote")
    tl.with_prev("leg_qmark", "zoom", duration=320, delay=60, ease="out")
    tl.with_prev("leg_quote", "wipe", direction="up", duration=600, delay=100, ease="out", label="lq")
    tl.with_prev("leg_attrib", "fade", duration=260, delay=480)
    tl.with_prev("leg_rule2", "wipe", direction="right", duration=420, delay=280, ease="out")
    tl.with_prev("leg_body", "fade", duration=360, delay=340)
    anim_foot(tl)

    cues = [
        SoundCue("whoosh", tick(tl, "headline", -30), gain=0.22, params={"dur": 0.4}),
        SoundCue("chime", tick(tl, "headline", 80), gain=0.22, params={"freq": 392.0, "dur": 1.5}),
        SoundCue("whoosh", tick(tl, "wall", -40), gain=0.24, params={"dur": 0.46, "f0": 180, "f1": 1100}),
        SoundCue("whoosh", tick(tl, "reflect", -40), gain=0.24, params={"dur": 0.44, "f0": 220, "f1": 1400, "seed": 6}),
        SoundCue("whoosh", tick(tl, "aftershocks", -40), gain=0.24, params={"dur": 0.44, "f0": 200, "f1": 1200}),
        *[SoundCue("ping", tick(tl, "aftershocks", 110 + i * 100), gain=0.18, params={"freq": 660 + i * 80}) for i in range(4)],
        SoundCue("ping", tick(tl, "quote", 80), gain=0.24, params={"freq": 523.25}),
        SoundCue("chime", tick(tl, "lq", 120), gain=0.26, params={"freq": 440.0, "dur": 1.8}),
        SoundCue("sparkle", tick(tl, "lq", 420), gain=0.18, params={"dur": 1.0, "seed": 21}),
    ]
    hold = 1900
    slide_sound(s, tl, cues, "v13_legacy", 65.41, hold, pad_gain=0.115, pad_chord=(1.0, 1.25, 1.5, 2.0, 2.5))
    s.transition("fade", duration_ms=480, advance_after=hold)
    s.notes("LEGACY. The Vietnam Veterans Memorial (designed by Maya Lin) was dedicated in 1982 and lists more than 58,000 names; it receives millions of visitors annually (NPS). The U.S. ended conscription in 1973 and moved to the all-volunteer force (1 July 1973). "
            "The 'Vietnam syndrome' describes post-1975 reluctance to commit U.S. ground forces in open-ended conflicts. The U.S. trade embargo was lifted in February 1994 and diplomatic relations were normalized on 11 July 1995. "
            "The closing quote and final note are the deck's editorial voice, clearly labelled as such.\n\n"
            + VA.credit_note(["memorial_veteran", "memorial_reflection"]))


# ===========================================================================
# SLIDE 14 — SOURCES & CREDITS
# ===========================================================================
def slide_credits(deck: Deck) -> None:
    s = deck.add_slide()
    add_bg(s, "paper")
    page_head(s, "THE RECORD  ·  SOURCES & CREDITS", 14)
    eyebrow(s, "SOURCES & CREDITS  /  THE RECORD", 0.76, 0.72, 6.2)
    s.text("The record.", 0.73, 0.92, 5.2, 0.84, size=52, bold=True, font=F_SERIF, color=INK, name="headline")
    s.text("Every fact has a source; every photograph has a credit.", 0.76, 1.78, 7.6, 0.36, size=15.0, italic=True,
           font=F_SERIF, color=INK2, name="deck")

    # sources (left)
    s.line(0.75, 2.34, 6.04, 2.34, color=INK, width=1.8, alpha=0.86, name="src_rule")
    s.text("SOURCES", 0.78, 2.42, 3.0, 0.22, size=9.2, bold=True, font=F_COND, color=RED, char_spacing=1.8, name="src_lab")
    sources = [
        ("ENCYCLOPAEDIA BRITANNICA", "“Vietnam War,” “Tet Offensive,” “Geneva Accords,” “Gulf of Tonkin Resolution,” “My Lai Massacre,” “Kent State shooting,” “Vietnam Veterans Memorial.” britannica.com"),
        ("U.S. NATIONAL ARCHIVES (NARA)", "“Vietnam War U.S. Military Fatal Casualty Statistics” — 58,220 records; yearly counts incl. 16,899 deaths in 1968. archives.gov"),
        ("U.S. DEPT. OF STATE · OFFICE OF THE HISTORIAN", "Milestones: “The Gulf of Tonkin and Escalation, 1964”; “The Tet Offensive, 1968”; “Ending the Vietnam War, 1969–1973.” history.state.gov"),
        ("CONGRESSIONAL RESEARCH SERVICE", "“American War and Military Operations Casualties: Lists and Statistics” — 153,303 wounded. congress.gov"),
        ("U.S. SENATE / NATIONAL ARCHIVES", "“Tonkin Gulf Resolution (1964)” — Senate 88–2, House 416–0; signed 10 August 1964. senate.gov · archives.gov"),
        ("STELLMAN & STELLMAN (2018), PMC; CRS", "Herbicide spraying in Vietnam, 1961–71 — more than 20 million gallons; Agent Orange and dioxin. pmc.ncbi.nlm.nih.gov"),
        ("BUNK HISTORY / BOMBING MISSIONS", "More than 7.5 million tons of bombs dropped on Vietnam, Laos and Cambodia, 1965–75. bunkhistory.org"),
        ("VIETNAM VETERANS MEMORIAL FUND", "“The Final Act” — Paris Peace Accords; Operation Homecoming (591 POWs returned); last U.S. combat troops, 29 March 1973. vvmf.org"),
        ("WIKIPEDIA (CROSS-CHECK OF DATES & SEQUENCE)", "“Vietnam War,” “First Indochina War,” “Battle of Dien Bien Phu,” “1954 Geneva Conference,” “Gulf of Tonkin incident,” “Operation Rolling Thunder,” “Battle of Ia Drang,” “Tet Offensive,” “My Lai massacre,” “Vietnamization,” “Cambodian campaign,” “Pentagon Papers,” “Kent State shootings,” “Operation Linebacker II,” “Paris Peace Accords,” “Fall of Saigon,” “Operation Frequent Wind,” “Agent Orange,” “Ho Chi Minh,” “Vietnam Veterans Memorial.”"),
    ]
    y = 2.68
    for i, (lab, txt) in enumerate(sources):
        s.text(lab, 0.78, y, 5.20, 0.18, size=7.9, bold=True, font=F_COND, color=RED, char_spacing=1.0, name=f"src_h{i+1}")
        # estimate height by character count at ~118 chars per line for 7.1pt over 5.2in
        nlines = max(1, math.ceil(len(txt) / 116))
        h = nlines * 0.108 + 0.055
        s.text(txt, 0.78, y + 0.17, 5.22, h, size=7.1, color=INK2, font=F_SERIF, line_spacing=1.04, name=f"src_t{i+1}")
        y += 0.17 + h
        s.line(0.78, y - 0.045, 5.98, y - 0.045, color=INK, width=0.4, alpha=0.22, name=f"src_r{i+1}")
    s.text("Figures are approximate public estimates and vary by source. No maps were drawn for this deck: every graphic is "
           "typographic, photographic or an original paper/stamp asset. Full photo URLs and notes are in the speaker notes.",
           0.78, max(y + 0.04, 6.44), 5.20, 0.44, size=7.2, italic=True, font=F_SERIF, color=GRAY, line_spacing=1.08, name="src_note")

    # photographs (right)
    s.line(6.42, 2.34, 12.61, 2.34, color=INK, width=1.8, alpha=0.86, name="ph_rule")
    s.text("PHOTOGRAPHS", 6.45, 2.42, 3.0, 0.22, size=9.2, bold=True, font=F_COND, color=RED, char_spacing=1.8, name="ph_lab")
    s.text("Original archival photographs, Wikimedia Commons. Public-domain U.S. Government / service-branch images, except where noted; cropped, duotoned and framed for this deck.",
           6.45, 2.68, 6.12, 0.30, size=7.2, italic=True, font=F_SERIF, color=INK2, line_spacing=1.06, name="ph_intro")
    cols = [
        ("U.S. AIR FORCE & ARMY", [
            "F-105D Thunderchiefs dropping bombs, 1966–69 (USAF; jet cutout from this photo).",
            "F-105 Thunderchiefs bombing through low cloud, 14 June 1966 (Lt. Col. Cecil J. Poss).",
            "F-105 hit by an SA-2 missile, 1968 (USAF).",
            "UH-1H Hueys inserting ARVN troops, Kham Duc, 12 July 1970 (USAF).",
            "Khe Sanh LAPES C-130 drop, 1968 (USAF).",
            "Lt. Kathleen M. Sullivan treating a child, 1967 (USAF).",
            "UH-1D at Ia Drang, 1965 (U.S. Army).",
            "Ranch Hand defoliant spraying, 1969 (SPC5 Brian K. Grigsby, U.S. Army).",
            "LBJ signs Gulf of Tonkin Resolution, 1964 (Cecil W. Stoughton).",
        ]),
        ("U.S. NAVY & MARINES", [
            "A-6A Intruders of VA-196, 20 December 1968 (U.S. Navy).",
            "A-4E Skyhawks, 1967 (LCDR Jerry Breast, USN).",
            "Tonkin torpedo boats, 2 August 1964 (photo from USS Maddox, USN).",
            "Marine at Da Nang, 3 August 1965 (USMC / National Archives).",
            "C-130 burning at Tan Son Nhut, 29 April 1975 (USMC).",
            "Refugees aboard a U.S. carrier, Operation Frequent Wind, 1975 (U.S. Marines).",
            "Marines wounded at Hue, 6 February 1968 (Sgt. William F. Dickman, USMC).",
        ]),
        ("ARCHIVES, AGENCIES & INDIVIDUALS", [
            "Dien Bien Phu, 1954 (Vietnam People's Army).",
            "Ho Chi Minh, 1946; Geneva Conference, 1954 (U.S. Army); NLF troops, 1968 (U.S. Army / CARL); Saigon smoke, 1968 (U.S. Army / NARA); Ho Chi Minh Trail supplies, c. 1965.",
            "Ngo Dinh Diem (RVN Press & Information Office).",
            "ARVN Rangers, Saigon, 1968 (U.S. military).",
            "Flower Power, 21 October 1967 (S.Sgt. Albert R. Simpson, U.S. Army).",
            "March on the Pentagon, 21 October 1967 (Frank Wolfe / LBJ Library).",
            "Illinois delegates, 1968 Democratic Convention (Warren K. Leffler / Library of Congress).",
            "Nixon on Cambodia, 30 April 1970 (Jack E. Kightlinger / White House).",
            "Nixon greeting a 1st Infantry Division soldier, 30 July 1969 (Nixon Library).",
            "Paris Peace Accords signing, 27 January 1973 (Robert LeRoy Knudsen / U.S. Army).",
            "Vietnam Veterans Memorial reflection, 2009 (Gary Todd, CC0).",
            "Marine at the Vietnam Veterans Memorial, 2002 (Meutia Chaerani & Indradi Soemardjan, CC BY 2.5).",
        ]),
    ]
    for ci, (head, lines) in enumerate(cols):
        x = 6.45 + ci * 2.07
        s.text(head, x, 3.06, 1.98, 0.32, size=7.4, bold=True, font=F_COND, color=RED, char_spacing=0.9, line_spacing=1.0, name=f"ph_h{ci+1}")
        yy = 3.38
        for li, line in enumerate(lines):
            nlines = max(1, math.ceil(len(line) / 35))
            hh = nlines * 0.096 + 0.03
            s.text(line, x, yy, 1.96, hh, size=6.9, color=INK2, font=F_SERIF, line_spacing=1.02, name=f"ph_c{ci+1}_{li+1}")
            yy += hh + 0.015
    s.line(6.45, 6.38, 12.58, 6.38, color=INK, width=0.8, alpha=0.55, name="method_rule")
    s.text("METHOD & COLOPHON", 6.45, 6.45, 2.4, 0.18, size=7.8, bold=True, font=F_COND, color=RED, char_spacing=1.2, name="method_lab")
    s.text("Base photograph metadata and licence text: Wikimedia Commons file pages (linked in speaker notes). CC BY 2.5 image used with attribution and without endorsement. "
           "Everything else — layout, stamps, torn/arch/stamp frames, paper textures and soundtracks — is an original creation built with KinetiDeck 0.2.",
           6.45, 6.63, 6.12, 0.32, size=6.7, color=GRAY, font=F_SERIF, line_spacing=1.04, name="method_txt")

    tl = s.animate(auto=True)
    anim_head(tl)
    tl.after_prev("eyebrow", "fade", duration=260, label="eyebrow")
    tl.with_prev("headline", "wipe", direction="up", duration=560, delay=20, ease="out", label="headline")
    tl.with_prev("deck", "fade", duration=360, delay=160)
    tl.after_prev("src_rule", "wipe", direction="right", duration=500, ease="out", label="sources")
    tl.with_prev("src_lab", "fade", duration=220, delay=80)
    for i in range(len(sources)):
        d = 80 + i * 45
        tl.with_prev(f"src_h{i+1}", "fade", duration=200, delay=d)
        tl.with_prev(f"src_t{i+1}", "fade", duration=240, delay=d + 25)
        tl.with_prev(f"src_r{i+1}", "wipe", direction="right", duration=260, delay=d + 20, ease="out")
    tl.with_prev("src_note", "fade", duration=300, delay=520)
    tl.with_prev("ph_rule", "wipe", direction="right", duration=500, delay=80, ease="out", label="photos")
    tl.with_prev("ph_lab", "fade", duration=220, delay=120)
    tl.with_prev("ph_intro", "fade", duration=300, delay=150)
    for ci in range(3):
        tl.with_prev(f"ph_h{ci+1}", "fade", duration=240, delay=200 + ci * 80)
    for ci in range(3):
        for li in range(len(cols[ci][1])):
            tl.with_prev(f"ph_c{ci+1}_{li+1}", "fade", duration=220, delay=240 + ci * 70 + li * 28)
    tl.with_prev("method_rule", "wipe", direction="right", duration=420, delay=420, ease="out")
    tl.with_prev("method_lab", "fade", duration=220, delay=460)
    tl.with_prev("method_txt", "fade", duration=300, delay=500)
    anim_foot(tl)

    cues = [
        SoundCue("whoosh", tick(tl, "headline", -30), gain=0.20, params={"dur": 0.4}),
        SoundCue("chime", tick(tl, "headline", 60), gain=0.22, params={"freq": 523.25, "dur": 1.4}),
        SoundCue("whoosh", tick(tl, "sources", -40), gain=0.22, params={"dur": 0.44, "f0": 200, "f1": 1200}),
        *[SoundCue("click", tick(tl, "sources", 100 + i * 90), gain=0.14, params={"freq": 1300 + i * 30, "dur": 0.04}) for i in range(6)],
        SoundCue("whoosh", tick(tl, "photos", -40), gain=0.22, params={"dur": 0.44, "f0": 220, "f1": 1300}),
        *[SoundCue("ping", tick(tl, "photos", 210 + i * 100), gain=0.14, params={"freq": 660 + i * 60}) for i in range(4)],
        SoundCue("chime", tick(tl, "photos", 620), gain=0.20, params={"freq": 659.25, "dur": 1.6}),
        SoundCue("sparkle", tick(tl, "photos", 760), gain=0.16, params={"dur": 1.0, "seed": 8}),
    ]
    hold = 3200
    slide_sound(s, tl, cues, "v14_credits", 73.42, hold, pad_gain=0.105, pad_chord=(1.0, 1.25, 1.5, 2.0))
    s.transition("fade", duration_ms=480, advance_after=hold)
    s.notes("SOURCES & CREDITS — full references and links.\n\n" + "\n".join(f"- {k}: {v}" for k, v in SOURCES) + "\n\n" + PHOTO_LICENSES + "\n\n" + VA.credit_note(list(VA.PHOTO_SPECS.keys())) + "\n\nOpening jet cutout is derived from the USAF photograph “F-105Ds 34th TFS drop bombs on Vietnam.jpg” (public domain).")


def slide_credits_v2(deck: Deck) -> None:
    s = deck.add_slide()
    add_bg(s, "paper")
    page_head(s, "THE RECORD  ·  SOURCES & CREDITS", 14)
    eyebrow(s, "SOURCES & CREDITS  /  THE RECORD", 0.76, 0.72, 6.2)
    s.text("The record.", 0.73, 0.92, 5.2, 0.84, size=52, bold=True, font=F_SERIF, color=INK, name="headline")
    s.text("Every fact has a source; every photograph has a credit.", 0.76, 1.78, 7.6, 0.36, size=15.0, italic=True,
           font=F_SERIF, color=INK2, name="deck")

    # ---- sources: two columns, left
    s.line(0.75, 2.34, 7.10, 2.34, color=INK, width=1.8, alpha=0.86, name="src_rule")
    s.text("SOURCES", 0.78, 2.42, 3.0, 0.22, size=9.2, bold=True, font=F_COND, color=RED, char_spacing=1.8, name="src_lab")
    sources = [
        ("ENCYCLOPAEDIA BRITANNICA", "“Vietnam War,” “Tet Offensive,” “Geneva Accords,” “Gulf of Tonkin Resolution,” “Vietnam Veterans Memorial.” britannica.com"),
        ("U.S. NATIONAL ARCHIVES (NARA)", "“Vietnam War U.S. Military Fatal Casualty Statistics”: 58,220 records; 16,899 deaths in 1968. archives.gov"),
        ("U.S. DEPT. OF STATE · OFFICE OF THE HISTORIAN", "Milestones: “Gulf of Tonkin and Escalation, 1964”; “Tet Offensive, 1968”; “Ending the Vietnam War, 1969–73.” history.state.gov"),
        ("CONGRESSIONAL RESEARCH SERVICE", "“American War and Military Operations Casualties”: 153,303 wounded in action (not mortal). congress.gov"),
        ("U.S. SENATE / NATIONAL ARCHIVES", "“Tonkin Gulf Resolution (1964)”: Senate 88–2, House 416–0; signed 10 August 1964. senate.gov · archives.gov"),
        ("STELLMAN & STELLMAN (2018), PMC; CRS", "Herbicides sprayed in Vietnam, 1961–71: more than 20 million gallons; Agent Orange and dioxin. pmc.ncbi.nlm.nih.gov"),
        ("BUNK HISTORY / BOMBING MISSIONS", "More than 7.5 million tons of bombs dropped on Vietnam, Laos and Cambodia, 1965–75. bunkhistory.org"),
        ("VIETNAM VETERANS MEMORIAL FUND", "“The Final Act”: Paris Peace Accords; 591 POWs returned; last U.S. combat troops left 29 March 1973. vvmf.org"),
        ("WIKIPEDIA (CROSS-CHECK OF DATES & SEQUENCE)", "20+ articles incl. “Vietnam War,” “Tet Offensive,” “Operation Rolling Thunder,” “Vietnamization,” “Fall of Saigon,” “Agent Orange.” en.wikipedia.org"),
    ]
    splits = [sources[:5], sources[5:]]
    for ci, group in enumerate(splits):
        x = 0.78 + ci * 3.20
        y = 2.68
        for li, (lab, txt) in enumerate(group):
            s.text(lab, x, y, 3.04, 0.18, size=7.9, bold=True, font=F_COND, color=RED, char_spacing=0.9, name=f"src_h{ci+1}_{li+1}")
            nlines = max(1, math.ceil(len(txt) / 52))
            h = nlines * 0.142 + 0.04
            s.text(txt, x, y + 0.16, 3.08, h, size=7.5, color=INK2, font=F_SERIF, line_spacing=1.05, name=f"src_t{ci+1}_{li+1}")
            slot = 0.66
            s.line(x, y + slot - 0.08, x + 3.08, y + slot - 0.08, color=INK, width=0.4, alpha=0.22, name=f"src_r{ci+1}_{li+1}")
            y += slot

    # ---- photograph credits: two columns, right
    s.line(7.34, 2.34, 12.61, 2.34, color=INK, width=1.8, alpha=0.86, name="ph_rule")
    s.text("PHOTOGRAPHS", 7.37, 2.42, 3.0, 0.22, size=9.2, bold=True, font=F_COND, color=RED, char_spacing=1.8, name="ph_lab")
    blocks = [
        (0, "ph_af", "U.S. AIR FORCE & ARMY",
         "F-105D Thunderchiefs dropping bombs, 1966–69 (USAF; opening-jet cutout from this photo); F-105s through low cloud, 14 June 1966 (Lt. Col. Cecil J. Poss); F-105 hit by SA-2, 1968; UH-1H Hueys, Kham Duc, 12 July 1970; Khe Sanh LAPES C-130, 1968; Lt. Kathleen M. Sullivan, 1967; UH-1D at Ia Drang, 1965 (U.S. Army); Ranch Hand spraying, 1969 (SPC5 Brian K. Grigsby, U.S. Army); LBJ signs Tonkin resolution, 1964 (Cecil W. Stoughton)."),
        (0, "ph_nv", "U.S. NAVY & MARINES",
         "A-6A Intruders of VA-196, 20 December 1968 (USN); A-4E Skyhawks, 1967 (LCDR Jerry Breast, USN); Tonkin torpedo boats, 2 August 1964 (USS Maddox photo); Marine at Da Nang, 3 August 1965 (USMC / NARA); C-130 burning at Tan Son Nhut, 29 April 1975 (USMC); refugees on a U.S. carrier, Operation Frequent Wind, 1975; Marines wounded at Hue, 6 February 1968 (Sgt. William F. Dickman, USMC)."),
        (1, "ph_ar", "ARCHIVES, AGENCIES & INDIVIDUALS",
         "Dien Bien Phu, 1954 (VPA); Ho Chi Minh, 1946 (unknown); Geneva Conference, 1954 (U.S. Army); Ngo Dinh Diem (RVN Press Office); NLF Main Force troops, 1968 (U.S. Army / CARL); Ho Chi Minh Trail supplies, c. 1965 (unknown); ARVN Rangers, 1968 and Saigon smoke, 1968 (U.S. Army / NARA); Flower Power, 21 October 1967 (S.Sgt. Albert R. Simpson, U.S. Army); March on the Pentagon, 21 October 1967 (Frank Wolfe / LBJ Library); Illinois delegates, 1968 DNC (Warren K. Leffler / LOC); Nixon on Cambodia, 30 April 1970 (Jack E. Kightlinger / White House); Nixon greeting a 1st ID soldier, 30 July 1969 (Nixon Library); Paris Peace Accords signing, 27 January 1973 (Robert LeRoy Knudsen / U.S. Army)."),
        (1, "ph_lic", "LICENCES & NOTES",
         "Public-domain U.S. Government / service-branch photographs except: Vietnam Veterans Memorial reflection, 2009 (Gary Todd, CC0); Marine at the Vietnam Veterans Memorial, 2002 (Meutia Chaerani & Indradi Soemardjan, CC BY 2.5 — attribution given; no endorsement). All images cropped, duotoned and framed here."),
    ]
    # column 0: Air Force block, then Navy block; column 1: Archives, then licences
    col_y = {0: 2.70, 1: 2.70}
    for ci, bid, head, txt in blocks:
        x = 7.37 + ci * 2.66
        y = col_y[ci]
        s.text(head, x, y, 2.46, 0.22, size=7.6, bold=True, font=F_COND, color=RED, char_spacing=0.7, name=f"{bid}_h")
        nlines = max(1, math.ceil(len(txt) / 35))
        h = nlines * 0.102 + 0.06
        s.text(txt, x, y + 0.18, 2.40, h, size=6.6, color=INK2, font=F_SERIF, line_spacing=1.04, name=f"{bid}_t")
        col_y[ci] = y + 0.18 + h + 0.14

    # ---- bottom method strip
    s.line(0.75, 6.22, 12.61, 6.22, color=INK, width=1.0, alpha=0.65, name="method_rule")
    s.text("METHOD & COLOPHON", 0.78, 6.29, 2.4, 0.20, size=8.4, bold=True, font=F_COND, color=RED, char_spacing=1.3, name="method_lab")
    s.text("Figures are approximate public estimates and vary by source. No maps were drawn for this presentation: every graphic is typographic, photographic or an original paper/stamp asset. "
           "Text, layout, backgrounds, stamps, torn/arch/stamp frames and soundtracks are original creations built with KinetiDeck 0.2. Full source and photo URLs are listed in the speaker notes.",
           2.74, 6.28, 9.86, 0.52, size=8.0, color=INK2, font=F_SERIF, line_spacing=1.08, name="method_txt")

    tl = s.animate(auto=True)
    anim_head(tl)
    tl.after_prev("eyebrow", "fade", duration=260, label="eyebrow")
    tl.with_prev("headline", "wipe", direction="up", duration=560, delay=20, ease="out", label="headline")
    tl.with_prev("deck", "fade", duration=360, delay=160)
    tl.after_prev("src_rule", "wipe", direction="right", duration=500, ease="out", label="sources")
    tl.with_prev("src_lab", "fade", duration=220, delay=80)
    for ci, group in enumerate(splits):
        for li in range(len(group)):
            d = 90 + li * 70 + ci * 40
            tl.with_prev(f"src_h{ci+1}_{li+1}", "fade", duration=200, delay=d)
            tl.with_prev(f"src_t{ci+1}_{li+1}", "fade", duration=240, delay=d + 25)
            tl.with_prev(f"src_r{ci+1}_{li+1}", "wipe", direction="right", duration=260, delay=d + 20, ease="out")
    tl.with_prev("ph_rule", "wipe", direction="right", duration=500, delay=80, ease="out", label="photos")
    tl.with_prev("ph_lab", "fade", duration=220, delay=120)
    for ci, bid, head, txt in blocks:
        d = 150 + (120 if ci == 1 else 0)
        tl.with_prev(f"{bid}_h", "fade", duration=220, delay=d)
        tl.with_prev(f"{bid}_t", "fade", duration=260, delay=d + 30)
    tl.with_prev("method_rule", "wipe", direction="right", duration=460, delay=420, ease="out")
    tl.with_prev("method_lab", "fade", duration=220, delay=460)
    tl.with_prev("method_txt", "fade", duration=300, delay=500)
    anim_foot(tl)

    cues = [
        SoundCue("whoosh", tick(tl, "headline", -30), gain=0.20, params={"dur": 0.4}),
        SoundCue("chime", tick(tl, "headline", 60), gain=0.22, params={"freq": 523.25, "dur": 1.4}),
        SoundCue("whoosh", tick(tl, "sources", -40), gain=0.22, params={"dur": 0.44, "f0": 200, "f1": 1200}),
        *[SoundCue("click", tick(tl, "sources", 100 + i * 80), gain=0.14, params={"freq": 1300 + i * 30, "dur": 0.04}) for i in range(6)],
        SoundCue("whoosh", tick(tl, "photos", -40), gain=0.22, params={"dur": 0.44, "f0": 220, "f1": 1300}),
        *[SoundCue("ping", tick(tl, "photos", 160 + i * 90), gain=0.14, params={"freq": 660 + i * 60}) for i in range(4)],
        SoundCue("chime", tick(tl, "photos", 560), gain=0.20, params={"freq": 659.25, "dur": 1.6}),
        SoundCue("sparkle", tick(tl, "photos", 700), gain=0.16, params={"dur": 1.0, "seed": 8}),
    ]
    hold = 3200
    slide_sound(s, tl, cues, "v14_credits", 73.42, hold, pad_gain=0.105, pad_chord=(1.0, 1.25, 1.5, 2.0))
    s.transition("fade", duration_ms=480, advance_after=hold)
    s.notes("SOURCES & CREDITS — full references and links.\n\n" + "\n".join(f"- {k}: {v}" for k, v in SOURCES) + "\n\n" + PHOTO_LICENSES + "\n\n" + VA.credit_note(list(VA.PHOTO_SPECS.keys())) + "\n\nOpening jet cutout is derived from the USAF photograph “F-105Ds 34th TFS drop bombs on Vietnam.jpg” (public domain).")


# ===========================================================================
# BUILD
# ===========================================================================
def build(force_assets: bool = False) -> Deck:
    VA.ensure_assets(force=force_assets)
    SND.mkdir(parents=True, exist_ok=True)
    deck = Deck("Vietnam: The Long War", subtitle="A 1960s newspaper special report in 14 pages", theme=TH)
    slide_front(deck)
    slide_colonial(deck)
    slide_paperwar(deck)
    slide_1965(deck)
    slide_airwar(deck)
    slide_groundwar(deck)
    slide_hanoi(deck)
    slide_tet(deck)
    slide_homefront(deck)
    slide_nixon(deck)
    slide_fall(deck)
    slide_cost(deck)
    slide_legacy(deck)
    slide_credits_v2(deck)
    return deck


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "out" / "vietnam.pptx"
    if "--assets" in sys.argv:
        VA.ensure_assets(force=True)
        print("Assets rebuilt in", ASSETS)
    else:
        build().save(out)
        print(f"Saved {out}")
