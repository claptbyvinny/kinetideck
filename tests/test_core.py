"""Non-COM unit tests for KinetiDeck core (fast; run with pytest)."""
from __future__ import annotations

import json
import re
import sys
import wave
import zipfile
from pathlib import Path

import numpy as np
import pytest

from kinetideck import Deck, Theme, Timeline, path_arc, path_circle
from kinetideck.anim import make_effect
from kinetideck.constants import FILTER_PRESETS
from kinetideck.motion import advance, burst, render_gif, render_video
from kinetideck.preview import inspect_slide_xml, structural_check, video_info
from kinetideck.scaffold import new_project
from kinetideck.synth import SoundCue, make_soundtrack, mix_cues, write_wav
from kinetideck.timing import MediaNode, compile_timing


# --------------------------------------------------------------------------- paths
def test_path_circle_starts_and_ends_at_origin():
    p = path_circle(0.1)
    assert p.startswith("M 0 0")
    assert p.endswith("E")
    assert "C" in p
    arc = path_arc(0.2)
    assert arc.endswith("E")


# --------------------------------------------------------------------------- effects
def test_make_effect_table():
    f = make_effect("fade")
    assert (f.effect, f.preset_class, f.preset_id) == ("filter", "entr", 10)
    w = make_effect("wipe", direction="right")
    assert w.opts["filter"] == "wipe(right)"
    assert (w.preset_id, w.preset_subtype) == FILTER_PRESETS["wipe(right)"]
    fout = make_effect("fade_out")
    assert fout.mode == "exit"
    fout2 = make_effect("fade", mode="exit")
    assert fout2.mode == "exit"
    fly = make_effect("fly", direction="left")
    assert fly.opts["attr"] == "ppt_x" and fly.preset_subtype == 8
    with pytest.raises(ValueError):
        make_effect("not_a_real_effect")
    with pytest.raises(ValueError):
        make_effect("wipe", direction="sideways")


# --------------------------------------------------------------------------- timelines
def _deck_with_shapes():
    d = Deck("t", theme=Theme.midnight())
    s = d.add_slide()
    for nm in ("a", "b", "c", "d"):
        s.text(nm, 1, 1, 1, 0.5, size=20, name=nm)
    return d, s


def test_auto_schedule_with_after():
    d, s = _deck_with_shapes()
    tl = s.animate(auto=True)
    tl.click("a", "fade", duration=500)
    tl.with_prev("b", "fade", duration=300)
    tl.after_prev("c", "fade", duration=400, label="c")
    tl.after_prev("d", "fade", duration=250, delay=50)
    rows = {r["target"]: r for r in tl.schedule()}
    assert rows["a"]["start_ms"] == 0 and rows["a"]["end_ms"] == 500
    assert rows["b"]["start_ms"] == 0 and rows["b"]["end_ms"] == 300
    assert rows["c"]["start_ms"] == 500 and rows["c"]["end_ms"] == 900
    assert rows["d"]["start_ms"] == 950 and rows["d"]["end_ms"] == 1200
    assert tl.total_ms == 1200
    assert tl.cue_time("c") == 500


def test_click_timeline_groups_and_stagger():
    d, s = _deck_with_shapes()
    tl = s.animate()
    tl.click(["a", "b", "c"], "fade", duration=300, stagger=100)
    tl.click("d", "fly", direction="top", duration=400)
    assert tl.click_count == 2
    rows = tl.schedule()
    starts = {r["target"]: r["start_ms"] for r in rows if r["target"] != "d"}
    assert starts == {"a": 0, "b": 100, "c": 200}
    assert [r["trigger"] for r in rows if r["target"] != "d"] == ["click", "with", "with"]
    assert [r for r in rows if r["target"] == "d"][0]["trigger"] == "click"


def test_repeat_and_auto_reverse_duration():
    d, s = _deck_with_shapes()
    tl = s.animate(auto=True)
    tl.click("a", "spin", duration=500, repeat=2, auto_reverse=True)
    tl.after_prev("b", "fade", duration=100)
    rows = {r["target"]: r for r in tl.schedule()}
    assert rows["a"]["end_ms"] == 2000          # 500 * 2 * 2
    assert rows["b"]["start_ms"] == 2000
    assert tl.total_ms == 2100


def test_pulse_defaults_and_transparency_options():
    pulse = make_effect("pulse")
    assert pulse.opts["auto_reverse"] is True and pulse.opts["repeat"] == 2
    d, s = _deck_with_shapes()
    tl = s.animate(auto=True)
    tl.click("a", "pulse")
    tl.after_prev("b", "transparency", to=0.4, duration=300)
    rows = {r["target"]: r for r in tl.schedule()}
    assert rows["a"]["auto_reverse"] is True
    assert rows["a"]["end_ms"] == 250 * 2 * 2
    assert rows["b"]["start_ms"] == 1000


# --------------------------------------------------------------------------- XML compile
def test_compile_timing_structure_and_builds(tmp_path):
    d = Deck("xml", theme=Theme.midnight())
    s = d.add_slide(transition="morph", transition_ms=900, advance_after_ms=1200)
    s.text("Title", 1, 1, 4, 0.7, size=32, name="title")
    s.rect(1, 2, 2.5, 1.4, fill="#131D38", radius=0.2, text="Card", name="card")
    tl = s.animate(auto=True)
    tl.click("title", "text_color", to="#5EEAD4", duration=400)
    tl.after_prev("card", "fill_color", to="#F472B6", duration=500)
    tl.after_prev("card", "path", dx_in=2.0, dy_in=1.0, duration=800, ease="inout")
    tl.after_prev("card", "fade_out", duration=300)
    s2 = d.add_slide()
    btn = s2.pill(1, 1, 2, 0.6, fill="#5EEAD4", text="GO", name="btn")
    panel = s2.rect(1, 2.5, 2, 1, fill="#131D38", name="panel")
    tl2 = s2.animate()
    trg = tl2.trigger("btn")
    trg.click("panel", "spin", by=360, duration=700)
    trg.after_prev("panel", "fill_color", to="#F472B6", duration=300)
    out = tmp_path / "xml.pptx"
    d.save(out)

    assert structural_check(out)["ok"], structural_check(out)["errors"]
    with zipfile.ZipFile(out) as z:
        x1 = z.read("ppt/slides/slide1.xml").decode()
        x2 = z.read("ppt/slides/slide2.xml").decode()
    assert "p159:morph" in x1 and "mc:AlternateContent" in x1 and 'advTm="1200"' in x1
    assert 'presetID="3" presetClass="emph" presetSubtype="2"' in x1
    assert '<p:txEl><p:pRg st="0" end="0"/></p:txEl>' in x1
    assert 'presetID="19"' in x1
    assert 'build="p" rev="1"' in x1 and 'build="allAtOnce"' in x1
    assert 'nodeType="interactiveSeq"' in x2 and 'evt="onClick"' in x2 and "spTgt" in x2
    # unique timing IDs
    ids = re.findall(r'<p:cTn id="(\d+)"', x1)
    assert len(ids) == len(set(ids))
    info = inspect_slide_xml(x1)
    assert info["transition"]["kind"] == "morph"
    assert len(info["groups"]) == 1 and len(info["groups"][0]["effects"]) == 4
    info2 = inspect_slide_xml(x2)
    assert len(info2["triggers"]) == 1 and info2["triggers"][0]["effects"] == 2


def test_custom_compound_and_more_emphasis_compile(tmp_path):
    d, s = _deck_with_shapes()
    tl = s.animate(auto=True)
    tl.click("a", "custom", duration=600, behaviors=[
        {"type": "motion", "dx_in": 2, "dy_in": 1}, {"type": "rotate", "by": 180},
        {"type": "scale", "scale": 130}, {"type": "transparency", "to": 0.6},
        {"type": "fill_color", "to": "#112233"},
    ])
    tl.after_prev("b", "blinds", direction="vertical", duration=300)
    tl.after_prev("c", "wheel", spokes=4, duration=300)
    tl.after_prev("d", "underline", duration=300)
    out = tmp_path / "custom.pptx"
    d.save(out)
    res = structural_check(out)
    assert res["ok"], res["errors"]
    x = zipfile.ZipFile(out).read("ppt/slides/slide1.xml").decode()
    for needle in ("animMotion", "animRot", "animScale", 'filter="image"', "blinds(vertical)",
                   "wheel(4)", "style.textDecorationUnderline"):
        assert needle in x


def test_media_timing_audio_and_video(tmp_path):
    wav = tmp_path / "tone.wav"
    write_wav(wav, np.sin(2 * np.pi * 440 * np.arange(4410) / 44100) * 0.3)
    # tiny 0.25s mp4
    clip = tmp_path / "clip.mp4"
    render_video(clip, lambda t: np.full((90, 160, 3), int(30 + t * 200), dtype=np.uint8), 0.25,
                 size=(160, 90), fps=12, quiet=True)
    d = Deck("media", theme=Theme.midnight())
    s = d.add_slide()
    s.text("Audio", 1, 1, 3, 0.6, size=30, name="t")
    s.audio(wav, autoplay=True, volume=0.8, start_ms=150, loop=True, name="a")
    s2 = d.add_slide()
    s2.video(clip, 1, 1, 3.2, 1.8, autoplay=True, loop=True, volume=0.0, name="v")
    out = tmp_path / "media.pptx"
    d.save(out)
    assert structural_check(out)["ok"], structural_check(out)["errors"]
    with zipfile.ZipFile(out) as z:
        x1 = z.read("ppt/slides/slide1.xml").decode()
        x2 = z.read("ppt/slides/slide2.xml").decode()
        rels = z.read("ppt/slides/_rels/slide1.xml.rels").decode()
    assert "<a:audioFile" in x1 and "<a:videoFile" not in x1
    assert 'hidden="1"' not in x1
    assert "relationships/audio" in rels
    assert "<p:audio>" in x1 and 'repeatCount="indefinite"' in x1
    assert 'cmd="playFrom(0.0)"' in x1
    assert "<p:video>" in x2 and "<p:cmd" in x2 and 'cmd="playFrom(0.0)"' in x2
    info = inspect_slide_xml(x1)
    assert info["media"] == [{"kind": "audio", "spid": "3"}]


# --------------------------------------------------------------------------- synth
def test_synth_mix_cues_timing(tmp_path):
    cues = [SoundCue("pop", 500, gain=1.0, params={"freq": 400}), SoundCue("chime", 900, gain=0.5)]
    buf = mix_cues(cues, total_ms=1200, tail_ms=100)
    sr = 44100
    assert buf.shape == (int(round(1.3 * sr)), 2)
    mono = np.abs(buf).mean(axis=1)
    pre = mono[: int(0.45 * sr)].max()
    mid = mono[int(0.5 * sr): int(0.7 * sr)].max()
    late = mono[int(0.9 * sr): int(1.07 * sr)].max()
    assert pre < 1e-4 and mid > 0.02 and late > 0.01
    out = tmp_path / "mix.wav"
    make_soundtrack(out, cues, total_ms=1200)
    with wave.open(str(out), "rb") as w:
        assert w.getnchannels() == 2 and w.getframerate() == 44100 and w.getnframes() > 0


# --------------------------------------------------------------------------- motion
def test_motion_render_mp4_and_gif(tmp_path):
    def draw(t):
        img = np.zeros((90, 160, 3), dtype=np.uint8)
        img[:, : int(20 + t * 220) % 160] = (94, 234, 212)
        return img

    mp4 = tmp_path / "m.mp4"
    render_video(mp4, draw, 0.5, size=(160, 90), fps=20, crf=28)
    info = video_info(mp4)
    assert info["video"]["width"] == 160 and info["video"]["height"] == 90
    assert 0.3 < info["duration_s"] < 0.8
    gif = tmp_path / "m.gif"
    render_gif(gif, draw, 0.3, size=(160, 90))
    assert gif.exists() and gif.stat().st_size > 500


def test_particles_lifecycle():
    parts = burst((100, 100), count=40, speed=(50, 200), life=(0.2, 0.4), seed=3)
    assert len(parts) == 40
    alive = parts
    steps = 0
    while alive and steps < 100:
        alive = advance(alive, 0.05, gravity=100)
        steps += 1
    assert steps > 3 and len(alive) < 40


# --------------------------------------------------------------------------- scaffold
def test_scaffold_project_builds(tmp_path):
    root = new_project("My Deck", base_dir=tmp_path, title="My Deck")
    assert (root / "deck.py").exists() and (root / "out").is_dir()
    code = (root / "deck.py").read_text(encoding="utf-8")
    assert "def build()" in code and "My Deck" in code
    with pytest.raises(FileExistsError):
        new_project("My Deck", base_dir=tmp_path)


# --------------------------------------------------------------------------- new fixes
def test_text_effects_target_all_paragraphs_by_default(tmp_path):
    d = Deck("paras", theme=Theme.midnight())
    s = d.add_slide()
    s.text("One\nTwo\nThree", 0.8, 0.8, 6, 2.2, size=30, name="multi")
    s.text("Two paras\nhere", 0.8, 3.4, 6, 1.2, size=24, name="subset")
    tl = s.animate(auto=True)
    tl.click("multi", "text_color", to="#FF4040", duration=200)
    tl.after_prev("multi", "bold", duration=100)
    tl.after_prev("multi", "underline", duration=100)
    tl.after_prev("multi", "color_pulse", to="#00FF88", duration=100)
    tl.after_prev("subset", "text_color", to="#00FF88", duration=200, paragraph=1)
    out = tmp_path / "paras.pptx"
    d.save(out)
    x = zipfile.ZipFile(out).read("ppt/slides/slide1.xml").decode()
    assert x.count('<p:pRg st="0" end="2"/>') >= 5      # text_color, bold, underline, 2 color_pulse animClr
    assert '<p:pRg st="1" end="1"/>' in x              # paragraph=1 override
    assert structural_check(out)["ok"]


def test_sfx_audio_and_click_to_play_media(tmp_path):
    from kinetideck.synth import write_wav
    wav = tmp_path / "tone.wav"
    write_wav(wav, np.sin(2 * np.pi * 440 * np.arange(4410) / 44100) * 0.3)
    clip = tmp_path / "clip.mp4"
    render_video(clip, lambda t: np.full((90, 160, 3), int(40 + t * 200), dtype=np.uint8), 0.4,
                 size=(160, 90), fps=10, crf=28)
    d = Deck("media2", theme=Theme.midnight())
    s = d.add_slide()
    s.text("Title", 0.8, 0.6, 5, 0.8, size=32, name="title")
    s.rect(0.8, 2.0, 2.4, 1.2, fill="#131D38", radius=0.2, text="Card", name="card")
    tl = s.animate(auto=True)
    tl.click("title", "fade", duration=300, label="intro")
    tl.after_prev("card", "fill_color", to="#F472B6", duration=400, label="recolor")
    s.sfx("recolor", "whoosh", gain=0.6, delay_ms=50)
    s.audio(wav, autoplay=False, name="click_audio", x=1, y=5, w=0.5, h=0.5)
    s2 = d.add_slide()
    s2.text("Trigger", 0.8, 0.5, 5, 0.7, size=30, name="h")
    btn = s2.pill(0.8, 1.4, 2, 0.7, fill="#5EEAD4", text="GO", name="btn")
    pan = s2.rect(0.8, 2.6, 3, 1.5, fill="#131D38", radius=0.2, text="Panel", name="panel")
    tr = s2.animate().trigger("btn")
    tr.click("panel", "spin", by=180, duration=300, label="tspin")
    s2.sfx("tspin", "pop", params={"freq": 500}, gain=0.6)
    s2.video(clip, 0.8, 4.3, 3.2, 1.8, autoplay=False, volume=0.0, name="clickvid")
    out = tmp_path / "media2.pptx"
    d.save(out)
    assert structural_check(out)["ok"], structural_check(out)["errors"]
    bp = json.loads((tmp_path / "media2.blueprint.json").read_text(encoding="utf-8"))
    p1, p2 = bp["slides"][0]["preview"], bp["slides"][1]["preview"]
    # linked SFX plays at recolor start (300 ms) + 50 ms delay
    sfx = [e for e in p1["media_events"] if e["event"] == "sfx"]
    assert len(sfx) == 1 and sfx[0]["start_ms"] == 350.0
    clicks1 = [e for e in p1["media_events"] if e["event"] == "click"]
    assert len(clicks1) == 1 and clicks1[0]["shape_name"] == "click_audio"
    # trigger effect is auto-run in the preview plan + linked pop SFX; click-to-play video auto-fires
    assert [e["target"] for e in p2["effects"]] == ["panel"]
    assert any(e["event"] == "sfx" and e["start_ms"] == 0.0 for e in p2["media_events"])
    assert any(e["event"] == "click" and e["kind"] == "video" for e in p2["media_events"])
    with zipfile.ZipFile(out) as z:
        x1 = z.read("ppt/slides/slide1.xml").decode()
        x2 = z.read("ppt/slides/slide2.xml").decode()
    assert "nodeType=\"withEffect\"" in x1 and 'cmd="playFrom(0.0)"' in x1
    assert "interactiveSeq" in x1 and "interactiveSeq" in x2
    assert "clickEffect" in x2 and "withEffect" in x2  # trigger + click video seqs


def test_sfx_unknown_label_raises(tmp_path):
    d = Deck("bad", theme=Theme.midnight())
    s = d.add_slide()
    s.text("x", 1, 1, 2, 1, size=20, name="x")
    tl = s.animate(auto=True)
    tl.click("x", "fade", duration=200, label="known")
    s.sfx("missing_label", "pop")
    with pytest.raises(ValueError, match="missing_label"):
        d.save(tmp_path / "bad.pptx")


def test_software_preview_renderer_and_no_com_flow(tmp_path, monkeypatch):
    from kinetideck import preview as pv
    from kinetideck.render import render_preview_software

    d = Deck("soft", theme=Theme.midnight())
    s = d.add_slide()
    s.text("Software preview", 0.8, 0.5, 10, 0.8, size=40, bold=True, font="Bahnschrift", name="title")
    card = s.rect(0.8, 1.8, 3.2, 1.6, fill="#131D38", line="#5EEAD4", radius=0.2, text="Card", size=26, name="card")
    btn = s.pill(5.0, 1.8, 2.0, 0.7, fill="#FBBF24", text="GO", size=18, name="btn")
    pan = s.rect(5.0, 2.8, 2.2, 1.4, fill="#131D38", radius=0.2, text="Panel", name="panel")
    tl = s.animate(auto=True)
    tl.click("title", "fade", duration=200, label="intro")
    tl.after_prev("card", "fill_color", to="#F472B6", duration=200, label="fill")
    s.sfx("intro", "chime", params={"freq": 880, "dur": 0.6}, gain=0.6)
    tr = tl.trigger("btn")
    tr.click("panel", "spin", by=180, duration=200, label="spin")
    s.transition("fade", duration_ms=150, advance_after=400)
    out = tmp_path / "soft.pptx"
    d.save(out)
    bp = json.loads((tmp_path / "soft.blueprint.json").read_text(encoding="utf-8"))
    plan = bp["slides"][0]["preview"]
    assert plan["slide_duration_ms"] == 1650.0   # main 400 + trigger gap 650 + spin 200 + hold 400
    res = render_preview_software(out, tmp_path / "soft.mp4", height=180, fps=10)
    assert res["ok"] and res["renderer"] == "software"
    info = pv.video_info(tmp_path / "soft.mp4")
    assert info["has_audio"] and abs(info["duration_s"] - plan["slide_duration_ms"] / 1000.0) < 0.15
    audio = pv.analyze_audio(tmp_path / "soft.mp4")
    assert audio and audio["active_windows"]
    # PowerPoint COM disabled behaves as unavailable but validation still passes
    monkeypatch.setenv("KD_DISABLE_COM", "1")
    val = pv.validate_pptx(out)
    assert val["ok"] and val["powerpoint"]["skipped"] and not val["powerpoint"]["available"]
    assert pv.doctor()["ok"]
    # auto renderer picks software when COM is not available
    res2 = pv.export_video(out, tmp_path / "soft_auto.mp4", height=180, fps=10)
    assert res2["renderer"] == "software"


def test_theme_and_colours():
    th = Theme.midnight()
    assert th.accent(0) == "#5EEAD4" and th.accent(5) == th.accent(0)
    p = Theme.paper()
    assert p.dark is False
