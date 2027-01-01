# KinetiDeck

[![GitHub stars](https://img.shields.io/github/stars/claptbyvinny/kinetideck?style=flat-square)](https://github.com/claptbyvinny/kinetideck/stargazers)
[![GitHub release](https://img.shields.io/github/v/release/claptbyvinny/kinetideck?style=flat-square)](https://github.com/claptbyvinny/kinetideck/releases/latest)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?style=flat-square)](https://www.python.org/)

**An animation-first PowerPoint workspace for AI agents.**

![KinetiDeck demo: native animations, 60 fps motion, procedural sound](assets/demo.gif)

> Full-motion previews — [`demo_preview.mp4`](https://github.com/claptbyvinny/kinetideck/releases/download/v0.2.0/demo_preview.mp4) and three cinematic example decks in [Releases](../../releases/latest).

KinetiDeck is a code-first deck builder, a verified native-animation compiler,
a procedural sound studio, a frame-accurate motion renderer, and a
cross-platform preview/QA pipeline — all in one open workspace.

You write a short Python script using named shapes and a timeline API. KinetiDeck
turns it into a fully editable `.pptx` with **native PowerPoint animations**
(not embedded videos pretending to be slides), embeds synthesized soundtracks,
and can render an exact-length preview video + QA report **without requiring
PowerPoint**.

The repository also ships `AGENTS.md` — a complete operating manual that tells
an AI agent how to plan, build, review, and iterate on decks inside this
workspace.

---

## Download prebuilt decks

Grab the generated showcase decks and preview videos from
[**GitHub Releases**](../../releases/latest):

| Deck | What it is |
|---|---|
| `demo.pptx` | 8-slide feature showcase — native FX, 60 fps motion, triggers, morph |
| `fighters.pptx` | 13-slide cinematic F-22 vs F-35 vs Typhoon editorial deck |
| `napoleon.pptx` | 18-slide Napoleon cinematic deck (real period paintings) |
| `vietnam.pptx` | 14-slide 1960s-newspaper Vietnam War special edition |

Source images for the example decks live in [`examples/assets/`](examples/assets/)
(public-domain and openly licensed archival material — see
[`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md)).

---

## Install

Requirements: **Python 3.11+** (verified on Python 3.14), plus `ffmpeg` — which
comes bundled through `imageio-ffmpeg`. Microsoft PowerPoint on Windows is
optional and only needed for COM validation / real-engine export.

```bash
git clone https://github.com/claptbyvinny/kinetideck.git
cd kinetideck

python -m venv .venv
# Windows (PowerShell):  .\.venv\Scripts\Activate.ps1
# macOS / Linux:         source .venv/bin/activate

pip install -e ".[dev]"
kd doctor
```

On Windows, `scripts\setup.ps1` (or `.\kd.cmd ...`) is a convenience wrapper
around the same steps. `kd` and `kinetideck` are installed as console commands;
`python -m kinetideck` always works too.

---

## Quick start

```bash
kd demo                              # build the 8-slide showcase + full review -> out/
kd new mydeck --title "My Deck"      # scaffold projects/mydeck/deck.py
kd build projects/mydeck/deck.py --review
```

Outputs from `kd demo` / `kd build --review` / `kd review`:

- `out/<name>.pptx` — the editable deck
- `out/<name>.blueprint.json` — full animation schedule, preview plan, media + notes
- `out/<name>_review/` (or `out/review/`) — `preview.mp4`, `review_report.md`,
  `storyboard_*.png`, `motion_report.json`, `timeline.txt/json`

Minimal deck:

```python
from kinetideck import Deck, Theme, path_circle
from kinetideck.synth import SoundCue, make_soundtrack

theme = Theme.midnight()
deck = Deck("Demo", theme=theme)
s = deck.add_slide(transition="fade", transition_ms=500)

s.text("Attention!", 0.8, 0.8, 9, 1.2, size=72, bold=True, name="title")
s.rect(0.8, 2.6, 3.4, 1.8, fill="#131D38", line="#5EEAD4", radius=0.22, text="Card", name="card")
s.ellipse(6, 3, 1.2, 1.2, fill="#FBBF24", name="orb")

tl = s.animate(auto=True)                 # auto = plays without clicks
tl.click("title", "fade", duration=600, label="title")
tl.after_prev("card", "fly", direction="bottom", duration=500, ease="out")
tl.with_prev("orb", "zoom", duration=500, delay=100)
tl.after_prev("orb", "path", path=path_circle(0.07), duration=1800, ease="inout")

pad = SoundCue("pad", 0, gain=0.12, params={"root": 98, "dur": 4.5})
cue = [SoundCue("chime", tl.cue_time("title") + 40, gain=0.6, params={"freq": 659.25})]
make_soundtrack("out/demo_assets/sound.wav", [pad, *cue], total_ms=tl.total_ms + 150)
s.audio("out/demo_assets/sound.wav", autoplay=True, volume=0.85)
s.transition("fade", duration_ms=450, advance_after=900)

deck.save("out/example.pptx")
```

---

## Example decks (source included)

| Script | Slides | Preview length | Highlights |
|---|---:|---:|---|
| `examples/01_showcase.py` | 8 | ~49 s | Every core feature: filters, paths, stagger, triggers, morph, click media, SFX, 60 fps motion |
| `examples/02_fighters.py` | 13 | ~108 s | F-22 / F-35 / Typhoon dark editorial design, real Commons photos, generated radar-sweep video, 3 spotlight morphs |
| `examples/03_napoleon.py` + `napoleon_art.py` | 18 | ~110 s | Period paintings, original campaign schematics, rendered aura + Waterloo rain loops, battlefield diagrams |
| `examples/04_vietnam.py` + `vietnam_art.py` | 14 | ~80 s | 1960s newspaper design, archival photo frames (stamp/torn/arch/oval), F-105 fly-by, typographic ledgers |

```bash
kd build examples/01_showcase.py --out out/demo.pptx --review
kd build examples/02_fighters.py --out out/fighters.pptx --review
kd build examples/03_napoleon.py --out out/napoleon.pptx --review
kd build examples/04_vietnam.py --out out/vietnam.pptx --review
kd review out/vietnam.pptx --out out/vietnam_review --height 480 --fps 30 --sample-fps 2
```

Raw source photographs and paintings are committed under `examples/assets/`
so the examples build offline from a fresh clone; generated assets are created
in `out/` and are never committed.

---

## What's inside

```
kinetideck/
├─ AGENTS.md                     operating manual for AI agents
├─ kinetideck/                   Python library
│  ├─ deck.py                    Deck, SlideBuilder, ShapeRef (shapes, text, media, sfx, save)
│  ├─ anim.py                    Timeline, effects, motion-path helpers, preview plan
│  ├─ timing.py                  Timeline -> OOXML <p:timing> compiler (media, triggers, SFX)
│  ├─ transitions.py             morph / fade / push / wipe / cover / zoom + advTm
│  ├─ media.py                   ffmpeg discovery, posters, audio patch
│  ├─ synth.py                   procedural synth + cue mixer + WAV writer
│  ├─ motion.py                  frame-accurate Pillow/NumPy -> MP4/GIF, easing, particles
│  ├─ render.py                  software preview renderer (Pillow + NumPy + ffmpeg)
│  ├─ preview.py                 structural check, optional COM validation, preview, storyboard, telemetry
│  ├─ scaffold.py                `kd new` project template
│  └─ cli.py                     `kd` command line
├─ examples/
│  ├─ 01_showcase.py             feature showcase deck
│  ├─ 02_fighters.py             fighter comparison deck
│  ├─ 03_napoleon.py             Napoleon deck (asset code in napoleon_art.py)
│  ├─ 04_vietnam.py              Vietnam newspaper deck (asset code in vietnam_art.py)
│  └─ assets/                    public-domain / openly licensed source images + credits
├─ tests/                        pytest suite (core tests + optional Windows COM smoke test)
├─ docs/                         animation mechanics, preview/QA, sound & motion references
├─ reference/                    PowerPoint-generated ground-truth XML used to verify the compiler
├─ scripts/setup.ps1             recreate .venv on Windows
├─ projects/starter/             freshly scaffolded starter project
├─ THIRD_PARTY_NOTICES.md        dependency + sample-asset licences
└─ out/                          generated locally (git-ignored)
```

---

## Capabilities

### Native, editable PowerPoint animation

Declare effects in Python; KinetiDeck compiles them into PowerPoint's own
`<p:timing>` XML, verified against real PowerPoint 16 output:

- **Entrance / exit:** appear, fade, dissolve, wipe (4 directions), wheel,
  wedge, circle in/out, strips, blinds, checkerboard, barn, random bars, fly,
  zoom; exits via `fade_out`, `wipe_out`, `disappear`, `exit_*`, `mode="exit"`.
- **Emphasis:** spin/rotate, grow/shrink, pulse, transparency, fill colour,
  text colour, stroke colour, bold, underline, blink, colour pulse.
  `text_color`, `bold`, `underline`, `color_pulse` target all paragraphs by
  default; override with `paragraph=N`, `paragraph_end=N`, or
  `paragraph_range=(st, end)`.
- **Motion paths:** arbitrary `M/L/C/Z/E` paths, inch-based moves,
  circle/arc/loop helpers, easing (`in`, `out`, `inout`, `smooth`).
- **Compound:** move + rotate + scale + colour + transparency in one effect.
- **Sequencing:** click steps, with-previous, after-previous, stagger, repeat,
  auto-reverse, delays, word/letter builds.
- **Interactive triggers:** click a shape in slideshow to fire its sequence.
- **Transitions:** morph (by object/word/char + fallback), fade, push, wipe,
  cover, zoom, split, dissolve, cut + auto-advance.

### Sound: cue-synced, per-click SFX, click-to-play media

- Soundtracks on auto timelines: synthesize sounds in NumPy (`chime`,
  `sparkle`, `pop`, `click`, `whoosh`, `riser`, `thud`, `impact`, `bass_drop`,
  `swish`, `ping`, `pad`, `arp`), cue them from timeline labels with
  `tl.cue_time(label)` → `make_soundtrack(...)` → `s.audio(wav, autoplay=True)`.
- Per-click SFX: `s.sfx("label", "whoosh", gain=0.6, delay_ms=30)` works for
  click steps, auto timelines, and interactive triggers.
- Click-to-play media: `s.video(..., autoplay=False)` and
  `s.audio(..., autoplay=False, x=…, y=…)`.

### Frame-accurate 60 fps motion graphics

Draw any frame with Pillow/NumPy (particle bursts, glow, gradients, keyframes,
physics), encode with the bundled ffmpeg, and embed as autoplay video or GIF.
`render_motion_graphic()` builds the 60 fps particle title used in the showcase.

### Playback previews + QA that work everywhere

- **Software renderer (default, cross-platform):** Pillow/NumPy + ffmpeg.
  Deterministic auto-running preview plan: click steps auto-advance, triggers
  run automatically, click-to-play media fires, linked SFX play at their cues,
  soundtracks are mixed at exact offsets. Exact live-length timing, no audio
  hold inflation.
- **PowerPoint COM backend (optional, Windows):** real-engine load validation
  and timeline counts; `CreateVideo` export.

Commands:

| Command | Purpose |
|---|---|
| `kd doctor` | Check dependencies, bundled ffmpeg, optional PowerPoint |
| `kd new NAME [--title "…"]` | Scaffold `projects/NAME/deck.py` |
| `kd build SCRIPT [--out FILE] [--review]` | Run `build()` and save `.pptx` + blueprint |
| `kd validate DECK [--json]` | Structural checks + optional PowerPoint load |
| `kd timeline DECK [--json]` | Compiled schedule / effects per slide |
| `kd review DECK --out DIR` | Validate + timeline + preview video + storyboards + telemetry + report |
| `kd demo` | Build + review the showcase |
| `kd sounds` | List procedural sounds |

Set `KD_DISABLE_COM=1` to force no-COM mode (CI, non-Windows). On Windows, set
`KD_COM_TESTS=1` to run the optional PowerPoint smoke test.

---

## Verification & tests

```bash
pytest -q                 # core tests; COM smoke test skipped unless KD_COM_TESTS=1
kd validate out/vietnam.pptx
```

The compiler is verified against real PowerPoint 16 output captured in
`reference/powerpoint_ground_truth/`: sequencing, motion paths, compound
effects, word builds, triggers, media play/record, and morph fallbacks. The
structural checker rejects silently-dead animation attributes and filters
before PowerPoint ever opens the file.

**Current examples:** `demo` — 8 slides, PASS; `fighters` — 13 slides, PASS;
`napoleon` — 18 slides, PASS; `vietnam` — 14 slides, PASS (PowerPoint 16 opens
cleanly; software previews include audio and contact sheets).

---

## Honest caveats

- **Software renderer is a preview, not PowerPoint's pixel-exact engine.**
  Exotic filters fall back to opacity/blinds; push/cover/wipe transitions are
  approximated as crossfades; morph is a crossfade; video shape transforms are
  not applied during playback; fonts can differ slightly across OSes. Use
  PowerPoint for pixel-exact output.
- **Live triggers / click-to-play** are verified structurally, in the COM
  object model, and by PowerPoint export for main-sequence SFX; software
  previews auto-run them. Test live with F5 when presenting.
- **Fonts:** the example decks use Windows fonts (Georgia, Segoe UI,
  Bahnschrift, Cascadia Mono, Arial Narrow, Courier New, Bookman Old Style).
  Other systems fall back to DejaVu/Liberation which keeps decks usable but
  changes the look.
- **Media:** H.264/yuv420p MP4 or GIF is recommended. Video audio is mixed in
  software preview only when `volume > 0`.
- **No PowerPoint required** for building, structural validation, sound,
  motion graphics or software preview/QA. PowerPoint COM is an optional extra.

---

## Credits & licence

- **Code & documentation:** MIT — see [`LICENSE`](LICENSE).
- **Example images:** public-domain paintings and U.S. Government photographs,
  plus a small number of openly licensed images (CC BY 2.0 / 4.0 / 2.5 /
  CC BY-SA 4.0 / CC0) — full attributions and licence links are in
  [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md), in each example's source
  and speaker notes, and in `examples/assets/vietnam/credits.json`.
- **Research credit:** verified-fragment research from
  [BramAlkema/pptx-animation-skill](https://github.com/BramAlkema/pptx-animation-skill)
  (MIT) informed the verified filter/preset vocabulary and dead-path list; see
  `docs/ANIMATION_MECHANICS.md`.
- **Dependencies:** `python-pptx`, `Pillow`, `NumPy`, `imageio-ffmpeg`
  (bundled ffmpeg), `pywin32` (Windows only), `pytest`.

KinetiDeck is an independent project, not affiliated with Microsoft or
PowerPoint.
