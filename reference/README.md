# PowerPoint Ground Truth

XML captured from **Microsoft PowerPoint 16** while building KinetiDeck
(via COM automation, saved by PowerPoint, then extracted from the `.pptx`).
Use these as the reference when extending `kinetideck/timing.py` or
`kinetideck/transitions.py`.

| File | What it demonstrates |
|---|---|
| `main_click_with_after.xml` | click group + with-previous + after-previous blocks; `grpId=0` in PowerPoint output; plain `bldP animBg=1` |
| `modifiers_repeat_ease.xml` | `delay`, `accel`/`decel` values, `repeatCount="2000"`, `autoRev="1"`, spin preset 8, wipe preset 22 subtype 2, grow preset 6; cursor offset after repeat/autoRev |
| `motion_and_custom_path.xml` | custom effect with motion behavior (`p:set visible` + `animMotion`), built-in PathRight (`presetClass="path"`, `presetID="63"`) |
| `compound_and_growturn.xml` | multiple behaviors in one cTn (animRot + animScale + animMotion + animClr) and PowerPoint's Grow & Turn (`presetID=31`) emission (`ppt_w`, `ppt_h`, `style.rotation`, fade) |
| `text_build_by_word.xml` | `p:iterate type="wd"` + `tmPct val="10000"` inside the effect cTn |
| `trigger_interactive_sequence.xml` | full `interactiveSeq` shape: `restart="whenNotActive"`, `evtFilter="cancelBubble"`, `onClick` with trigger `spTgt`, `endSync`, `nextCondLst` |
| `audio_play_on_entry.xml` | audio `PlayOnEntry`: main-sequence `mediacall` `p:cmd playFrom(0.0)` + `<p:audio>` node with `onStopAudio` end condition |
| `video_play_on_entry.xml` | video `PlayOnEntry`: media call + `<p:video>` node, plus click-to-play interactive seq (`togglePause`) |
| `transitions_morph_fade_push.xml` | `mc:AlternateContent` wrappers: `p159:morph` (Requires p159) with fade fallback, `p:fade thruBlk="1"` + `p14:dur` + `advTm`, push transition |

Additional verified facts not in these files (captured during probing):

* Zoom entrance (`msoAnimEffectZoom`, presetID 23 / subtype 16): `p:set
  visible` + numeric `p:anim` on `ppt_w` and `ppt_h` (fltVal 0 → `#ppt_w` / `#ppt_h`).
* Fly In directions via `EffectParameters.Direction` 1/2/4/8 → subtype 1 (top),
  2 (right), 4 (bottom), 8 (left) with start formulas `0-#ppt_h/2`, `1+#ppt_w/2`,
  `1+#ppt_h/2`, `0-#ppt_w/2`.
* Loop until stopped on media is written as `repeatCount="indefinite"` on the
  media `p:cTn`, not as an attribute on `p:cMediaNode`.
* Audio with cNvPr `hidden="1"` (PowerPoint's own `Shape.Visible = 0`) yields
  no audio stream in `CreateVideo` exports — KinetiDeck uses a transparent
  poster instead.
* In `CreateVideo` exports, slides with auto animations plus audio hold for
  roughly `animation time + audio length + advance_after`; audio starts at
  slide start + `start_ms`.
