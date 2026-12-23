"""Command line interface for KinetiDeck (``kd`` / ``python -m kinetideck``)."""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
from pathlib import Path
import sys
import time
import traceback
from typing import Any

from . import __version__


def _print_json(obj: Any) -> None:
    print(json.dumps(obj, indent=2, ensure_ascii=False, default=str))


def _load_build_fn(script: Path):
    script = script.resolve()
    if not script.exists():
        raise FileNotFoundError(f"Build script not found: {script}")
    sys.path.insert(0, str(script.parent))
    try:
        spec = importlib.util.spec_from_file_location(f"kinetideck_project_{script.stem}", script)
        mod = importlib.util.module_from_spec(spec)
        assert spec and spec.loader
        spec.loader.exec_module(mod)
    finally:
        try:
            sys.path.remove(str(script.parent))
        except ValueError:
            pass
    if not hasattr(mod, "build"):
        raise AttributeError(f"{script} must define build() -> Deck")
    return mod.build


def _build_script(script: Path, out_path: Path | None = None) -> Path:
    from .deck import Deck
    build = _load_build_fn(script)
    result = build()
    if isinstance(result, (str, os.PathLike)):
        return Path(result).resolve()
    if not isinstance(result, Deck):
        raise TypeError(f"build() must return a KinetiDeck Deck or a path, got {type(result).__name__}")
    if out_path is None:
        out_path = script.resolve().parent / "out" / (script.stem.replace("deck", "deck") + ".pptx")
        if script.stem == "deck":
            out_path = script.resolve().parent / "out" / "deck.pptx"
    out_path = Path(out_path)
    result.save(out_path)
    return out_path.resolve()


# ---------------------------------------------------------------------------
# Review pipeline
# ---------------------------------------------------------------------------
def review_deck(pptx: str | os.PathLike, out_dir: str | os.PathLike, *, height: int = 480,
                fps: int = 30, sample_fps: float = 2.0, quality: int = 85,
                default_slide_duration: float = 5.0, use_com: bool = True,
                timeout: float = 900.0, renderer: str = "auto") -> dict[str, Any]:
    from . import preview as pv
    pptx = Path(pptx).resolve()
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    val = pv.validate_pptx(pptx, use_com=use_com)
    tl = pv.timeline_report(pptx)
    (out / "timeline.txt").write_text(pv.format_timeline_report(tl), encoding="utf-8")
    (out / "timeline.json").write_text(json.dumps(tl, indent=2, ensure_ascii=False), encoding="utf-8")
    sb: dict[str, Any] | None = None
    error: str | None = None
    if val["ok"] and use_com:
        try:
            sb = pv.storyboard(pptx, out, height=height, fps=fps, sample_fps=sample_fps,
                               quality=quality, default_slide_duration=default_slide_duration,
                               timeout=timeout, renderer=renderer)
        except Exception as ex:
            error = f"{type(ex).__name__}: {ex}"
    result: dict[str, Any] = {
        "pptx": str(pptx), "out_dir": str(out), "validation": val,
        "timeline": {"slide_count": tl["slide_count"], "slides": tl["slides"]},
        "storyboard": sb if sb is None else {
            "video": sb["video"], "video_info": sb["video_info"],
            "renderer": sb.get("renderer"), "export": sb.get("export"),
            "motion": sb["motion"], "audio": sb["audio"], "contact_sheets": sb["contact_sheets"],
        },
        "video_error": error,
    }
    (out / "review.json").write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    # markdown summary
    lines = [f"# KinetiDeck review — {pptx.name}", ""]
    lines.append(f"- Deck: `{pptx}`")
    lines.append(f"- Validation: **{'PASS' if val['ok'] else 'FAIL'}** — {len(tl['slides'])} slides")
    if val.get("powerpoint") and val["powerpoint"].get("available") and val["powerpoint"].get("ok"):
        ppt = val["powerpoint"]
        lines.append(f"- PowerPoint {ppt['version']} opened the file cleanly; main-sequence effects per slide: "
                     + ", ".join(str(s.get('main_effects')) for s in ppt["slides"])
                     + "; interactive sequences per slide: "
                     + ", ".join(str(s.get('interactive_sequences')) for s in ppt["slides"]))
    elif val.get("powerpoint") and val["powerpoint"].get("skipped"):
        lines.append("- PowerPoint COM not available — structural validation only (optional real-engine check skipped).")
    if sb:
        lines.append(f"- Preview renderer: **{sb.get('renderer', 'unknown')}**")
    if val.get("errors"):
        lines += ["", "## Errors"] + [f"- {e}" for e in val["errors"]]
    if val.get("warnings"):
        lines += ["", "## Warnings"] + [f"- {w}" for w in val["warnings"]]
    if sb:
        vi = sb["video_info"]
        lines += ["", "## Preview video"]
        lines.append(f"- `{sb['video']}` — {vi.get('duration_s')}s, "
                     f"{vi['video']['width']}x{vi['video']['height']} @ {vi['video']['fps']} fps"
                     if vi.get("video") else f"- `{sb['video']}`")
        lines.append(f"- Audio track: {'yes' if vi.get('has_audio') else 'no'}")
        lines.append(f"- Motion active windows (s): {sb['motion']['active_windows']}")
        lines.append(f"- Scene changes (s): {sb['motion']['scene_cuts']}")
        if sb.get("audio"):
            lines.append(f"- Audio active windows (s): {sb['audio']['active_windows']} (peak RMS {sb['audio']['peak_rms']})")
        lines.append("- Contact sheets: " + ", ".join(f"`{Path(p).name}`" for p in sb["contact_sheets"]))
        lines += ["", "## Motion telemetry", "```", "t(s)  motion", ]
        for s in sb["motion_samples"]:
            lines.append(f"{s['t']:5.2f}  {'#' * max(0, int(min(40, s['motion'] * 2)))} {s['motion']}")
        lines.append("```")
    elif error:
        lines += ["", "## Preview error", f"- {error}"]
    lines += ["", "## Timeline", "```", pv.format_timeline_report(tl), "```"]
    (out / "review_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return result


# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------
def cmd_doctor(args: argparse.Namespace) -> int:
    from . import preview as pv
    res = pv.doctor()
    if args.json:
        _print_json(res)
    else:
        print(f"KinetiDeck {__version__} doctor - {'OK' if res['ok'] else 'PROBLEMS FOUND'}")
        for k, v in res["checks"].items():
            if isinstance(v, dict):
                print(f"  {k:12} {v.get('version', v.get('path', v))}")
                if "path" in v:
                    print(f"  {'':12} {v['path']}")
            else:
                print(f"  {k:12} {v}")
    return 0 if res["ok"] else 1


def cmd_validate(args: argparse.Namespace) -> int:
    from . import preview as pv
    res = pv.validate_pptx(args.pptx, use_com=not args.no_com)
    if args.json:
        _print_json(res)
    else:
        print(f"Deck: {args.pptx}")
        print(f"Structural check: {'PASS' if not [e for e in res['errors'] if not e.startswith('PowerPoint')] else 'FAIL'}")
        for e in res["errors"]:
            print("  ERROR:", e)
        for w in res["warnings"]:
            print("  warn :", w)
        if res.get("powerpoint") and res["powerpoint"].get("available") and res["powerpoint"].get("ok"):
            ppt = res["powerpoint"]
            print(f"PowerPoint {ppt['version']}: opened cleanly")
            for s, p in zip(res["slides"], ppt["slides"]):
                print(f"  slide {s['index']}: {s['shapes']} shapes · structure sees {s['timing']['effects']} effect(s), "
                      f"{s['timing']['triggers']} trigger seq(s) · PowerPoint sees main={p['main_effects']}, interactive={p['interactive_sequences']}")
        elif res.get("powerpoint") and res["powerpoint"].get("skipped"):
            print(f"PowerPoint COM: skipped ({res['powerpoint'].get('reason', 'not available')})")
            for s in res["slides"]:
                print(f"  slide {s['index']}: {s['shapes']} shapes · structure sees {s['timing']['effects']} effect(s), "
                      f"{s['timing']['triggers']} trigger seq(s)")
        elif res.get("powerpoint"):
            print("PowerPoint:", res["powerpoint"].get("error"))
        print("RESULT:", "PASS" if res["ok"] else "FAIL")
    return 0 if res["ok"] else 1


def cmd_timeline(args: argparse.Namespace) -> int:
    from . import preview as pv
    rep = pv.timeline_report(args.pptx)
    if args.json:
        _print_json(rep)
    else:
        print(pv.format_timeline_report(rep))
    return 0


def cmd_video(args: argparse.Namespace) -> int:
    from . import preview as pv
    res = pv.export_video(args.pptx, args.out, renderer=args.renderer, height=args.height, fps=args.fps,
                          quality=args.quality, default_slide_duration=args.default_slide_duration,
                          timeout=args.timeout)
    print(f"Preview video: {res['out']}  ({res['size_bytes'] / 1e6:.2f} MB, {res['elapsed_s']}s, renderer={res.get('renderer')})")
    info = pv.video_info(res["out"])
    print(f"  duration {info['duration_s']}s · video {info['video']} · audio {'yes' if info['has_audio'] else 'no'}")
    return 0


def cmd_storyboard(args: argparse.Namespace) -> int:
    from . import preview as pv
    sb = pv.storyboard(args.pptx, args.out, height=args.height, fps=args.fps, sample_fps=args.sample_fps,
                       quality=args.quality, video_path=args.video, timeout=args.timeout,
                       renderer=args.renderer)
    print(f"Storyboard frames: {', '.join(sb['contact_sheets'])}")
    print(f"Report: {Path(args.out) / 'motion_report.json'}  (renderer={sb.get('renderer')})")
    print("Motion windows:", sb["motion"]["active_windows"])
    print("Scene cuts:", sb["motion"]["scene_cuts"])
    if sb.get("audio"):
        print("Audio windows:", sb["audio"]["active_windows"])
    return 0


def cmd_review(args: argparse.Namespace) -> int:
    res = review_deck(args.pptx, args.out, height=args.height, fps=args.fps, sample_fps=args.sample_fps,
                      quality=args.quality, use_com=not args.no_com, timeout=args.timeout,
                      renderer=args.renderer)
    val = res["validation"]
    print(f"Validation: {'PASS' if val['ok'] else 'FAIL'}  ({len(res['timeline']['slides'])} slides)")
    for e in val.get("errors", []):
        print("  ERROR:", e)
    if res.get("storyboard"):
        sb = res["storyboard"]
        print(f"Preview: {sb['video']}  (renderer={sb.get('renderer')})")
        print(f"Sheets : {', '.join(Path(p).name for p in sb['contact_sheets'])}")
        print(f"Report : {Path(args.out) / 'review_report.md'}")
    if res.get("video_error"):
        print("VIDEO ERROR:", res["video_error"])
        return 1
    return 0 if val["ok"] else 1


def cmd_build(args: argparse.Namespace) -> int:
    script = Path(args.script)
    out = Path(args.out) if args.out else None
    t0 = time.time()
    pptx = _build_script(script, out)
    print(f"Built: {pptx}  ({pptx.stat().st_size / 1024:.0f} KB, {time.time() - t0:.1f}s)")
    if args.review:
        rev_dir = Path(args.review_dir) if args.review_dir else script.resolve().parent / "out" / "review"
        res = review_deck(pptx, rev_dir, height=args.height, fps=args.fps, use_com=not args.no_com,
                          renderer=args.renderer)
        val = res["validation"]
        print(f"Review: {'PASS' if val['ok'] else 'FAIL'} · report: {rev_dir / 'review_report.md'}")
        for e in val.get("errors", []):
            print("  ERROR:", e)
        if res.get("video_error"):
            print("  VIDEO ERROR:", res["video_error"])
            return 1
        return 0 if val["ok"] else 1
    return 0


def cmd_new(args: argparse.Namespace) -> int:
    from .scaffold import new_project
    root = new_project(args.name, base_dir=args.dir, title=args.title)
    print(f"Created project: {root}")
    print(f"  deck.py -> {root / 'deck.py'}")
    print("Next:")
    print(f"  kd build {root / 'deck.py'} --review")
    return 0


def _find_showcase() -> Path:
    here = Path(__file__).resolve()
    candidates = [Path.cwd() / "examples" / "01_showcase.py",
                  here.parent.parent / "examples" / "01_showcase.py",
                  here.parent / "examples" / "01_showcase.py"]
    for c in candidates:
        if c.exists():
            return c
    raise FileNotFoundError("examples/01_showcase.py not found; run from the kinetideck workspace")


def cmd_demo(args: argparse.Namespace) -> int:
    script = _find_showcase()
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    pptx = _build_script(script, out_dir / "demo.pptx")
    print(f"Built demo deck: {pptx}")
    if not args.no_review:
        res = review_deck(pptx, out_dir / "review", height=args.height, fps=args.fps, use_com=True,
                          renderer=args.renderer)
        val = res["validation"]
        print(f"Review: {'PASS' if val['ok'] else 'FAIL'} · {out_dir / 'review' / 'review_report.md'}")
        for e in val.get("errors", []):
            print("  ERROR:", e)
        if res.get("video_error"):
            print("  VIDEO ERROR:", res["video_error"])
        if res.get("storyboard"):
            print("Preview:", res["storyboard"]["video"])
        return 0 if val["ok"] and not res.get("video_error") else 1
    return 0


def cmd_sounds(args: argparse.Namespace) -> int:
    from .synth import describe_sounds
    sounds = describe_sounds()
    if args.json:
        _print_json([{"name": n, "description": d} for n, d in sounds])
    else:
        for n, d in sounds:
            print(f"{n:10} {d}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    from . import __version__
    p = argparse.ArgumentParser(prog="kd", description="KinetiDeck — animation-first PowerPoint workspace for AI agents")
    p.add_argument("--version", action="version", version=f"KinetiDeck {__version__}")
    sub = p.add_subparsers(dest="command", required=True)

    d = sub.add_parser("doctor", help="check Python deps, ffmpeg and PowerPoint COM")
    d.add_argument("--json", action="store_true")
    d.set_defaults(func=cmd_doctor)

    v = sub.add_parser("validate", help="structural + real PowerPoint load validation")
    v.add_argument("pptx")
    v.add_argument("--json", action="store_true")
    v.add_argument("--no-com", action="store_true", help="structural checks only")
    v.set_defaults(func=cmd_validate)

    t = sub.add_parser("timeline", help="print the animation timeline of a deck")
    t.add_argument("pptx")
    t.add_argument("--json", action="store_true")
    t.set_defaults(func=cmd_timeline)

    vid = sub.add_parser("video", help="export a playback preview video via PowerPoint")
    vid.add_argument("pptx")
    vid.add_argument("--out", required=True)
    vid.add_argument("--height", type=int, default=720)
    vid.add_argument("--fps", type=int, default=30)
    vid.add_argument("--quality", type=int, default=85)
    vid.add_argument("--default-duration", type=float, default=5.0)
    vid.add_argument("--timeout", type=float, default=900.0)
    vid.add_argument("--renderer", choices=["auto", "software", "powerpoint"], default="auto",
                     help="auto=software when blueprint exists, else PowerPoint COM")
    vid.set_defaults(func=cmd_video)

    sb = sub.add_parser("storyboard", help="export preview + contact sheets + motion/audio telemetry")
    sb.add_argument("pptx")
    sb.add_argument("--out", required=True)
    sb.add_argument("--height", type=int, default=480)
    sb.add_argument("--fps", type=int, default=30)
    sb.add_argument("--sample-fps", type=float, default=2.0)
    sb.add_argument("--quality", type=int, default=85)
    sb.add_argument("--video", default=None, help="reuse an existing preview video")
    sb.add_argument("--timeout", type=float, default=900.0)
    sb.add_argument("--renderer", choices=["auto", "software", "powerpoint"], default="auto")
    sb.set_defaults(func=cmd_storyboard)

    r = sub.add_parser("review", help="validate + timeline + preview video + storyboard in one go")
    r.add_argument("pptx")
    r.add_argument("--out", required=True)
    r.add_argument("--height", type=int, default=480)
    r.add_argument("--fps", type=int, default=30)
    r.add_argument("--sample-fps", type=float, default=2.0)
    r.add_argument("--quality", type=int, default=85)
    r.add_argument("--timeout", type=float, default=900.0)
    r.add_argument("--no-com", action="store_true")
    r.add_argument("--renderer", choices=["auto", "software", "powerpoint"], default="auto")
    r.set_defaults(func=cmd_review)

    b = sub.add_parser("build", help="run build() from a project deck.py and save the .pptx")
    b.add_argument("script")
    b.add_argument("--out", default=None)
    b.add_argument("--review", action="store_true", help="run full QA + preview after building")
    b.add_argument("--review-dir", default=None)
    b.add_argument("--height", type=int, default=480)
    b.add_argument("--fps", type=int, default=30)
    b.add_argument("--no-com", action="store_true")
    b.add_argument("--renderer", choices=["auto", "software", "powerpoint"], default="auto")
    b.set_defaults(func=cmd_build)

    n = sub.add_parser("new", help="scaffold a new deck project")
    n.add_argument("name")
    n.add_argument("--dir", default="projects")
    n.add_argument("--title", default=None)
    n.set_defaults(func=cmd_new)

    dm = sub.add_parser("demo", help="build the showcase demo deck and review it")
    dm.add_argument("--out", default="out")
    dm.add_argument("--height", type=int, default=480)
    dm.add_argument("--fps", type=int, default=30)
    dm.add_argument("--no-review", action="store_true")
    dm.add_argument("--renderer", choices=["auto", "software", "powerpoint"], default="auto")
    dm.set_defaults(func=cmd_demo)

    snd = sub.add_parser("sounds", help="list procedural sound names for synth.py")
    snd.add_argument("--json", action="store_true")
    snd.set_defaults(func=cmd_sounds)
    return p


def main(argv: list[str] | None = None) -> int:
    # Windows consoles often default to cp1252; report text contains arrows/dashes.
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
        except Exception:
            pass
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args) or 0)
    except KeyboardInterrupt:
        print("Interrupted", file=sys.stderr)
        return 130
    except Exception as ex:
        print(f"error: {type(ex).__name__}: {ex}", file=sys.stderr)
        if os.environ.get("KD_DEBUG"):
            traceback.print_exc()
        return 1
