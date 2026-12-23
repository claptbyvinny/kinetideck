# Animation Mechanics Reference

This document is the technical source of truth for how KinetiDeck produces
native PowerPoint animations.  Everything here was checked against real
PowerPoint 16 output captured via COM automation (see
`reference/powerpoint_ground_truth/`) and/or the verified-fragment oracle from
[BramAlkema/pptx-animation-skill](https://github.com/BramAlkema/pptx-animation-skill)
(MIT), which documents empirically which XML shapes actually play and which
are silently dropped.

> **Rule #1 for agents:** do not hand-write `<p:timing>` XML into a deck.
> Declare effects with `Timeline` / `make_effect` and let `timing.py` compile
> them.  The compiler is covered by unit tests and validated by opening decks
> in PowerPoint.

---

## 1. Shape of a `<p:timing>` tree

```
p:timing
└─ p:tnLst
   └─ p:par / p:cTn nodeType="tmRoot" dur="indefinite"
      └─ p:childTnLst
         ├─ p:seq concurrent="1" nextAc="seek"                  ← main sequence
         │  ├─ p:cTn nodeType="mainSeq" dur="indefinite"
         │  │  └─ p:childTnLst
         │  │     ├─ p:par  (CLICK GROUP; outer cTn fill="hold")
         │  │     │  ├─ p:stCondLst: cond delay="indefinite" | "0"
         │  │     │  └─ p:childTnLst
         │  │     │     ├─ p:par (BLOCK at offset T1)
         │  │     │     │  └─ p:cTn fill="hold" + stCondLst cond delay="T1"
         │  │     │     │     └─ p:childTnLst → effect <p:par> elements
         │  │     │     ├─ p:par (BLOCK at offset T2) ...
         │  │     ├─ ...
         │  ├─ p:prevCondLst  (onPrev → sldTgt, delay=0)
         │  └─ p:nextCondLst  (onNext → sldTgt, delay=0)
         ├─ p:video | p:audio  (media nodes, one per embedded media shape)
         └─ p:seq ... interactiveSeq (one per trigger shape, optional)
p:bldLst (optional; one p:bldP per animated shape+grpId)
```

### Click groups ("steps") and blocks ("with previous")

A `Timeline` call compiles to:

| Timeline call | Meaning | Compiler result |
|---|---|---|
| `tl.click(target, effect)` on a click deck | new step; waits for the next click | new click-group `<p:par>` with outer `delay="indefinite"` |
| `tl.click(...)` on an `auto=True` timeline | next sequential block, no click needed | new block at current cursor inside the one auto group |
| `tl.with_prev(target, effect)` | starts together with the previous block | effect added to the same block; `nodeType="withEffect"` (first effect of block = `clickEffect`) |
| `tl.after_prev(target, effect)` | starts when previous work ends | new block whose offset = cursor (end of prior effects); `nodeType="afterEffect"` |

* Cursor = max end time of everything scheduled so far in the group.
* A block's `<p:par>` wrapper carries the block offset in its
  `stCondLst/cond@delay`; each effect keeps its own `delay` inside its
  own `stCondLst`.
* Effective duration:
  `duration_ms × repeat × (2 if auto_reverse else 1)`.
  `after_prev` advances the cursor by that full effective duration (verified:
  Spin 1000 ms × repeat 2 × autoRev = 4000 ms, next block offset = 5000 after
  an effect that ended at 1000 ms).
* `stagger=N` with a list of targets creates the first effect as
  `clickEffect`, the rest as `withEffect` with delays `N, 2N, …`.
* Auto timelines (`Timeline(auto=True)`) compile the entire script into ONE
  click group whose outer condition is `delay="0"` so it starts when the
  slide starts.  `schedule()` returns absolute milliseconds from slide start.
  Click-driven timelines return times relative to each click group.

### Effect `p:cTn` attributes

| Attribute | Value |
|---|---|
| `presetID`, `presetClass`, `presetSubtype` | animation-pane metadata + runtime hint (see §3) |
| `fill="hold"` | keep final state |
| `accel`, `decel` | 0..100000 (fraction × 100000).  `ease="in"` → accel 50000; `"out"` → decel 50000; `"inout"` → 35000/35000; `"smooth"` → 30000/30000 |
| `repeatCount` | thousandths: repeat 2 → `"2000"`; loop → `"indefinite"` (media only) |
| `autoRev="1"` | play forward then reverse (auto-reverse) |
| `grpId` | equals the effect `cTn` id; referenced by `bldP` |
| `nodeType` | `clickEffect` / `withEffect` / `afterEffect` |

`p:iterate` (text builds) is emitted *before* `p:stCondLst` inside the effect
`cTn`:

```xml
<p:iterate type="wd"><p:tmPct val="10000"/></p:iterate>   <!-- build="word"  -->
<p:iterate type="lt"><p:tmPct val="10000"/></p:iterate>   <!-- build="letter"-->
```

### Build list (`p:bldLst`)

One `<p:bldP>` per animated shape per effect (`grpId` = effect id):

| Effect category | `bldP` |
|---|---|
| shape-level (fades, fly, spins, paths, fill color...) | `spid="X" grpId="G" animBg="1"` |
| `fill_color` (preset 19 compound) | `spid="X" grpId="G" build="allAtOnce" animBg="1"` |
| text-format effects (`text_color`, `bold`, `underline`, `color_pulse`) | `spid="X" grpId="G" build="p" rev="1"` |

---

## 2. Interaction triggers (interactive sequences)

`tl.trigger("btn")` returns a `TriggerTimeline`.  Its first effect becomes the
sequence's `clickEffect`; later `.click()` calls open new blocks at the cursor
(one physical click runs the whole triggered sequence).

```xml
<p:seq concurrent="1" nextAc="seek">
  <p:cTn id="7" restart="whenNotActive" fill="hold" evtFilter="cancelBubble" nodeType="interactiveSeq">
    <p:stCondLst>
      <p:cond evt="onClick" delay="0"><p:tgtEl><p:spTgt spid="TRIGGER_SHAPE_ID"/></p:tgtEl></p:cond>
    </p:stCondLst>
    <p:endSync evt="end" delay="0"><p:rtn val="all"/></p:endSync>
    <p:childTnLst>
      <p:par><p:cTn fill="hold"><p:stCondLst><p:cond delay="0"/></p:stCondLst>
        <p:childTnLst>
          <p:par><p:cTn fill="hold"><p:stCondLst><p:cond delay="0"/></p:stCondLst>
            <p:childTnLst><!-- effect pars --></p:childTnLst>
          </p:cTn></p:par>
        </p:childTnLst>
      </p:cTn></p:par>
    </p:childTnLst>
  </p:cTn>
  <p:nextCondLst>
    <p:cond evt="onClick" delay="0"><p:tgtEl><p:spTgt spid="TRIGGER_SHAPE_ID"/></p:tgtEl></p:cond>
  </p:nextCondLst>
</p:seq>
```

Verified by opening a deck in PowerPoint via COM: `Slide.TimeLine.InteractiveSequences.Count`
reports the trigger count and `validate` prints it.

---

## 3. Verified effect catalogue

`effect=` names accepted by `tl.click / with_prev / after_prev` (and
`make_effect`).  Exit variants use `_out`, `exit_`, `disappear`, or
`mode="exit"`.

### Entrance / exit filters (`EffectSpec.effect == "filter"`)

One structure covers all of them: a visibility priming `<p:set>` (`visible` at
delay 0 for entrances; `hidden` at `duration-1` for exits), plus

```xml
<p:animEffect transition="in|out" filter="FILTER">
  <p:cBhvr><p:cTn id="…" dur="DURATION_MS"/><p:tgtEl><p:spTgt spid="…"/></p:tgtEl></p:cBhvr>
</p:animEffect>
```

| Filter string | presetID/subtype | Notes |
|---|---|---|
| `fade` | 10 / 0 | verified |
| `dissolve` | 9 / 0 | verified |
| `wipe(up)` `wipe(right)` `wipe(down)` `wipe(left)` | 22 / 1,2,4,8 | `effect="wipe", direction="right"`; verified |
| `wheel(1..4,8)` | 21 / 1..8 | `effect="wheel", spokes=4`; verified |
| `wedge` | 37 / 0 | verified |
| `circle(in)` `circle(out)` | 18/12, 19/12 | `effect="circle", direction="in|out"`; verified |
| `strips(downLeft|downRight|upLeft|upRight)` | 25 / 0..3 | direction parameter |
| `blinds(horizontal|vertical)` | 42 / 10,5 | verified |
| `checkerboard(across|down)` | 43 / 0,1 | verified |
| `barn(inVertical|inHorizontal|outVertical|outHorizontal)` | 45 / 0..3 | direction parameter |
| `randombar(horizontal|vertical)` | 52 / 0,1 | verified |

`appear` (entr) / `disappear` (exit) use just the visibility `<p:set>`.
Aliases: `wipe_right`, `wipe_left`, `circle_in`, `circle_out`, `strips`,
`blinds`, `checkerboard`, `randombar`, `barn`, `wheel`, `dissolve`.

### Fly In (`effect="fly"`)

Entrance: `<p:set visible>` + two `p:anim` on `ppt_x` and `ppt_y` with
`additive="base"`.  The moving axis tweens from an off-slide formula to its
resting `#ppt_x/#ppt_y`; the other axis is constant.  Subtypes:

| `direction` (entrance) | subtype | moving axis | from |
|---|---|---|---|
| `top` | 1 | `ppt_y` | `0-#ppt_h/2` |
| `right` | 2 | `ppt_x` | `1+#ppt_w/2` |
| `bottom` | 4 | `ppt_y` | `1+#ppt_h/2` |
| `left` | 8 | `ppt_x` | `0-#ppt_w/2` |

Exit (`mode="exit"`) reverses the formulas and adds a hidden-set at
`duration-1`.

### Zoom entrance (`effect="zoom"`, preset 23/16)

`<p:set visible>` + numeric `p:anim` on `ppt_w` (fltVal 0 → strVal `#ppt_w`)
and `ppt_h` (fltVal 0 → strVal `#ppt_h`).  No fade filter in PowerPoint's own
output.

### Emphasis effects (`presetClass="emph"`)

| Effect | presetID | Body (children of effect cTn) |
|---|---|---|
| `spin` / `rotate` (`by=360` degrees) | 8 | `<p:animRot by="deg*60000">` with `attrName r` |
| `grow` (`scale=150` %) / `shrink` (default 60) / `pulse` (105%, autoRev, repeat 2, dur 250) | 6 | `<p:animScale><p:cBhvr>…</p:cBhvr><p:by x="pct*1000" y="pct*1000"/></p:animScale>` |
| `transparency` (`to=0.4` = target opacity) | 9 | `<p:set>` on `style.opacity` + `<p:animEffect filter="image" prLst="opacity: 0.4">` with `rctx="IE"` (iterate `lt` with `tmAbs 0`) |
| `fill_color` (`to="#F472B6"`) | 19 | `animClr` style.color (override childStyle, target with `<p:bg/>`) + `animClr` fillcolor + `set fill.type=solid` + `set fill.on=true` |
| `text_color` (`to="#5EEAD4"`) | 3 / subtype 2 | `animClr` style.color override childStyle, target `<p:spTgt><p:txEl><p:pRg st="0" end="N-1"/>` (iterate `lt` `tmPct 0`) |
| `stroke_color` | 60 | `animClr` stroke.color + `set stroke.on=true` |
| `bold` | 15 | `set style.fontWeight="bold"`, cTn `dur="indefinite"`, override childStyle, target txEl pRg 0..N-1, iterate `lt` `tmAbs 25` |
| `underline` | 18 | `set style.textDecorationUnderline="true"`, cTn dur 500 fill hold, override childStyle, target txEl pRg 0..N-1, iterate `lt` `tmPct 4000` |
| `blink` | 35 | `anim calcmode="discrete" valueType="str"` style.visibility: hidden at tm 0, visible at tm 50000 |
| `color_pulse` (`to=…`) | 27 | animClr style.color + animClr fillcolor + set fill.type solid + set fill.on true, all `autoRev="1" fill="remove"`, outer fill="remove" |

> `transparency`'s `to` is **target opacity**, not transparency amount:
> `to=0.25` leaves the shape 25% opaque.

> **Paragraph range:** `N` = number of paragraphs in the target shape at the
> time the effect is declared; `p:pRg st="0" end="N-1"` covers **all**
> paragraphs (indices inclusive — verified with a 3-paragraph text box where
> `st="0" end="2"` coloured all three lines in a PowerPoint export).
> Override per effect with `paragraph=N`, `paragraph_end=N`, or
> `paragraph_range=(st, end)`; values are clamped to the paragraph count.

### Motion path (`effect="path"`)

`presetClass="path"` on the effect cTn (no presetID required);

```xml
<p:animMotion origin="layout" path="M 0 0 L 0.25 0.1 E" pathEditMode="relative">
  <p:cBhvr additive="base">
    <p:cTn id="…" dur="DURATION_MS" fill="hold"/>
    <p:tgtEl><p:spTgt spid="…"/></p:tgtEl>
    <p:attrNameLst><p:attrName>ppt_x</p:attrName><p:attrName>ppt_y</p:attrName></p:attrNameLst>
  </p:cBhvr>
</p:animMotion>
```

* Path syntax: `M x y`, `L x y`, `C x1 y1 x2 y2 x y`, `Z`, `E`.
* Coordinates are slide-relative offsets from the shape's top-left:
  `x=0.25` = 25% of slide width, `y=0.1` = 10% of slide height.
  Use `dx_in` / `dy_in` options for inches (`dx_in=4` → `4/13.333`).
* Helpers: `path_polyline`, `path_cubic`, `path_arc`, `path_circle`
  (starts/ends at `(0,0)`, centre at `(radius,0)`), `path_loop`.
* Easing: `ease="inout"` emits `accel="35000" decel="35000"` on the outer cTn.

### Compound custom (`effect="custom"`)

Runs multiple verified behavior fragments in parallel inside ONE effect cTn:
`tl.click("box", "custom", duration=900, behaviors=[{"type":"motion", "dx_in":3}, {"type":"rotate", "by":180}, {"type":"scale", "scale":130}, {"type":"transparency", "to":0.6}])`.
Supported behavior types: `motion`/`move` (path/dx/dy/dx_in/dy_in),
`rotate`/`spin` (`by` degrees), `scale`/`grow` (`scale`/`x`/`y` percent),
`transparency` (`to` opacity), `fill_color` / `text_color` / `stroke_color`
(`to` colour), `fade_in`, `fade_out`, `show`, `hide`.  Outer wrapper is
`presetID="0" presetClass="entr"` plus a visibility primer unless
`show=False`.

### Exit effects

`fade_out`, `wipe_out` (with `direction`), `exit_fly`, `exit_fade`, … set
`transition="out"` on `animEffect` and a `<p:set>` with `style.visibility =
hidden` at `delay=duration-1`.  `disappear` is just the hidden set.  `zoom`
has no verified exit form in this library (use `shrink` + `fade_out` or a
custom compound).

---

## 4. Transitions (`slide.transition(...)`)

Verified PowerPoint output (`reference/powerpoint_ground_truth/transitions_morph_fade_push.xml`):

* **Morph** (Office 2019+):

```xml
<mc:AlternateContent xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006">
  <mc:Choice xmlns:p159="http://schemas.microsoft.com/office/powerpoint/2015/09/main" Requires="p159">
    <p:transition spd="slow" xmlns:p14="http://schemas.microsoft.com/office/powerpoint/2010/main"
                  p14:dur="1400" advTm="3400"><p159:morph option="byObject"/></p:transition>
  </mc:Choice>
  <mc:Fallback><p:transition spd="slow" advTm="3400"><p:fade/></p:transition></mc:Fallback>
</mc:AlternateContent>
```

  `option`: `byObject` (default), `byWord`, `byChar`.
  For morphing between slides, name corresponding shapes identically in both
  slides; prefix names with `!!` (e.g. `!!orb1`) so PowerPoint matches them.
* **Fade** (`p:fade thruBlk="1"`), **push**, **wipe**, **cover**, **zoom**,
  **split**, **dissolve**, **cut** all use `p14:dur="ms"` inside an
  `mc:AlternateContent` wrapper with a plain fallback.  `direction` maps to
  `left/right/up/down` → `l/r/u/d`.
* `advance_after` (`advTm`) is the auto-advance hold.  In a live show it is
  the pause before advancing (for auto timelines it behaves as a hold after
  the automatic animation sequence).  `kd demo` passes a small hold (900–1200 ms).

---

## 5. Media timing

* Audio and video are embedded as `<p:pic>` with `<a:audioFile>` /
  `<a:videoFile>` (plus the `p14:media` extension) and a media relationship.
* Autoplay timing (verified working in exported video):

```xml
<!-- in an auto-starting main-sequence block at offset start_ms -->
<p:par><p:cTn presetID="1" presetClass="mediacall" presetSubtype="0" fill="hold" nodeType="clickEffect">
  <p:stCondLst><p:cond delay="0"/></p:stCondLst>
  <p:childTnLst><p:cmd type="call" cmd="playFrom(0.0)"><p:cBhvr>
    <p:cTn id="…" dur="CLIP_MS" fill="hold"/><p:tgtEl><p:spTgt spid="MEDIA_SHAPE_ID"/></p:tgtEl>
  </p:cBhvr></p:cmd></p:childTnLst></p:cTn></p:par>
```

```xml
<p:audio><p:cMediaNode vol="90000"><p:cTn id="…" fill="hold" display="0">
  <p:stCondLst><p:cond delay="indefinite"/></p:stCondLst>
  <p:endCondLst><p:cond evt="onStopAudio" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:endCondLst>
</p:cTn><p:tgtEl><p:spTgt spid="MEDIA_SHAPE_ID"/></p:tgtEl></p:cMediaNode></p:audio>
```

* Video uses `<p:video>` and the same `cMediaNode` **without** `endCondLst`.
* Loop: `<p:cTn repeatCount="indefinite" fill="hold" display="0">` on the
  media `cTn` (this is what PowerPoint writes for "Loop until Stopped").
* **Audio icon hiding:** do NOT set `hidden="1"` on the audio picture.
  PowerPoint's own "hidden audio" also loses its audio in `CreateVideo`
  exports.  KinetiDeck instead uses a 1×1 transparent PNG poster and a tiny
  audio shape in the corner (audio remains audible in exported previews).
* **Per-click SFX (`slide.sfx(label, …)`)** embed an audio shape with
  `link=label` and inject a second media call into the same block as the
  labelled effect:

```xml
<!-- sibling of the labelled effect inside the block, delay = effect delay + link_delay_ms -->
<p:par><p:cTn id="…" presetID="1" presetClass="mediacall" presetSubtype="0" fill="hold"
              nodeType="withEffect">
  <p:stCondLst><p:cond delay="EFFECT_DELAY"/></p:stCondLst>
  <p:childTnLst><p:cmd type="call" cmd="playFrom(0.0)"><p:cBhvr>
    <p:cTn id="…" dur="SFX_MS" fill="hold"/><p:tgtEl><p:spTgt spid="SFX_SHAPE_ID"/></p:tgtEl>
  </p:cBhvr></p:cmd></p:childTnLst></p:cTn></p:par>
```

  Inside an interactive trigger sequence the same sibling media call sits in
  the trigger's block.  Missing labels raise `ValueError` at save.
* **Click-to-play media (`autoplay=False`)** get their own interactive
  sequence targeting the media shape itself, in addition to the `<p:audio>`/
  `<p:video>` node:

```xml
<p:seq concurrent="1" nextAc="seek">
  <p:cTn id="…" restart="whenNotActive" fill="hold" evtFilter="cancelBubble" nodeType="interactiveSeq">
    <p:stCondLst><p:cond evt="onClick" delay="0"><p:tgtEl><p:spTgt spid="MEDIA_SPID"/></p:tgtEl></p:cond></p:stCondLst>
    <p:endSync evt="end" delay="0"><p:rtn val="all"/></p:endSync>
    <p:childTnLst><p:par><p:cTn fill="hold"><p:stCondLst><p:cond delay="0"/></p:stCondLst><p:childTnLst>
      <p:par><p:cTn presetID="1" presetClass="mediacall" presetSubtype="0" fill="hold" nodeType="clickEffect">
        <p:stCondLst><p:cond delay="0"/></p:stCondLst><p:childTnLst>
          <p:cmd type="call" cmd="playFrom(0.0)"><p:cBhvr><p:cTn id="…" dur="CLIP_MS" fill="hold"/>
            <p:tgtEl><p:spTgt spid="MEDIA_SPID"/></p:tgtEl></p:cBhvr></p:cmd>
        </p:childTnLst></p:cTn></p:par>
    </p:childTnLst></p:cTn></p:par></p:childTnLst>
  </p:cTn>
  <p:nextCondLst><p:cond evt="onClick" delay="0"><p:tgtEl><p:spTgt spid="MEDIA_SPID"/></p:tgtEl></p:cond></p:nextCondLst>
</p:seq>
```

---

## 6. Dead paths (never emit these)

PowerPoint parses these but silently drops them at playback:

| Bad shape | Verdict | Use instead |
|---|---|---|
| `p:anim` attrName `fill.opacity` | silently dropped | `transparency` emphasis (preset 9) |
| `p:anim` attrName `stroke.opacity` | silently dropped | no native equivalent |
| `p:anim` attrName `stroke.weight` / `line.weight` | silently dropped | no native equivalent |
| `p:anim` attrName `style.fontSize` in isolation | requires full preset 28 compound | avoid / custom compound |
| `p:animEffect filter="image"` without paired `p:set style.opacity` | silently dropped | use `transparency` |
| `p:anim` attrName `style.opacity` with keyframes | silently dropped | `transparency` or `fade`/`fade_out` |
| unknown `animEffect filter` strings | silently ignored | use the filter table in §3 |

The 17 valid `attrName` values PowerPoint actually animates:
`ppt_x`, `ppt_y`, `ppt_w`, `ppt_h`, `r`, `style.rotation`, `style.visibility`,
`fillcolor`, `stroke.color`, `style.color`, `fill.type`, `fill.on`,
`stroke.on`, `style.fontWeight`, `style.textDecorationUnderline`,
`style.fontSize`, `style.opacity`.

`preview.structural_check()` rejects dead-path attrNames, unknown filters,
unpaired `filter="image"`, duplicate timing IDs, missing shape targets and
missing media targets before PowerPoint ever opens the file.

---

## 7. Preview timing: software preview plan vs PowerPoint CreateVideo

**Software preview (`slide.render.software`, default in `kd review`)** is
driven by `Timeline.preview_schedule(...)` stored in the blueprint:

* click-driven steps auto-advance sequentially with 700 ms gaps;
* interactive trigger sequences run automatically after main steps (first at
  +650 ms or immediately if no main content; 800 ms between triggers);
* click-to-play media fire automatically after triggers;
* linked SFX play at their effect start + `delay_ms`;
* slide duration = exact plan (`max(anim_end + hold, media_end)` for auto
  timelines; `content_end + hold` for interactive; `max(adv, media_end)` for
  plain/media slides; 4 s for blank slides);
* audio is mixed at those exact offsets and muxed with AAC — preview length
  matches the live timing plan (showcase: 48.97 s, no inflation).

**PowerPoint `CreateVideo` (`--renderer powerpoint`, optional backend)** was
observed with PowerPoint 16 to behave differently:

1. Slides with an auto timeline play their animations by themselves. Click
   steps are auto-advanced within the slide's video allocation; interactive
   triggers are **not** clicked.
2. On slides with both an auto timeline and embedded audio, the slide holds
   for roughly `animation timeline + audio clip length + advance_after`
   (audio still starts at slide start + `start_ms`).  That is why it is no
   longer the default preview backend.
3. Slides with no `advTm` get `default_slide_duration` seconds.
4. Output height is clamped to the requested `height`; width follows 16:9.
5. `CreateVideoStatus` is polled until 3 (done) or 4 (failed).

Use PowerPoint COM when you want the real engine's rendering, load check, or
timeline counts; use software preview for fast, deterministic, cross-platform
QA including trigger/SFX/click-media coverage.

---

## 8. Verification status of this library

| Feature | How verified |
|---|---|
| fade/wipe/wheel/circle/strip/blinds/checkerboard/barn/randombar filters | oracle visually-verified + PowerPoint opens decks with 0 repair |
| fade, fill_color, text_color, bold, underline, spin, grow, transparency, path, fly, zoom | exported preview frames checked (colours/positions changed as expected) |
| auto timeline starts without click | exported video shows timed sequence without clicks |
| after/with scheduling incl. repeat/autoRev/delay/ease | schedule + exported frames (spin, pulse, grow) and XML ground truth |
| interactive triggers | PowerPoint `InteractiveSequences.Count` = N after opening; software preview auto-runs them and shows the frames + SFX |
| morph/fade/push/cut transitions | PowerPoint opens cleanly; exported video shows transitioned slides (morph tween frame-by-frame not individually asserted) |
| audio autoplay + cue timing | exported video audio decoded; RMS windows match cue offsets (software & PowerPoint main-sequence SFX verified) |
| video autoplay | exported video frames show the clip playing; poster extracted via ffmpeg |
| text builds word/letter | XML matches PowerPoint ground truth (`p:iterate type="wd"` + `tmPct 10000`) |
| text effects across all paragraphs | 3-paragraph text box: `pRg st="0" end="2"` coloured/bolded/underlined all lines in PowerPoint export; unit tests |
| per-click SFX (`slide.sfx`) | media-call XML in effect block; PowerPoint export audio windows for main-sequence SFX; software preview audio windows at label + delay |
| click-to-play video/audio | interactive sequence targeting media shape; COM validate counts; software preview auto-fires video frames/audio |
| software preview renderer | 18 unit tests (duration = preview plan, audio windows, render frames), demo review contact sheets checked |

If you add a new effect, add it here with its verification evidence and a
unit test in `tests/test_core.py`.
