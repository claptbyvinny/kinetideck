"""Media helpers: video posters, audio patching, ffmpeg discovery."""
from __future__ import annotations

import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import zipfile
from typing import Iterable

from lxml import etree

A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"
P_NS = "http://schemas.openxmlformats.org/presentationml/2006/main"
R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PKG_REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
AUDIO_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/audio"


def ffmpeg_exe() -> str:
    """Path to the bundled ffmpeg binary (imageio-ffmpeg)."""
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def run_ffmpeg(args: list[str], timeout: int = 300) -> subprocess.CompletedProcess:
    cmd = [ffmpeg_exe(), "-hide_banner", "-loglevel", "error", "-y", *args]
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)


def _transparent_png() -> str:
    """1x1 transparent PNG used as the invisible poster for embedded audio."""
    d = _cache_dir()
    p = d / "transparent.png"
    if not p.exists():
        from PIL import Image
        Image.new("RGBA", (8, 8), (0, 0, 0, 0)).save(p)
    return str(p)


def _cache_dir() -> Path:
    d = Path(tempfile.gettempdir()) / "kinetideck_cache"
    d.mkdir(parents=True, exist_ok=True)
    return d


def extract_poster(video_path: str | os.PathLike, out_png: str | os.PathLike | None = None,
                   at: float = 0.0) -> str:
    """Extract one frame from a video as PNG (used as the video poster frame)."""
    video_path = Path(video_path)
    if out_png is None:
        out_png = _cache_dir() / f"{video_path.stem}_{int(at * 1000)}_poster.png"
    out_png = Path(out_png)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    r = run_ffmpeg(["-ss", f"{max(0.0, at):.3f}", "-i", str(video_path), "-frames:v", "1", str(out_png)])
    if r.returncode != 0 or not out_png.exists():
        raise RuntimeError(f"ffmpeg could not extract poster from {video_path}: {r.stderr[-400:]}")
    return str(out_png)


def media_duration_ms(path: str | os.PathLike) -> int:
    """Best-effort duration in milliseconds for audio/video files."""
    path = Path(path)
    if path.suffix.lower() == ".wav":
        try:
            import wave
            with wave.open(str(path), "rb") as w:
                return int(round(1000 * w.getnframes() / w.getframerate()))
        except Exception:
            pass
    r = subprocess.run([ffmpeg_exe(), "-hide_banner", "-i", str(path)], capture_output=True, text=True)
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", r.stderr)
    if not m:
        return 3000
    h, mi, s = int(m.group(1)), int(m.group(2)), float(m.group(3))
    return int(round((h * 3600 + mi * 60 + s) * 1000))


def patch_audio_in_pptx(pptx_path: str | os.PathLike, audio_shapes: Iterable[tuple[str, str]]) -> None:
    """Rewrite python-pptx ``video`` audio placeholders into native ``audio`` shapes.

    ``audio_shapes`` is an iterable of ``(slide_partname, shape_name)`` where
    slide_partname looks like ``"/ppt/slides/slide3.xml"``.  python-pptx's
    ``add_movie`` already embeds the file with the right content type and both
    media relationships; only two things differ from a PowerPoint-authored
    audio shape:

    * ``<a:videoFile>`` instead of ``<a:audioFile>`` inside the picture's nvPr
    * relationship type ``.../video`` instead of ``.../audio`` for that rId
    """
    patches = list(audio_shapes)
    if not patches:
        return
    pptx_path = Path(pptx_path)
    tmp_path = pptx_path.with_suffix(pptx_path.suffix + ".tmp")
    with zipfile.ZipFile(pptx_path, "r") as zin:
        names = zin.namelist()
        data = {n: zin.read(n) for n in names}
    for slide_part, shape_name in patches:
        sp = slide_part.lstrip("/")
        rels_name = str(Path(sp).parent / "_rels" / (Path(sp).name + ".rels")).replace("\\", "/")
        root = etree.fromstring(data[sp])
        rels_root = etree.fromstring(data[rels_name])
        changed = False
        for pic in root.iter(f"{{{P_NS}}}pic"):
            cnv = pic.find(f".//{{{P_NS}}}cNvPr")
            if cnv is None or cnv.get("name") != shape_name:
                continue
            video_el = pic.find(f".//{{{A_NS}}}videoFile")
            if video_el is None:
                continue
            rid = video_el.get(f"{{{R_NS}}}link")
            video_el.tag = f"{{{A_NS}}}audioFile"
            if rid:
                for rel in rels_root:
                    if rel.get("Id") == rid:
                        rel.set("Type", AUDIO_REL)
            changed = True
        if changed:
            data[sp] = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)
            data[rels_name] = etree.tostring(rels_root, xml_declaration=True, encoding="UTF-8", standalone=True)
    with zipfile.ZipFile(tmp_path, "w", zipfile.ZIP_DEFLATED) as zout:
        for n in names:
            zout.writestr(n, data[n])
    os.replace(tmp_path, pptx_path)


def copy_to_temp(path: str | os.PathLike, name: str | None = None) -> str:
    d = _cache_dir()
    dst = d / (name or Path(path).name)
    shutil.copyfile(path, dst)
    return str(dst)
