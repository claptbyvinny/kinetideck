# Preview & QA — "press Play and actually watch it" (with or without PowerPoint)

KinetiDeck's QA loop is cross-platform by default: structural validation and
the software preview renderer need only Python + Pillow/NumPy + the bundled
ffmpeg.  When Microsoft PowerPoint is installed (Windows), an optional COM
backend adds real-engine load validation and `CreateVideo` export.

One command runs the whole loop:

```powershell
kd review deck.pptx --out out/review              # software preview (default)
kd review deck.pptx --out out/review --renderer powerpoint   # real PowerPoint export
```

---

## 1. Static structural check (`preview.structural_check`)

Pure Python / zip / lxml.  Catches before any renderer sees the file:

* corrupt zip members; malformed slide XML
* duplicate shape ids; duplicate `p:cTn` timing ids
* timing `p:spTgt` / `p:bldP` pointing at missing shapes
* dead-path `attrName`s (silently dropped by PowerPoint) and unknown
  `animEffect filter` strings
* `animEffect filter="image"` without its paired `style.opacity` set
* missing media relationship targets / content-types entries

## 2. Validation (`preview.validate_pptx` / `kd validate`)

Always runs the structural check.  Then, if PowerPoint COM is available and
`use_com` is enabled, it opens the deck in an invisible PowerPoint instance
(`WithWindow=False`), so a file that would show a repair prompt fails here, and
reads the real object model per slide:

* `Slide.Shapes.Count`
* `Slide.TimeLine.MainSequence.Count`
* `Slide.TimeLine.InteractiveSequences.Count`

When pywin32/PowerPoint is absent (non-Windows, or `KD_DISABLE_COM=1`), the
result reports `powerpoint: {available: false, skipped: true}` and validation
passes/fails on the structural result.  `use_com="strict"` turns missing COM
into a failure if you want the hard check in CI on Windows.

```powershell
kd validate out/demo.pptx
kd validate out/demo.pptx --json
$env:KD_DISABLE_COM="1"; kd review out/demo.pptx --out out/review_nocom
```

## 3. Preview renderers

`preview.export_video(pptx, out, renderer="auto"|"software"|"powerpoint")` /
`kd video --renderer …`:

### Software renderer (`kinetideck/render.py`) — default, cross-platform

Requires the sidecar `<deck>.blueprint.json` written by `Deck.save()` (all
KinetiDeck decks have one).  It parses the saved `.pptx` shapes/text/fills/
pictures and the blueprint's **preview plan**, draws frames with Pillow/NumPy
at `fps` (default from CLI: 30), decodes embedded MP4 video frames with ffmpeg,
mixes audio with NumPy, and encodes H.264 + AAC with the bundled ffmpeg.

**Preview plan** (`Timeline.preview_schedule`, stored as
`slides[i].preview` in the blueprint):

| Rule | Value |
|---|---|
| auto timeline slides | effects at schedule times; duration = max(`anim_end + advance_after`, media end) |
| click-driven steps | auto-advanced sequentially with `click_pause_ms` = 700 ms between steps |
| interactive triggers | run automatically after main steps: first at `+trigger_pause_ms` = 650 ms (or immediately if no main content), `between_triggers_ms` = 800 ms between triggers |
| click-to-play media | fired automatically after triggers/media with the 650 ms gap; plays for its clip duration |
| linked SFX (`slide.sfx`) | placed at the linked effect's preview start + `delay_ms` |
| autoplay audio/video | starts at `start_ms` from slide start |
| final hold | `advance_after` (`advTm`) as hold; default 900 ms when no advance is set; blank slides 4 s |

Because the plan is deterministic, preview duration = sum of
`slide_duration_ms` (demo showcase: **48.97 s** vs ~75 s from PowerPoint's
audio hold quirk).  Trigger effects and click-to-play media are visible in the
contact sheets, and audio cue windows line up with the plan.

Software renderer fidelity: fade/wipe (4 directions)/circle/fly/zoom/appear/
disappear, spin, grow/shrink/pulse, transparency, fill/text colour, bold,
underline, blink, motion paths, custom compounds; video playback; static
images (first frame of GIF); gradients, alpha, shadows (outerShdw), glow,
rounded rects, ellipses, block arrows, connectors with arrowheads, text wrap/
alignment/anchors/character spacing/symbol fallback.  Approximations: exotic
filters (wheel/wedge/strips/blinds/checkerboard/barn/randombar/dissolve)
render as opacity/blinds; push/cover/wipe transitions are crossfades; morph is
a crossfade (not geometric interpolation); GIFs are not animated; video shape
transforms are not applied to decoded frames; text metrics differ slightly
from PowerPoint.

### PowerPoint COM renderer (`--renderer powerpoint`) — optional real engine

Runs `Presentation.CreateVideo` and analyses the MP4 (kept from the earlier
implementation).  Known quirk of this backend: on slides that have **both**
auto animations and embedded audio, `CreateVideo` holds the slide for roughly
`animation timeline + audio clip length + advance_after` (audio itself still
starts at slide start in sync), and interactive trigger sequences are never
clicked.  That is exactly why the default `review` uses the software renderer;
use `--renderer powerpoint` when you want the real-engine cross-check on
Windows with PowerPoint.

### `auto` selection

`auto` = software if `<deck>.blueprint.json` with preview plans exists, else
PowerPoint COM if available, else raises a clear error.

## 4. Storyboard + telemetry (`kd review` / `preview.storyboard`)

Outputs in the review folder:

| File | Contents |
|---|---|
| `preview.mp4` | rendered preview (H.264/AAC when audio exists) |
| `storyboard_01.png`, `storyboard_02.png`, … | timestamped contact sheets (24 tiles over the timeline) for visual inspection |
| `motion_report.json` | video info, export/renderer details, motion samples, active windows, scene cuts, peak times, audio windows, contact sheets |
| `review_report.md` | human/agent-readable summary: validation, renderer, duration/resolution/audio, telemetry, timeline |
| `review.json` | full machine-readable review |
| `timeline.txt` / `timeline.json` | compiled schedule per slide (+ preview plan when blueprint exists) |

Motion telemetry samples frames at `sample_fps` (default 2), computes mean
absolute pixel diff between consecutive frames and reports active windows,
scene cuts, peak motion times and an ASCII curve.  Audio telemetry decodes the
exported audio to mono RMS windows so cue offsets can be verified against the
preview plan (e.g. the showcase trigger SFX and click-to-play chime appear as
windows after the trigger events).

## 5. COM safety rules (when PowerPoint is used)

* Decks are opened read-only and closed afterwards.
* PowerPoint is only `Quit()` when it had zero presentations before we started.
* Do not run COM validation/export while you have unsaved work in PowerPoint.
* If a malformed non-KinetiDeck deck hangs PowerPoint on open, kill
  `POWERPNT.EXE` and run `kd validate --no-com` to debug XML first.

## CLI summary

```powershell
kd doctor                                # deps, ffmpeg binary, PowerPoint optional
kd validate deck.pptx                    # structural + optional PowerPoint load
kd timeline deck.pptx                    # schedule / effects summary
kd video deck.pptx --out out/preview.mp4 # export preview (--renderer auto|software|powerpoint)
kd storyboard deck.pptx --out out/sb     # preview + contact sheets + telemetry
kd review deck.pptx --out out/review     # everything + report.md/json
kd build projects/x/deck.py --review     # run build() then review
kd demo                                  # build + review showcase -> out/demo.pptx + out/review/
```
