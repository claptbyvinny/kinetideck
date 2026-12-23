"""Frame-accurate motion graphics renderer (Pillow + NumPy -> ffmpeg).

Use this for effects PowerPoint cannot animate natively (particles, physics,
60 fps choreography, custom easing, morphing shapes).  Rendered MP4/GIF files
embed cleanly with ``slide.video(...)`` / ``slide.image(...)``.

The bundled ffmpeg comes from ``imageio-ffmpeg`` (no system install needed).
"""
from __future__ import annotations

import math
import os
import random
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Iterable, Sequence

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from .constants import hex_to_rgb, mix, rgba
from .media import ffmpeg_exe


# ---------------------------------------------------------------------------
# Easing language
# ---------------------------------------------------------------------------
def clamp(v: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return lo if v < lo else hi if v > hi else v


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def ease_linear(t: float) -> float:
    return t


def ease_in_cubic(t: float) -> float:
    return t * t * t


def ease_out_cubic(t: float) -> float:
    u = 1.0 - clamp(t)
    return 1.0 - u * u * u


def ease_in_out_cubic(t: float) -> float:
    t = clamp(t)
    return 4 * t * t * t if t < 0.5 else 1 - pow(-2 * t + 2, 3) / 2


def ease_out_quint(t: float) -> float:
    return 1.0 - pow(1.0 - clamp(t), 5)


def ease_out_back(t: float, s: float = 1.70158) -> float:
    t = clamp(t) - 1.0
    return 1.0 + (s + 1.0) * t * t * t + s * t * t


def ease_out_elastic(t: float) -> float:
    t = clamp(t)
    if t in (0.0, 1.0):
        return t
    c4 = (2 * math.pi) / 3
    return pow(2, -10 * t) * math.sin((t * 10 - 0.75) * c4) + 1.0


def ease_out_bounce(t: float) -> float:
    t = clamp(t)
    n1, d1 = 7.5625, 2.75
    if t < 1 / d1:
        return n1 * t * t
    if t < 2 / d1:
        t -= 1.5 / d1
        return n1 * t * t + 0.75
    if t < 2.5 / d1:
        t -= 2.25 / d1
        return n1 * t * t + 0.9375
    t -= 2.625 / d1
    return n1 * t * t + 0.984375


def ease_in_out_sine(t: float) -> float:
    return -(math.cos(math.pi * clamp(t)) - 1) / 2


def smoothstep(t: float) -> float:
    t = clamp(t)
    return t * t * (3 - 2 * t)


EASING: dict[str, Callable[[float], float]] = {
    "linear": ease_linear, "in": ease_in_cubic, "out": ease_out_cubic,
    "in_out": ease_in_out_cubic, "inout": ease_in_out_cubic, "out_quint": ease_out_quint,
    "back": ease_out_back, "elastic": ease_out_elastic, "bounce": ease_out_bounce,
    "sine": ease_in_out_sine, "smooth": smoothstep,
}


def remap(t: float, t0: float, t1: float, ease: str | Callable[[float], float] = "in_out") -> float:
    """Normalised progress of ``t`` within [t0, t1], eased and clamped to 0..1."""
    if t1 == t0:
        return 1.0 if t >= t1 else 0.0
    u = clamp((t - t0) / (t1 - t0))
    fn = EASING.get(ease, ease) if isinstance(ease, str) else ease
    return float(fn(u))


def keyframes(t: float, keys: Sequence[tuple[float, Any]], ease: str = "in_out") -> Any:
    """Interpolate scalar or tuple values through ``(time, value)`` keyframes."""
    if t <= keys[0][0]:
        return keys[0][1]
    if t >= keys[-1][0]:
        return keys[-1][1]
    for (t0, v0), (t1, v1) in zip(keys, keys[1:]):
        if t0 <= t <= t1:
            u = remap(t, t0, t1, ease)
            if isinstance(v0, (tuple, list)):
                return tuple(lerp(a, b, u) for a, b in zip(v0, v1))
            return lerp(float(v0), float(v1), u)
    return keys[-1][1]


# ---------------------------------------------------------------------------
# Particles
# ---------------------------------------------------------------------------
@dataclass
class Particle:
    x: float
    y: float
    vx: float
    vy: float
    age: float
    life: float
    size: float
    color: tuple[int, int, int]
    spin: float = 0.0
    angle: float = 0.0
    kind: str = "dot"   # dot | streak | ring


def burst(origin: tuple[float, float], count: int = 120, *, speed: tuple[float, float] = (80.0, 520.0),
          angle: tuple[float, float] = (0.0, 360.0), life: tuple[float, float] = (0.5, 1.6),
          size: tuple[float, float] = (2.0, 5.0), colors: Sequence[str] = ("#5EEAD4", "#FBBF24"),
          seed: int = 1, speed_bias: float = 1.4) -> list[Particle]:
    """Create a deterministic radial burst of particles (pixels/second units)."""
    rng = random.Random(seed)
    out: list[Particle] = []
    for _ in range(count):
        ang = math.radians(rng.uniform(*angle))
        sp = lerp(speed[0], speed[1], rng.random() ** speed_bias)
        col = hex_to_rgb(rng.choice(list(colors)))
        out.append(Particle(
            x=origin[0], y=origin[1], vx=math.cos(ang) * sp, vy=math.sin(ang) * sp,
            age=0.0, life=rng.uniform(*life), size=rng.uniform(*size), color=col,
            spin=rng.uniform(-260, 260), angle=ang, kind="dot" if rng.random() < 0.8 else "streak",
        ))
    return out


def advance(particles: list[Particle], dt: float, *, gravity: float = 160.0, drag: float = 0.7) -> list[Particle]:
    """Advance particle simulation by ``dt`` seconds; returns particles still alive."""
    alive: list[Particle] = []
    damp = math.exp(-drag * dt)
    for p in particles:
        p.age += dt
        if p.age >= p.life:
            continue
        p.vx *= damp
        p.vy = p.vy * damp + gravity * dt
        p.x += p.vx * dt
        p.y += p.vy * dt
        p.angle += p.spin * dt
        alive.append(p)
    return alive


def draw_particles(img: Image.Image, particles: Iterable[Particle], *, glow: bool = True) -> None:
    """Draw particles with additive-ish glow onto an RGBA/RGB image."""
    W, H = img.size
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)
    for p in particles:
        k = 1.0 - p.age / p.life
        a = int(255 * clamp(k ** 0.55))
        r, g, b = p.color
        if p.kind == "streak":
            dx = math.cos(math.radians(p.angle)) * max(6.0, p.size * 3)
            dy = math.sin(math.radians(p.angle)) * max(6.0, p.size * 3)
            d.line([(p.x - dx, p.y - dy), (p.x, p.y)], fill=(r, g, b, a), width=max(1, int(p.size * 0.6)))
        else:
            s = p.size * (0.45 + 0.55 * k)
            d.ellipse([p.x - s, p.y - s, p.x + s, p.y + s], fill=(r, g, b, a))
    if glow:
        halos = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        hd = ImageDraw.Draw(halos)
        for p in particles:
            k = 1.0 - p.age / p.life
            if p.kind == "dot":
                a = int(90 * clamp(k))
                r, g, b = p.color
                s = p.size * 3.2
                hd.ellipse([p.x - s, p.y - s, p.x + s, p.y + s], fill=(r, g, b, a))
        halos = halos.filter(ImageFilter.GaussianBlur(7))
        overlay = Image.alpha_composite(halos, overlay)
    img.alpha_composite(overlay) if img.mode == "RGBA" else img.paste(Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB"))


# ---------------------------------------------------------------------------
# Frame -> video/gif encoding
# ---------------------------------------------------------------------------
def _to_rgb_bytes(frame: Image.Image | np.ndarray, size: tuple[int, int]) -> bytes:
    if isinstance(frame, np.ndarray):
        arr = frame
        if arr.dtype != np.uint8:
            arr = np.clip(arr, 0, 255).astype(np.uint8)
        if arr.shape[2] == 4:
            frame = Image.fromarray(arr, "RGBA").convert("RGB")
        else:
            frame = Image.fromarray(arr, "RGB")
    if not isinstance(frame, Image.Image):
        raise TypeError("draw_frame(t) must return a PIL.Image or HxWx3 uint8 numpy array")
    if frame.mode != "RGB":
        if frame.mode == "RGBA":
            bg = Image.new("RGB", frame.size, (0, 0, 0))
            bg.paste(frame, mask=frame.split()[3])
            frame = bg
        else:
            frame = frame.convert("RGB")
    if frame.size != size:
        frame = frame.resize(size, Image.LANCZOS)
    return frame.tobytes()


def render_video(out_path: str | os.PathLike, draw_frame: Callable[[float], Image.Image | np.ndarray],
                 duration: float, *, size: tuple[int, int] = (1280, 720), fps: int = 60,
                 gif: bool = False, crf: int = 18, preset: str = "medium", gif_fps: int | None = None,
                 loop: int = 0, quiet: bool = True) -> str:
    """Render ``draw_frame(t)`` frames to MP4 (H.264) or GIF.

    ``draw_frame`` receives seconds (float) and returns an RGB PIL image or
    numpy array of ``size``.  GIF export defaults to 15 fps unless ``gif_fps``.
    """
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    w, h = size
    frame_fps = fps
    if gif:
        frame_fps = int(gif_fps or min(fps, 15))
    n_frames = max(1, int(round(duration * frame_fps)))
    cmd = [ffmpeg_exe(), "-y", "-hide_banner", "-loglevel", "error",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", str(frame_fps), "-i", "-"]
    if gif:
        vf = (f"split[s0][s1];[s0]palettegen=max_colors=256:stats_mode=diff[p];"
              f"[s1][p]paletteuse=dither=bayer:bayer_scale=4")
        cmd += ["-vf", vf, "-loop", str(loop), str(out_path)]
    else:
        cmd += ["-an", "-c:v", "libx264", "-preset", preset, "-crf", str(crf),
                "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out_path)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    assert proc.stdin is not None
    try:
        for i in range(n_frames):
            t = i / frame_fps
            frame = draw_frame(t)
            proc.stdin.write(_to_rgb_bytes(frame, (w, h)))
        proc.stdin.close()
    except BrokenPipeError:
        pass
    err = proc.stderr.read().decode("utf-8", "replace") if proc.stderr else ""
    code = proc.wait()
    if code != 0:
        raise RuntimeError(f"ffmpeg failed ({code}): {err[-800:]}")
    return str(out_path)


def render_gif(out_path: str | os.PathLike, draw_frame: Callable[[float], Any], duration: float,
               **kw: Any) -> str:
    kw.setdefault("size", (720, 405))
    kw.setdefault("fps", 15)
    return render_video(out_path, draw_frame, duration, gif=True, **kw)


# ---------------------------------------------------------------------------
# Graphics helpers
# ---------------------------------------------------------------------------
def gradient_array(size: tuple[int, int], colors: Sequence[str], angle: float = 135.0) -> np.ndarray:
    """Linear gradient HxWx3 uint8; angle in degrees (0=left->right, 90=top->bottom)."""
    w, h = size
    xs, ys = np.meshgrid(np.linspace(0, 1, w), np.linspace(0, 1, h))
    rad = math.radians(angle)
    proj = xs * math.cos(rad) + ys * math.sin(rad)
    proj = (proj - proj.min()) / max(1e-9, (proj.max() - proj.min()))
    rgb = [np.array(hex_to_rgb(c), dtype=np.float64) for c in colors]
    n = len(rgb) - 1
    pos = proj * n
    idx = np.clip(np.floor(pos).astype(int), 0, n - 1) if n > 0 else np.zeros_like(pos, dtype=int)
    frac = (pos - idx)[..., None]
    arr = np.zeros((h, w, 3), dtype=np.float64)
    for i in range(n):
        m = idx == i
        arr[m] = rgb[i][None, :] * (1 - frac[m]) + rgb[i + 1][None, :] * frac[m]
    if n == 0:
        arr[:] = rgb[0]
    return np.clip(arr, 0, 255).astype(np.uint8)


def radial_glow(img: Image.Image, center: tuple[float, float], radius: float, color: str,
                alpha: float = 0.5) -> None:
    """Composite a soft radial glow blob onto an RGB image (in place)."""
    W, H = img.size
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    r, g, b = hex_to_rgb(color)
    d = ImageDraw.Draw(overlay)
    cx, cy = center
    d.ellipse([cx - radius, cy - radius, cx + radius, cy + radius], fill=(r, g, b, int(255 * alpha)))
    overlay = overlay.filter(ImageFilter.GaussianBlur(radius * 0.45))
    img.paste(Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB"))


def load_font(size: int, bold: bool = True, display: bool = True) -> ImageFont.ImageFont:
    """Load a clean Windows system font, falling back to Pillow's default."""
    candidates = []
    if display:
        candidates += ["bahnschrift.ttf", "segoeuib.ttf" if bold else "segoeui.ttf", "arialbd.ttf" if bold else "arial.ttf"]
    else:
        candidates += ["segoeui.ttf", "arial.ttf"]
    for name in candidates:
        for base in (Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts", Path("/usr/share/fonts/truetype"), Path("/Library/Fonts")):
            p = base / name
            if p.exists():
                try:
                    return ImageFont.truetype(str(p), size)
                except Exception:
                    pass
    return ImageFont.load_default()


# ---------------------------------------------------------------------------
# Turnkey motion graphic for embedding in slides
# ---------------------------------------------------------------------------
def render_motion_graphic(out_path: str | os.PathLike, *, title: str = "MOTION",
                          subtitle: str = "frame-accurate · 60 fps", accent: str = "#5EEAD4",
                          accent2: str = "#F472B6", bg: str = "#070B18", bg2: str = "#111B36",
                          duration: float = 4.2, size: tuple[int, int] = (1280, 720), fps: int = 60,
                          gif: bool = False, seed: int = 7) -> str:
    """Render a polished particle-burst title motion graphic (MP4/GIF).

    Timeline inside the graphic:
      0.0-0.9s  glowing orb breathes in + orbiting dots converge
      0.35-1.1s title letters rise with per-letter stagger
      0.85s     ring particles burst outward with gravity and glow
      1.1-1.5s  accent underline wipes across + subtitle fades in
      1.5-4.2s  particles settle, orb slowly rotates, gentle float
    """
    W, H = size
    scale = W / 1280.0
    bg_arr = gradient_array((W, H), [bg, mix(bg, bg2, 0.65), bg2], angle=125.0)
    # vignette
    yy, xx = np.mgrid[0:H, 0:W]
    nx = (xx - W / 2) / (W / 2)
    ny = (yy - H / 2) / (H / 2)
    vig = np.clip(1.15 - 0.38 * (nx * nx + ny * ny), 0.0, 1.2)[..., None]
    base_arr = np.clip(bg_arr.astype(np.float64) * vig, 0, 255).astype(np.uint8)
    base = Image.fromarray(base_arr, "RGB")

    title_font = load_font(int(132 * scale), bold=True, display=True)
    sub_font = load_font(int(30 * scale), bold=False, display=False)
    cx, cy = W * 0.5, H * 0.46

    # precompute letter positions centered
    tmp = ImageDraw.Draw(Image.new("RGB", (W, H)))
    letter_widths = [tmp.textlength(ch, font=title_font) for ch in title]
    tracking = 4 * scale
    total_w = sum(letter_widths) + tracking * max(0, len(title) - 1)
    letter_x = []
    x = cx - total_w / 2
    for wd in letter_widths:
        letter_x.append(x)
        x += wd + tracking

    orbit_particles = []
    rng = random.Random(seed)
    for i in range(46):
        ang = rng.uniform(0, 2 * math.pi)
        rad = rng.uniform(70, 110) * scale
        orbit_particles.append((ang, rad, rng.uniform(1.2, 3.2) * scale, rng.choice([accent, accent2, "#FBBF24", "#818CF8"])))

    burst_particles = burst((cx, cy), count=170, speed=(120 * scale, 620 * scale),
                            life=(0.6, 2.1), size=(2.0 * scale, 5.5 * scale),
                            colors=(accent, accent2, "#FBBF24", "#818CF8", "#FFFFFF"), seed=seed)
    burst_particles2 = burst((cx, cy), count=70, speed=(40 * scale, 260 * scale),
                             life=(1.0, 2.8), size=(1.5 * scale, 3.5 * scale),
                             colors=(accent, "#FFFFFF"), seed=seed + 3)
    sim: list[Particle] = []
    sim2: list[Particle] = []
    burst_time = 0.85
    last_t = 0.0

    def draw(t: float) -> Image.Image:
        nonlocal sim, sim2, last_t
        dt = max(0.0, t - last_t)
        last_t = t
        img = base.copy().convert("RGBA")

        # delay: accumulate particles once burst starts
        if t >= burst_time and not sim and not sim2:
            sim = [Particle(**p.__dict__) for p in burst_particles]
            sim2 = [Particle(**p.__dict__) for p in burst_particles2]
        if sim or sim2:
            step = min(dt, 1 / 30)
            if step > 0:
                sim = advance(sim, step, gravity=110 * scale, drag=0.55)
                sim2 = advance(sim2, step, gravity=40 * scale, drag=0.85)

        # breathing glow behind orb
        intro = remap(t, 0.0, 0.7, "out")
        breathe = 0.85 + 0.15 * math.sin(t * 3.2)
        glow_r = (120 + 60 * intro) * scale * breathe
        radial_glow_rgba = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        gd = ImageDraw.Draw(radial_glow_rgba)
        r1, g1, b1 = hex_to_rgb(accent2)
        gd.ellipse([cx - glow_r * 1.8, cy - glow_r * 1.8, cx + glow_r * 1.8, cy + glow_r * 1.8],
                   fill=(r1, g1, b1, int(70 * intro)))
        r2, g2, b2 = hex_to_rgb(accent)
        gd.ellipse([cx - glow_r, cy - glow_r, cx + glow_r, cy + glow_r], fill=(r2, g2, b2, int(95 * intro)))
        radial_glow_rgba = radial_glow_rgba.filter(ImageFilter.GaussianBlur(34 * scale))
        img = Image.alpha_composite(img, radial_glow_rgba)
        d = ImageDraw.Draw(img)

        # orbit dots converge toward ring
        spin = t * 0.55
        for ang, rad, sz, col in orbit_particles:
            rr = lerp(rad * 2.6, rad, remap(t, 0.0, 1.05, "out"))
            a = ang + spin * (1 + rad / (140 * scale))
            x0, y0 = cx + math.cos(a) * rr, cy + math.sin(a) * rr * 0.85
            alpha = int(235 * remap(t, 0.05, 0.55, "out"))
            r, g, b = hex_to_rgb(col)
            d.ellipse([x0 - sz, y0 - sz, x0 + sz, y0 + sz], fill=(r, g, b, alpha))

        # core orb pulse
        orb_k = remap(t, 0.0, 1.1, "out") * (1.0 - 0.35 * remap(t, burst_time, burst_time + 0.25, "out"))
        orb_r = 46 * scale * orb_k * (0.94 + 0.06 * math.sin(t * 5.0))
        if orb_r > 0.5:
            orb = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            od = ImageDraw.Draw(orb)
            od.ellipse([cx - orb_r, cy - orb_r, cx + orb_r, cy + orb_r], fill=(*hex_to_rgb(accent), 235))
            inner = orb_r * 0.58
            od.ellipse([cx - inner, cy - inner, cx + inner, cy + inner], fill=(255, 255, 255, 210))
            img = Image.alpha_composite(img, orb)
            d = ImageDraw.Draw(img)

        # particles
        if sim or sim2:
            draw_particles(img, sim + sim2, glow=True)
            d = ImageDraw.Draw(img)

        # title letters rise in with stagger
        for i, ch in enumerate(title):
            if ch == " ":
                continue
            t0 = 0.36 + i * 0.045
            u = remap(t, t0, t0 + 0.55, "back")
            if t < t0:
                continue
            alpha = int(255 * remap(t, t0, t0 + 0.32, "out"))
            dy = (1 - u) * 70 * scale
            col = (245, 248, 255, alpha)
            d.text((letter_x[i], cy + 62 * scale + dy), ch, font=title_font, fill=col)

        # accent underline wipe
        u = remap(t, 1.0, 1.5, "out")
        if u > 0:
            lw = 330 * scale * u
            yline = H * 0.70
            d.rounded_rectangle([cx - lw / 2, yline, cx + lw / 2, yline + 6 * scale], radius=3 * scale,
                                fill=(*hex_to_rgb(accent), 255))
            # trailing spark
            sx = cx - 165 * scale + 330 * scale * u
            d.ellipse([sx - 7 * scale, yline - 4 * scale, sx + 7 * scale, yline + 10 * scale],
                      fill=(*hex_to_rgb(accent2), 230))

        # subtitle
        u = remap(t, 1.15, 1.7, "out")
        if u > 0:
            st = subtitle
            tw = d.textlength(st, font=sub_font)
            alpha = int(220 * u)
            d.text((cx - tw / 2, H * 0.735 + (1 - u) * 18 * scale), st, font=sub_font, fill=(196, 208, 232, alpha))

        # progress line at bottom
        u = remap(t, 0.15, duration - 0.15, "linear")
        d.rounded_rectangle([W * 0.5 - 170 * scale, H - 34 * scale, W * 0.5 + 170 * scale, H - 31 * scale],
                            radius=2, fill=(255, 255, 255, 28))
        d.rounded_rectangle([W * 0.5 - 170 * scale, H - 34 * scale, W * 0.5 - 170 * scale + 340 * scale * u, H - 31 * scale],
                            radius=2, fill=(*hex_to_rgb(accent), 220))
        # fade to background at very end for clean loop feel
        if t > duration - 0.35:
            k = int(255 * remap(t, duration - 0.35, duration, "in"))
            veil = Image.new("RGBA", (W, H), (*hex_to_rgb(bg), k))
            img = Image.alpha_composite(img, veil)
        return img.convert("RGB")

    return render_video(out_path, draw, duration, size=size, fps=fps, gif=gif,
                        crf=17, preset="medium")
