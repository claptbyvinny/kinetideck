# AGENTS.md — How an AI agent builds decks in this workspace

You are inside **KinetiDeck**, an animation-first PowerPoint workspace.
Everything needed is in this folder: the `kinetideck` Python library, ffmpeg
bundled through `imageio-ffmpeg`, optional PowerPoint COM automation for QA,
docs, reference XML, example deck sources/assets and a starter project.

First-time setup (creates `.venv`, installs the package, runs `kd doctor`):

```powershell
powershell -ExecutionPolicy Bypass -File scripts\setup.ps1
```

or manually: `pip install -e ".[dev]"` (Python 3.11+), then use `kd ...`.
On a machine without `.venv`, replace `.\kd.cmd` below with `kd`.

**Read this whole file before editing decks.** Deep references:

- `docs/ANIMATION_MECHANICS.md` — verified OOXML timing/transition/media rules & dead paths
- `docs/PREVIEW_AND_QA.md` — validation, playback export, contact sheets, telemetry, quirks
- `docs/MEDIA_SOUND_AND_MOTION.md` — synth sound catalogue, cue sync, motion renderer, embedding
- `reference/powerpoint_ground_truth/` — real PowerPoint-generated timing XML samples

---

## 1. Workspace map

```
kinetideck/
├─ .venv/                     local Python env created by setup (git-ignored, not committed)
├─ kd.cmd                     Windows wrapper: .\kd.cmd <command>  (runs .venv\Scripts\python -m kinetideck)
├─ kinetideck/                the library
│  ├─ deck.py                 Deck, SlideBuilder, ShapeRef (layout, shapes, text, media, save)
│  ├─ anim.py                 Timeline, effects, path helpers, scheduler
│  ├─ timing.py               Timeline -> <p:timing> OOXML compiler
│  ├─ transitions.py          morph/fade/push/wipe/cover/zoom + advTm
│  ├─ media.py                ffmpeg discovery, posters, audio patch, star analysis helpers
│  ├─ synth.py                procedural sounds + cue mixer + WAV writer
│  ├─ motion.py               frame-accurate Pillow/NumPy -> MP4/GIF renderer, particles, easing
│  ├─ render.py               software preview renderer (Pillow+NumPy+ffmpeg, no PowerPoint needed)
│  ├─ preview.py              structural check, optional COM validate, preview export, storyboard, telemetry
│  ├─ scaffold.py             `kd new` project template
│  └─ cli.py                  `kd` command line
├─ examples/01_showcase.py    full 8-slide showcase deck (source of truth for API usage)
├─ examples/02_fighters.py    fighter comparison deck; raw photos in examples/assets/fighters/
├─ examples/03_napoleon.py    Napoleon deck + napoleon_art.py; raw art in examples/assets/napoleon/
├─ examples/04_vietnam.py     Vietnam newspaper deck + vietnam_art.py; raw photos in examples/assets/vietnam/
├─ examples/assets/           committed source images + credits (docs in assets/README.md)
├─ projects/                  agent projects (scaffold with `kd new`)
├─ projects/starter/          freshly scaffolded starter project source
├─ out/                       generated outputs (git-ignored): decks, assets, review folders
├─ tests/                     pytest suite (core + optional COM smoke)
├─ reference/                 real PowerPoint timing/transition XML ground truth
├─ docs/                      mechanics, QA, media/sound reference
└─ scripts/setup.ps1          create .venv, install package, run doctor
```

## 2. Golden workflow (follow in order)

1. **Plan the story** (3–8 slides): one clear message per slide, decide
   whether each slide is auto-running (`Timeline(auto=True)`) or click-driven
   (`Timeline(auto=False)` default). Decide where sound and custom motion help.
2. **Scaffold** (new deck) or edit an existing project:
   ```powershell
   .\kd.cmd new mydeck --title "My Deck"      # creates projects/mydeck/deck.py + README
   ```
   `deck.py` must define `build() -> Deck`.
3. **Compose layout** with `Deck` / `SlideBuilder` (see §3).
4. **Animate** with `slide.animate(...)` (see §4) — use only effects in the
   catalogue; label effects you will cue sound against.
5. **Sound** (optional) with `kinetideck.synth` + `Timeline.cue_time(label)`
   (see §5).
6. **Motion graphics** (optional) with `kinetideck.motion.render_video` +
   `slide.video` / `slide.image("*.gif")` (see §6).
7. **Build + review**:
   ```powershell
   .\kd.cmd build projects\mydeck\deck.py --review
   ```
   This runs `build()`, saves `projects/mydeck/out/deck.pptx`, validates it,
   renders a preview video (software renderer by default; exact preview plan,
   auto-runs triggers/click-media, mixes SFX), and writes
   `projects/mydeck/out/review/` (`review_report.md`, `storyboard_*.png`,
   `motion_report.json`, `timeline.txt`, `preview.mp4`).
   Add `--renderer powerpoint` to use the optional real PowerPoint engine on
   Windows; without PowerPoint everything still works (COM validation is
   reported as skipped).
8. **Inspect the review**: read `review_report.md`, open the contact sheets
   as images, check motion/audio windows and timeline. Fix and repeat. Only
   report done when validation PASSes and the contact sheets look right.

> **Never hand-edit OOXML timing XML inside a deck.** Edit `deck.py` and rebuild.
> You *may* read `reference/` and `docs/` to understand the generated XML.

## 3. Layout API (`kinetideck.deck`)

```python
from kinetideck import Deck, Theme, path_circle, path_arc, path_cubic, path_polyline
from kinetideck.synth import SoundCue, make_soundtrack

theme = Theme.midnight()          # also .aurora(), .paper(), .blueprint(), or Theme(...)
deck = Deck("Title", subtitle="…", theme=theme)   # 13.333 × 7.5 in (16:9)

s = deck.add_slide(
    transition="fade",             # "morph" | "fade" | "push" | "wipe" | "cover" | "zoom" | "cut" | None
    transition_ms=500,
    advance_after_ms=900,          # optional auto-advance hold (see §4 auto vs click)
    background="#070B18",          # optional; defaults to themed gradient
)
```

All dimensions are **inches**; font sizes are **points**. Every shape gets a
unique `name` you use to target animations. Duplicate names on one slide
raise an error. `name` defaults to `kind_N` if omitted.

| Call | Purpose / key options |
|---|---|
| `s.text(text, x, y, w, h, size=24, color=theme.text, font=theme.font, bold=False, italic=False, align="left", valign="top", line_spacing=None, char_spacing=0, margins=(0,0,0,0), rotation=0, name=…)` | text box. `text` may contain `\n` for paragraphs. Set `fill=`/`line=`/`radius=` to make it a styled text card. |
| `s.rect(x, y, w, h, fill="#131D38", alpha=1.0, gradient=[(0,"#17233F"),(1,"#0F1930")], grad_angle=135, line="#5EEAD4", line_width=1, line_alpha=1, radius=0.22, dash=None, shadow={blur,dist,dir,alpha,color}, glow={radius,color,alpha}, rotation=0, text=None, size=18, color=…, bold=False, align="center", valign="middle", name=…)` | rectangle/rounded card (radius in inches; `radius=h/2` = pill). `fill=None` = no fill. `alpha` applies to fill. |
| `s.pill(x, y, w, h, …)` | rounded pill = `rect(radius=h/2)` |
| `s.ellipse(x, y, w, h, fill=…, line=…, text=…, glow=…, shadow=…, name=…)` / alias `s.circle` | ellipse/circle (supports same fill/text/effect options) |
| `s.arrow(x, y, w, h, direction="right"|"left"|"up"|"down", fill=…, name=…)` | block arrow for flows/diagrams |
| `s.line(x1, y1, x2, y2, color=…, width=2, alpha=1, dash=None, arrow=False, arrow_start=False, name=…)` | straight connector; `arrow=True` adds triangle head; wipes work nicely on thin lines |
| `s.image(path, x, y, w=None, h=None, shadow=…, border_radius=0.1, name=…)` | PNG/JPG/**GIF** (animated GIFs play in slideshow) |
| `s.video(path, x, y, w, h, autoplay=True, loop=False, volume=0.8, start_ms=0, poster=None, poster_at=0.0, name=…)` | embed MP4 (H.264/yuv420p), `autoplay=True` or click-to-play `autoplay=False`; poster extracted from frame 0 |
| `s.audio(path, autoplay=True, volume=0.8, start_ms=0, loop=False, name=…, x=None, y=None, w=None, h=None, poster=None)` | autoplay=True: invisible tiny autoplaying soundtrack; autoplay=False: click-to-play speaker icon (default 0.45 in at 0.25, 0.25; place with x/y/w/h) |
| `s.sfx(label, sound=None, *, path=None, params=None, gain=1.0, delay_ms=0, volume=0.9, loop=False, name=None)` | per-click sound effect attached to an animation `label`: plays on that click step / auto effect / trigger sequence, in PowerPoint and in software previews |
| `s.background(color=…, gradient=[(0,"#…"),(1,"#…")], angle=135)` | override themed slide background |
| `s.transition(name="fade", duration_ms=700, advance_after=None, direction=None)` | set transition after the fact (e.g. when `advance_after` depends on the timeline) |
| `s.notes("speaker notes")` | add notes |
| `s.animate(auto=False)` | get the slide's `Timeline` (created once) |
| `s.trigger("btn_name")` | shortcut for `s.animate().trigger("btn_name")` |
| `deck.save("out/deck.pptx")` | finalise transitions/timing/notes, patch audio, write `.pptx` + `<stem>.blueprint.json` |

Theme helpers: `theme.bg`, `theme.bg2`, `theme.surface`, `theme.surface2`,
`theme.text`, `theme.muted`, `theme.accent(i)`, `theme.on_accent`,
`theme.font`, `theme.font_display`, `theme.font_mono`, `theme.dark`,
`theme.dim(color, amount)`, `theme.lift(color, amount)`.  Use `theme.accent(i)`
for consistent multi-colour accents.

Design defaults that look good on the midnight theme: gradient background,
surface cards `fill=theme.surface` with `line=theme.accent(i)` at
`line_alpha=0.75–0.8`, `radius=0.22–0.26`, soft shadow
`shadow={"blur": 20, "dist": 9, "dir": 90, "alpha": 0.4}`, highlight glows on
accents, `font_display` for headings, muted body text.

## 4. Animation API (`Timeline`)

```python
tl = s.animate(auto=False)   # click-driven deck: default
tl = s.animate(auto=True)    # runs by itself from slide start (soundtrack-friendly)
```

### How a step is sequenced

- **Auto timeline** (`auto=True`): everything plays without clicks. `.click()`
  opens the next sequential block at the cursor; `.with_prev()` joins the
  current block; `.after_prev()` opens a block at the cursor. Cursor = end of
  all effects added so far (including delay/repeat/auto-reverse).
- **Click timeline** (`auto=False`): each `.click()` starts a **new click
  step** (press Space/→/click). Inside a step, first call = `.click(...)`,
  then use `.with_prev()` / `.after_prev()` to layer or chain. Calling
  `.click()` again starts the next click step.

Common keyword arguments for every call:

| kw | meaning |
|---|---|
| `duration` | ms (defaults per effect: filters/fly/zoom/grow/fill/text 500, spin 1000, path 1500, pulse 250) |
| `delay` | ms start offset inside its block |
| `ease` | `"in"` / `"out"` / `"inout"` / `"smooth"` / `"none"` → `accel`/`decel`; or pass `accel=0..1`, `decel=0..1` |
| `repeat` | multiplier, e.g. `2` or `1.5` (`repeatCount = repeat×1000`) |
| `reverse` / `auto_reverse` | `True` = play forward then back |
| `build` | `"all"` (default), `"word"`, `"letter"` — text-unit build (`p:iterate`) |
| `stagger` | ms between targets when `target` is a list, e.g. `stagger=100` |
| `label` | name for `tl.cue_time("label")` / `tl.effect_end("label")` (sound cues) and `s.sfx("label", …)` |
| `paragraph`, `paragraph_end`, `paragraph_range=(st,end)` | paragraph range for `text_color`/`bold`/`underline`/`color_pulse`; default = **all paragraphs** (`pRg 0..count-1`) |
| `mode` | `"exit"` on filter/fly effects (or use `fade_out`, `exit_wipe`, `disappear`, …) |

`target` may be a shape name (str), a `ShapeRef` returned by `s.rect(...)`, a
shape id, or a list/tuple of names (with `stagger`).

### Effect catalogue (verified — see `docs/ANIMATION_MECHANICS.md`)

| Group | `effect=` | key options |
|---|---|---|
| Entrance filters | `appear`, `fade`, `dissolve`, `wipe`, `wheel`, `wedge`, `circle`, `strips`, `blinds`, `checkerboard`, `barn`, `randombar` | `wipe`: `direction="up|right|down|left"` (default down); `wheel`: `spokes=1..8`; `circle`: `direction="in|out"`; `strips`: `direction="downLeft|downRight|upLeft|upRight"`; `blinds`: `direction="horizontal|vertical"`; `checkerboard`: `direction="across|down"`; `barn`: `direction="inVertical|inHorizontal|outVertical|outHorizontal"`; `randombar`: `direction="horizontal|vertical"` |
| Entrance special | `fly` (`direction="bottom"` default, `top|left|right|bottom`), `zoom` | `zoom` is entrance-only |
| Exit | `fade_out`, `wipe_out` (`direction=`), `exit_fade`, `disappear`, `fly` + `mode="exit"` | `wipe_out` direction = movement/hide direction |
| Emphasis | `spin` (`by=360` degrees; negative allowed for counter-clockwise), `grow` (`scale=150` percent), `shrink` (`scale=60` default), `pulse` (grow 105% + auto-reverse ×2, 250 ms), `transparency` (`to=0.4` = target **opacity**), `fill_color` (`to="#F472B6"`), `text_color` (`to="#5EEAD4"`), `stroke_color` (`to=…`), `bold`, `underline`, `blink`, `color_pulse` (`to=…`) | spin/scale support `repeat` + `reverse`; `text_color`, `bold`, `underline`, `color_pulse` target **all paragraphs** of the shape by default; narrow with `paragraph=N` / `paragraph_end=N` / `paragraph_range=(st,end)` |
| Motion path | `path` (alias `move`) | `path="M 0 0 L 0.25 0.1 E"` or `dx`/`dy` slide fractions, or `dx_in`/`dy_in` inches; helpers `path_circle(r)`, `path_arc(dx, dy, lift)`, `path_cubic([...])`, `path_polyline([...])`, `path_loop(dx)` |
| Compound | `custom` | `behaviors=[{"type":"motion","dx_in":2}, {"type":"rotate","by":180}, {"type":"scale","scale":130}, {"type":"transparency","to":0.6}, …]` runs in parallel in one effect |

Rules & gotchas:

- `transparency(to=0.25)` leaves the shape 25% visible (opacity, not amount).
- `fill_color` recolours the shape's background; `text_color` recolours text.
  Wrap a text card as a shape (`s.rect(..., text=...)`) and use `fill_color`
  for its fill; use `text_color` on text boxes/labels.  Text effects cover all
  paragraphs of the shape unless narrowed with `paragraph=`/`paragraph_range=`.
- `pulse` defaults: `duration=250, scale=105, auto_reverse=True, repeat=2` →
  total 1000 ms.
- Paths are relative offsets from the shape's resting top-left:
  `x=0.1` = 10 % of slide width (1.333 in), `y=0.1` = 10 % of slide height
  (0.75 in).  `path_circle(r)` starts and ends at the shape's spot, centre at
  `(r, 0)` (circle extends to the right).
- `build="word"`/`"letter"` adds `p:iterate`; use for text boxes, not cards
  with separately animated children.
- PowerPoint keeps effects in their final state; overlapping shapes don't
  block animations of shapes underneath unless visually covering them.

### Interactive triggers

```python
tl = s.animate()                       # click-driven or auto both fine
trg = tl.trigger("btn_play")           # shape name of the clickable button
trg.click("panel", "spin", by=360, duration=750, ease="inout")
trg.with_prev("panel", "fill_color", to="#F472B6", duration=750)
trg.after_prev("panel", "pulse", duration=240)      # sized like pulse defaults
# second trigger on another button:
trg2 = tl.trigger("btn_pop")
trg2.click("star", "grow", scale=160, duration=380)
```

The whole triggered sequence fires on one click of the trigger shape.  In
slideshow (F5) it works; **software previews automatically run trigger
sequences** (first +650 ms after main effects, 800 ms between triggers) so
you can see trigger frames + SFX in the review contact sheets.  The optional
PowerPoint `CreateVideo` backend does not click triggers; validate via
`kd validate` (`interactive_sequences` count) and test live when possible.

### Transitions & auto-advance timing

```python
s = deck.add_slide(transition="morph", transition_ms=1400, advance_after_ms=3000)
# or after building the timeline:
s.transition("fade", duration_ms=450, advance_after=900)
```

- For **auto-timeline slides with audio**, `advance_after` is the hold after
  the animation sequence ends (e.g. 900–1200 ms), **not** `total_ms + hold`.
- For plain slides without auto timeline, `advance_after` is the time on
  screen before auto-advancing (e.g. `3000`).
- For morph pairs: name corresponding shapes identically on both slides,
  prefix with `!!` (e.g. `name="!!orb1"`) and put `transition="morph"` on the
  second slide.
- `transition="cut"` is a hard cut (with `advance_after` it auto-advances).

## 5. Sound workflow

1. Use labels on auto-timeline effects you want to cue.
2. After scheduling, build cues with `tl.cue_time(label)` (absolute ms from
   slide start; raises if the timeline is click-driven).
3. `make_soundtrack(path, cues, total_ms=tl.total_ms + 150)` → WAV.
4. `s.audio(wav, autoplay=True, volume=0.85)`.
5. `s.transition("fade", duration_ms=450, advance_after=900)` (hold).

Minimal helper (copied in the showcase):

```python
from kinetideck.synth import SoundCue, make_soundtrack

def add_soundtrack(slide, timeline, cues, path, *, volume=0.85, pad_root=98.0, pad_gain=0.14):
    total = float(timeline.total_ms) + 150.0
    pad = SoundCue("pad", 0.0, gain=pad_gain,
                   params={"root": pad_root, "dur": total / 1000.0 + 0.3})
    make_soundtrack(path, [pad, *cues], total_ms=total, tail_ms=350.0)
    slide.audio(path, autoplay=True, volume=volume)

cues = [
    SoundCue("whoosh", max(0.0, tl.cue_time("card") - 70), gain=0.35, params={"dur": 0.4}),
    SoundCue("chime", tl.cue_time("title") + 40, gain=0.6, params={"freq": 659.25}),
    SoundCue("ping", tl.cue_time("beam") + 600, gain=0.4, params={"freq": 1174.7}),
]
add_soundtrack(s, tl, cues, "out/assets/my_sound.wav")
```

Sound list: `chime, sparkle, pop, click, whoosh, riser, thud, impact,
bass_drop, swish, ping, pad, arp` (`kd sounds` prints them).  Keep pads low
(0.12–0.2), cues 0.3–0.7.  Audio timing is verified by `review`: the report's
`Audio active windows` should line up with cue times (plus slide offset).

### Per-click SFX (`slide.sfx`) — any step or trigger

```python
tl2 = s.animate()
tl2.click("a", "fade", duration=300, label="step1")
s.sfx("step1", "pop", gain=0.7)                     # plays with this click step
tl2.click("b", "spin", by=180, duration=500, label="step2")
s.sfx("step2", "whoosh", gain=0.5, delay_ms=60)     # synth sound from sfx.py
s.sfx("step2", path="assets/ding.wav", volume=0.7)  # or a WAV/MP3 file

trg = tl2.trigger("btn")
trg.click("panel", "spin", by=360, duration=700, label="trig_spin")
s.sfx("trig_spin", "whoosh", gain=0.6)              # plays when trigger fires
```

* `label` must exist in the timeline (typo → `ValueError` at save).
* `sound="name"` uses `params`, `gain` (baked into cached WAV); `path=` uses a
  file instead; `volume` is playback level; `delay_ms` offsets after effect start.
* Works on auto timelines, click steps, and interactive triggers.  Software
  previews mix it at the preview effect time; PowerPoint main-sequence SFX are
  verified audible in exports, interactive trigger SFX play on live click.

### Click-to-play media

```python
s.video("clip.mp4", x=0.8, y=1.5, w=4.8, h=2.7, autoplay=False, name="vid")
s.audio("chime.wav", autoplay=False, x=5.7, y=5.4, w=0.6, h=0.6, name="click_chime")
```

`autoplay=False` creates an interactive play sequence on the shape itself
(speaker icon visible for audio, poster for video).  Software previews fire
click-to-play media automatically after triggers; PowerPoint live requires a
click.  `autoplay=True` remains the default for soundtracks/background video.

## 6. Frame-accurate motion workflow

Use when a visual cannot be expressed with native animations, or when 60 fps
particles/easing are needed.

```python
from kinetideck.motion import render_video, burst, advance, draw_particles, remap, lerp, load_font

def draw(t):
    # return PIL.Image or uint8 (H, W, 3) of the target size
    ...
render_video("out/assets/graphic.mp4", draw, duration=4.0, size=(1280, 720), fps=60)
# or a looping GIF:
render_video("out/assets/graphic.gif", draw, duration=2.0, size=(640, 360), gif=True)

s.video("out/assets/graphic.mp4", x=2.6, y=1.9, w=8.1, h=4.556, autoplay=True, volume=0.0, name="clip")
# or
s.image("out/assets/graphic.gif", x=2.6, y=1.9, w=5.0)
```

- `render_motion_graphic(...)` gives a ready-made 4.2 s particle title; cache
  it (`if not clip.exists()`) because 60 fps 1280×720 takes ~20 s to render.
- Cache/incrementally regenerate heavy assets; reuse the bundled ffmpeg via
  `render_video` (no system install needed).
- For a full-screen look, match the background to the slide (`bg=theme.bg`).
- For videos with sound: soundtrack is a separate `slide.audio(...)` on the
  same autoplay timeline; keep `volume=0.0` on the video.

## 7. Verified build / review loop

```powershell
# from the kinetideck folder
.\kd.cmd build projects\mydeck\deck.py --review
.\kd.cmd review projects\mydeck\out\deck.pptx --out projects\mydeck\out\review
.\kd.cmd demo                         # rebuild + review examples/01_showcase.py -> out/demo.pptx
```

`--review` prints `Review: PASS` and writes the review folder listed in §2.
What to inspect:

| File | What to check |
|---|---|
| `review_report.md` | Validation PASS, renderer (software/PowerPoint), video duration/resolution/audio, motion/audio windows, timeline |
| `storyboard_01.png`, `storyboard_02.png`, … | Visual layout: text fits, contrast, no overlapping/clipped elements, animations/progressions incl. auto-run triggers + click media |
| `motion_report.json` | Export/renderer info, exact motion samples, scene cuts, peak times, audio windows |
| `timeline.txt` | Schedule per effect (ms) if blueprint exists |
| `preview.mp4` | Playable preview: software renderer (exact preview plan) by default, or PowerPoint export with `--renderer powerpoint` |

Agents can open the PNG contact sheets with the image read tool.  Iterate on
pacing/layout by editing `deck.py` and re-running `--review`.

## 8. Hard rules / pitfalls

1. **No hand-written timing XML.** Use the compiler.  If you need a new
   effect, add it to `anim.py` + `timing.py`, add a test, verify via
   `kd review` frames against ground truth.  Never use dead-path attributes
   (`fill.opacity`, `stroke.weight`, `style.opacity` keyframes, unpaired
   `filter="image"`, etc. — see mechanics doc).
2. **Names must be unique per slide**; morph pairs use `!!name`.
3. **Audio**: `autoplay=True` soundtracks, `s.sfx(label, …)` per-click SFX and
   `autoplay=False` click-to-play media are all supported.  Never add
   `hidden="1"` to audio shapes (KinetiDeck handles icon invisibility via a
   transparent poster).  `sfx` requires a label that exists in the timeline.
4. **Triggers & previews**: software previews auto-run trigger sequences and
   click-to-play media (so contact sheets show them); live PowerPoint needs a
   click.  The optional PowerPoint `CreateVideo` backend doesn't click
   triggers — use `kd validate` (`interactive_sequences`) + live test.  The
   optional PowerPoint backend still inflates durations on audio slides; the
   default software preview is exact — don't compensate `advance_after`.
5. **Preview plan policy** (software): click steps +700 ms gaps, first trigger
   +650 ms after main (or at 0 if no main), 800 ms between triggers, click
   media after triggers (+650 ms), default hold 900 ms, blank slide 4 s.
   Adjust in `Timeline.preview_schedule(...)` if a different feel is wanted.
6. **`transparency`'s `to` is opacity 0..1**; `fill_color`/`text_color` take
   `#RRGGBB` hex via `to=`.  Text effects (`text_color`, `bold`, `underline`,
   `color_pulse`) cover **all paragraphs** by default; narrow with
   `paragraph=N`, `paragraph_end=N`, `paragraph_range=(st, end)`.
7. **Software renderer approximations**: exotic filters (wheel, wedge, strips,
   blinds, checkerboard, barn, randombar, dissolve) draw as opacity/blinds;
   push/cover/wipe transitions crossfade; morph is crossfade; GIF shows first
   frame; video transforms aren't applied to decoded frames; fonts fall back
   to DejaVu/Liberation on non-Windows.  For pixel-exact real-engine output
   use `--renderer powerpoint` on Windows.
8. **Images**: Pillow handles PNG alpha; `s.image` embeds as-is.  Fonts on
   Windows: Segoe UI / Bahnschrift / Cascadia Mono / Georgia / Consolas +
   Segoe UI Symbol fallback (★ etc.).
9. **Sound file size**: 44.1 kHz stereo WAV ≈ 10 MB/min; 5–10 s tracks are
   fine (1–2 MB).  Reuse generated assets across rebuilds.
10. **No COM left running**: if a report hangs, kill only `POWERPNT.EXE`
    processes started by automation before retrying.
11. **Deliverables**: save final `.pptx` in `out/` (or project `out/`) and
    mention the review folder + preview video.

## 9. CLI cheat-sheet

| Command | Purpose |
|---|---|
| `kd doctor [--json]` | check Python deps, bundled ffmpeg, optional PowerPoint COM |
| `kd new NAME [--title "…"] [--dir projects]` | scaffold project `deck.py` + README |
| `kd build SCRIPT [--out FILE] [--review] [--renderer auto|software|powerpoint]` | run `build()` and save `.pptx` (+blueprint) |
| `kd validate DECK [--json] [--no-com]` | structural + optional PowerPoint load; prints timeline counts |
| `kd timeline DECK [--json]` | schedule / effects per slide |
| `kd video DECK --out X.mp4 [--renderer …] [--height 720 --fps 30]` | preview video (software default) |
| `kd storyboard DECK --out DIR [--renderer …] [--video existing.mp4]` | preview + contact sheets + telemetry |
| `kd review DECK --out DIR [--renderer …] [--height 480 --fps 30 --sample-fps 2]` | validate + timeline + preview + storyboard + reports |
| `kd demo [--out out] [--renderer …]` | build + review the showcase deck |
| `kd sounds [--json]` | list procedural sound names |
| `python -m kinetideck …` | same as `kd` |
| `$env:KD_DISABLE_COM="1"` | force software/no-COM mode (tests, CI, non-Windows) |

## 10. Reference & credits

- `reference/powerpoint_ground_truth/`: XML captured from real PowerPoint 16
  during construction of this workspace (click/with/after sequencing,
  modifiers, repeat/easing, motion path, compound behaviors, Grow & Turn, word
  build, trigger interactive sequence, audio/video PlayOnEntry, transitions).
- Verified-fragment oracle research: `BramAlkema/pptx-animation-skill` (MIT),
  used to validate filter/preset vocabulary and dead paths.
- Everything else (library, docs, examples, tests) is self-contained in this
  folder.
