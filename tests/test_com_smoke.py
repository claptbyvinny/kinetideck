"""Optional COM smoke tests (real PowerPoint). Enable with KD_COM_TESTS=1."""
from __future__ import annotations

import os
import sys

import pytest

from kinetideck import Deck, Theme

pytestmark = pytest.mark.skipif(
    os.environ.get("KD_COM_TESTS") != "1" or sys.platform != "win32",
    reason="Set KD_COM_TESTS=1 on a Windows machine with PowerPoint installed",
)


def test_build_validate_export_preview(tmp_path):
    from kinetideck.preview import export_video, validate_pptx

    d = Deck("COM smoke", theme=Theme.midnight())
    s = d.add_slide(transition="fade", transition_ms=300, advance_after_ms=500)
    s.text("Hello", 0.8, 0.8, 5, 1, size=44, bold=True, name="title")
    s.ellipse(3, 3, 1, 1, fill=Theme.midnight().accent(0), name="orb")
    tl = s.animate(auto=True)
    tl.click("title", "fade", duration=500, label="title")
    tl.after_prev("orb", "grow", scale=140, duration=400, label="orb")
    out = tmp_path / "smoke.pptx"
    d.save(out)

    val = validate_pptx(out)
    assert val["ok"], val["errors"]
    assert val["powerpoint"]["ok"]
    assert val["powerpoint"]["slides"][0]["main_effects"] == 2

    mp4 = tmp_path / "smoke.mp4"
    res = export_video(out, mp4, height=360, fps=15)
    assert res["ok"] and mp4.exists() and mp4.stat().st_size > 1000
