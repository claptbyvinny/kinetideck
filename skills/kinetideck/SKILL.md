---
name: kinetideck
description: Build animation-first PowerPoint decks as fully editable .pptx with REAL native PowerPoint animation XML (not video-in-a-slide), synthesized soundtracks, 60 fps motion graphics, and a preview/QA pipeline that runs without PowerPoint. Use when the user wants animated, cinematic, or motion-heavy PowerPoint presentations, auto-play slide sequences with sound cues, or an AI-agent-driven deck workshop with click-driven or auto-run timelines.
---

# KinetiDeck

Animation-first PowerPoint workspace: write a short Python timeline, get a
fully editable `.pptx` with native animations, procedural sound, and
60 fps motion — plus a preview video and QA report without PowerPoint.

## Workflow

1. **Install** (Python 3.11+):

   ```bash
   pip install kinetideck            # preferred once on PyPI
   # fallback:
   # git clone https://github.com/claptbyvinny/kinetideck && pip install -e "kinetideck[dev]"
   kd doctor                          # verify deps + ffmpeg
   ```

2. **Scaffold or demo:**

   ```bash
   kd demo                            # build showcase + full review into out/
   kd new mydeck --title "My Deck"    # scaffold projects/mydeck/deck.py
   ```

   A deck script defines `build() -> Deck`. `kd build projects/mydeck/deck.py --review`
   runs validation, renders a software preview video, contact sheets, motion
   telemetry, and `review_report.md`.

3. **Layout the slide** with named shapes:

   ```python
   from kinetideck import Deck, Theme, path_circle

   theme = Theme.midnight()                    # also .aurora() .paper() .blueprint()
   deck = Deck("Title", theme=theme)
   s = deck.add_slide(transition="fade", transition_ms=500)
   s.text("Attention!", 0.8, 0.8, 9, 1.2, size=72, bold=True, name="title")
   s.rect(0.8, 2.6, 3.4, 1.8, fill="#131D38", line="#5EEAD4", radius=0.22, text="Card", name="card")
   s.ellipse(6, 3, 1.2, 1.2, fill="#FBBF24", name="orb")
   ```

4. **Animate** on a `Timeline`:

   ```python
   tl = s.animate(auto=True)                  # auto = plays without clicks
   tl.click("title", "fade", duration=600, label="title")     # next sequential block
   tl.after_prev("card", "fly", direction="bottom", duration=500, ease="out")
   tl.with_prev("orb", "zoom", duration=500, delay=100)       # joins current block
   tl.after_prev("orb", "path", path=path_circle(0.07), duration=1800, ease="inout")
   ```

   Effects include appear/fade/fly/zoom/wipe/wheel/spin/grow/pulse/fill_color/
   text_color/motion paths/compound `custom` behaviors; click-driven timelines
   use `.click()` per step. Label effects you want sound on.

5. **Sound** (synth, no files needed):

   ```python
   from kinetideck.synth import SoundCue, make_soundtrack
   pad = SoundCue("pad", 0, gain=0.12, params={"root": 98, "dur": 4.5})
   cues = [SoundCue("chime", tl.cue_time("title") + 40, gain=0.6, params={"freq": 659.25})]
   make_soundtrack("out/sound.wav", [pad, *cues], total_ms=tl.total_ms + 150)
   s.audio("out/sound.wav", autoplay=True, volume=0.85)
   s.transition("fade", duration_ms=450, advance_after=900)
   ```

   Sound names: chime, sparkle, pop, click, whoosh, riser, thud, impact, ping, pad, arp.

6. **Save + verify:**

   ```python
   deck.save("out/deck.pptx")
   ```

7. **Review loop** (read the report, fix, rebuild — only done when PASS):

   ```bash
   kd review out/deck.pptx --out out/review
   ```

## Rules of thumb

- Everything stays editable: output is real `.pptx`, opened and edited in PowerPoint.
- Dimensions are inches, font sizes points; names must be unique per slide
  (morph pairs use `!!name`).
- Auto timelines carry soundtracks well; per-click SFX use `s.sfx(label, ...)`.
- Software preview is frame-exact; optional `--renderer powerpoint` (Windows COM)
  for real-engine export.
- Never hand-edit generated timing XML — edit the script and rebuild.
- Full manual: `AGENTS.md` in the repository root; deep docs in `docs/`.
