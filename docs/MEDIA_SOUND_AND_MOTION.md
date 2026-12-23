# Media, Sound & Frame-accurate Motion

Two escape hatches cover everything native PowerPoint animation cannot:

1. **`kinetideck.synth`** — synthesize sound design in NumPy, mix it at exact
   cue times computed from a Timeline, embed it as autoplay soundtrack, a
   per-click SFX, or click-to-play media.
2. **`kinetideck.motion`** — draw any frame-accurate 2D/particle/physics
   animation with Pillow + NumPy, encode it to MP4/GIF with the bundled
   ffmpeg, and embed it as an autoplaying or click-to-play video (or a GIF).

The ffmpeg executable is supplied by `imageio-ffmpeg` (installed into `.venv`
or your active Python environment); no system ffmpeg install is required. It is
used for encoding, poster extraction and analysis.

---

## Sound

### Synthesized instruments (`kinetideck.synth`)

`make_soundtrack(path, cues, total_ms)` renders a 44.1 kHz stereo WAV.
`SoundCue(sound, at_ms, gain=1.0, pan=0.0, params={...})` places a sound at
an absolute millisecond on the slide.

| name | sound | useful params |
|---|---|---|
| `chime` | bell / success chime | `freq` (880), `dur` (1.4), `bright` |
| `sparkle` | ascending shimmer of tiny bells | `dur` (0.9), `seed`, `notes` |
| `pop` | bubbly pop for entrances | `freq` (320), `dur` |
| `click` | short UI click | `freq` (1500), `dur` |
| `whoosh` | airy rising sweep for moves/wipes | `dur` (0.5), `f0`, `f1`, `seed` |
| `riser` | tension riser before a reveal | `dur` (1.2), `f0`, `f1` |
| `thud` | low thump for landings | `dur` (0.32), `freq` (85) |
| `impact` | double-hit impact | `dur` (0.6) |
| `bass_drop` | descending bass | `dur` (1.0), `f0`, `f1` |
| `swish` | quick swish for cards/flips | `dur` (0.22) |
| `ping` | clean notification ping | `freq` (1320), `dur` (0.5) |
| `pad` | ambient pad chord (music bed) | `root` (110), `dur`, `chord` |
| `arp` | plucked arpeggio (music bed) | `notes`, `step_ms`, `note_ms` |

`kd sounds` lists them.  Low-level helpers (`_sine`, `fade_edges`,
`_smooth_noise`, `_pan`, `write_wav`) are available for custom synthesis.

### A. Slide soundtracks (auto timelines)

`Timeline.cue_time(label)` / `effect_end(label)` return absolute ms for
labelled effects on an **auto** timeline:

```python
tl = s.animate(auto=True)
tl.click("title", "fade", duration=600, label="title")
tl.after_prev("bar", "wipe", direction="right", duration=500, label="bar")
cues = [
    SoundCue("chime", tl.cue_time("title") + 40, gain=0.6, params={"freq": 659.25}),
    SoundCue("whoosh", tl.cue_time("bar") - 80, gain=0.4),
    SoundCue("pad", 0, gain=0.14, params={"root": 98, "dur": tl.total_ms / 1000 + 0.3}),
]
make_soundtrack("out/assets/s1.wav", cues, total_ms=tl.total_ms + 150)
s.audio("out/assets/s1.wav", autoplay=True, volume=0.85)
s.transition("fade", duration_ms=450, advance_after=900)   # hold AFTER auto anims
```

`mix_cues` normalises the peak to −1.5 dBFS (`normalize=False` to opt out);
relative `gain`s balance the mix.  Keep pads low (0.1–0.2).

### B. Per-click sound effects — `slide.sfx(label, sound=…, path=…)`

Attach a short sound to any labelled animation effect (main click step, auto
timeline effect, or interactive trigger effect):

```python
tl2 = s.animate()
tl2.click("a", "fade", duration=300, label="step1")
s.sfx("step1", "pop", gain=0.7)                      # synth sound (cached WAV)
tl2.click("b", "spin", by=180, duration=500, label="step2")
s.sfx("step2", "whoosh", gain=0.5, delay_ms=60)      # starts 60 ms after effect
# or an external file: s.sfx("step2", path="assets/ding.wav", volume=0.8)

trg = tl2.trigger("btn")
trg.click("panel", "spin", by=360, duration=700, label="trig_spin")
s.sfx("trig_spin", "whoosh", gain=0.6)               # plays when the trigger fires
```

How it works:

* `sfx()` synthesizes/caches a short WAV (`create_sound` × `gain`) and embeds
  it as a tiny transparent-poster audio shape (`link=label`, `link_delay_ms`).
* The timing compiler injects a media-call `<p:cmd cmd="playFrom(0.0)">`
  with `nodeType="withEffect"` into the **same block** as the labelled effect
  (delay = effect delay + `delay_ms`); in interactive sequences it sits inside
  the trigger's block.  The `<p:audio>` node is emitted once.
* The label must exist in the timeline — typos raise `ValueError` at save.
* In software previews the SFX is mixed at the preview effect start + delay;
  in PowerPoint live shows it plays on the click/trigger; in the optional
  PowerPoint `CreateVideo` backend, main-sequence SFX are audible (verified)
  while unclicked trigger SFX are not.
* Parameters: `sound` (synth name) or `path` (wav/mp3 — exactly one),
  `params` dict, `gain` (baked at synthesis), `delay_ms`, `volume` (playback
  level 0..1), `loop`, `name`.

### C. Click-to-play media (and autoplay)

```python
s.video("out/assets/clip.mp4", x=0.8, y=1.5, w=4.8, h=2.7, autoplay=False)
s.audio("out/assets/chime.wav", autoplay=False, x=5.7, y=5.4, w=0.6, h=0.6)
```

* `autoplay=True`: media call block at `start_ms` in an auto-starting main
  group; audio uses a transparent 1×1 PNG poster + tiny corner footprint
  (never `hidden="1"`, which mutes media in PowerPoint exports); video poster
  is extracted from frame 0 via ffmpeg.
* `autoplay=False`: `compile_timing` adds an **interactive sequence** targeting
  the media shape itself (`evt="onClick"`, `presetClass="mediacall"` command
  `playFrom(0.0)`, `<p:audio>`/`<p:video>` node with indefinite start) and the
  shape shows its poster/speaker icon until clicked in slideshow.
* Software previews auto-fire click-to-play media after the triggers/main
  steps and draw the video frames / mix the audio, so the review shows them.
* `loop=True` writes `repeatCount="indefinite"` on the media `cTn` (verified
  PowerPoint encoding of "Loop until Stopped").
* mp3/m4a/wav audio content types are set from the extension; unsupported
  containers fall back to ffmpeg decoding in software preview.

### Embedding internals (audio)

python-pptx's media plumbing embeds the part; before saving,
`media.patch_audio_in_pptx` rewrites `<a:videoFile>` → `<a:audioFile>` and the
matching relationship type `.../video` → `.../audio` for registered audio
shapes.  The timing compiler adds `<p:cmd cmd="playFrom(0.0)">` media calls
and `<p:audio>` nodes (with `onStopAudio` end condition).  Videos use
`<p:video>` with no end condition.

Volume is stored on `p:cMediaNode@vol` (0..100000); software preview applies
the same linear volume to the decoded samples.

---

## Frame-accurate motion graphics

### Core renderer (`kinetideck.motion.render_video`)

```python
from kinetideck.motion import render_video

def draw(t):                      # t = seconds (float); returns PIL.Image or uint8 HxWx3
    img = Image.new("RGB", (1280, 720), "#070B18")
    ...
    return img

render_video("out/assets/custom.mp4", draw, duration=3.0, size=(1280, 720), fps=60)
render_video("out/assets/custom.gif", draw, duration=2.0, size=(640, 360), gif=True)  # 15 fps
```

* MP4: H.264 (`libx264`), `yuv420p`, `+faststart`, CRF 18 (override with
  `crf`, `preset`).  60 fps supported; `draw(t)` is called once per frame at
  exact timestamps `i / fps`.
* GIF: single-pass palettegen/paletteuse, default 15 fps, `loop=0`.
* Posters for embedded videos are extracted from frame 0 automatically;
  `slide.video(..., poster=...)` or `poster_at=seconds` chooses another frame.

### Easing & interpolation helpers

`ease_linear, ease_in_cubic, ease_out_cubic, ease_in_out_cubic,
ease_out_quint, ease_out_back, ease_out_elastic, ease_out_bounce,
ease_in_out_sine, smoothstep`; `remap(t, t0, t1, ease)` returns eased 0..1
progress; `keyframes(t, [(time, value_or_tuple), ...], ease)` interpolates
scalars/tuples; `lerp`, `clamp`.

### Particles

```python
from kinetideck.motion import burst, advance, draw_particles
parts = burst((cx, cy), count=160, speed=(80, 520), life=(0.5, 1.6),
              colors=("#5EEAD4", "#F472B6", "#FBBF24"), seed=7)
# each frame:
parts = advance(parts, dt, gravity=160, drag=0.7)
draw_particles(img_rgba, parts, glow=True)     # dots/streaks + soft halo
```

`burst` is deterministic for a seed; velocities are px/s; `advance` applies
drag (`exp(-drag*dt)`) and gravity.

### Ready-made motion graphic

`render_motion_graphic(out_path, title="MOTION", subtitle=..., accent=...,
accent2=..., bg=..., bg2=..., duration=4.2, size=(1280,720), fps=60, gif=False, seed=7)`
renders the showcased 60 fps particle-burst title (staggered letter rise, orb
breathing glow, orbiting dots, two burst layers with gravity + glow, accent
underline wipe, subtitle, progress line, end fade).  Takes ~15–20 s at
1280×720/60 fps; cache it (`if not clip.exists()`) in build scripts.

### Embedding video

```python
slide.video("out/assets/motion_graphic.mp4", x=2.6, y=1.9, w=8.1, h=4.556,
            autoplay=True, loop=False, volume=0.0, name="motion_clip")
```

`autoplay=True` starts via the auto timeline media call; `autoplay=False`
starts when the video (poster) is clicked in slideshow.  Keep `volume=0.0`
when a separate `slide.audio(...)` soundtrack is attached; software preview
decodes and plays the video's own audio when `volume > 0`.
