"""Procedural sound design + timeline-accurate audio mixing.

Everything is synthesized with NumPy (no sample assets or downloads).
Use :func:`make_soundtrack` to render a slide-sized WAV from cue points in
milliseconds, then embed it with ``slide.audio(wav, start_ms=0)`` on an
auto-running slide.

Example
-------
>>> cues = [SoundCue("whoosh", 0), SoundCue("chime", 600, gain=0.8)]
>>> make_soundtrack("out/intro.wav", cues, total_ms=3500)
"""
from __future__ import annotations

from dataclasses import dataclass, field
import math
import os
import wave
from pathlib import Path
from typing import Any, Callable, Iterable

import numpy as np

SR = 44100


# ---------------------------------------------------------------------------
# WAV I/O
# ---------------------------------------------------------------------------
def write_wav(path: str | os.PathLike, samples: np.ndarray, sr: int = SR) -> str:
    """Write float samples (mono ``(n,)`` or stereo ``(n,2)`` in -1..1) to 16-bit PCM WAV."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    a = np.asarray(samples, dtype=np.float64)
    if a.ndim == 1:
        a = a[:, None]
    if a.shape[1] == 1:
        stereo = np.repeat(a, 2, axis=1)
    elif a.shape[1] == 2:
        stereo = a
    else:
        raise ValueError("samples must be mono or stereo")
    pcm = (np.clip(stereo, -1.0, 1.0) * 32767.0).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(int(sr))
        w.writeframes(pcm.tobytes())
    return str(path)


# ---------------------------------------------------------------------------
# Basic DSP helpers
# ---------------------------------------------------------------------------
def t_axis(dur: float, sr: int = SR) -> np.ndarray:
    return np.arange(int(round(dur * sr))) / sr


def fade_edges(x: np.ndarray, sr: int = SR, fade_in_ms: float = 4.0, fade_out_ms: float = 20.0) -> np.ndarray:
    a = np.asarray(x, dtype=np.float64).copy()
    n = a.shape[0]
    ni = min(n, int(sr * fade_in_ms / 1000))
    no = min(n, int(sr * fade_out_ms / 1000))
    if ni > 1:
        ramp = np.linspace(0, 1, ni)
        a[:ni] *= ramp if a.ndim == 1 else ramp[:, None]
    if no > 1:
        ramp = np.linspace(1, 0, no)
        a[-no:] *= ramp if a.ndim == 1 else ramp[:, None]
    return a


def _tone_env(n: int, attack_ms: float, decay_ms: float, sr: int = SR) -> np.ndarray:
    t = np.arange(n) / sr
    att = np.clip(t / max(attack_ms / 1000, 1e-5), 0, 1)
    dec = np.exp(-np.maximum(0, t - attack_ms / 1000) / max(decay_ms / 1000, 1e-5))
    return att * dec


def _smooth_noise(n: int, seed: int = 0, smooth: int = 1) -> np.ndarray:
    rng = np.random.default_rng(seed)
    x = rng.standard_normal(n)
    if smooth > 1:
        kernel = np.hanning(smooth)
        kernel /= kernel.sum()
        x = np.convolve(x, kernel, mode="same")
        x /= max(1e-9, np.max(np.abs(x)))
    return x


def _pan(mono: np.ndarray, pan: float = 0.0) -> np.ndarray:
    """Constant-power pan: pan -1..1 (left..right) -> stereo (n,2)."""
    pan = max(-1.0, min(1.0, float(pan)))
    ang = (pan + 1) * math.pi / 4
    return np.stack([mono * math.cos(ang), mono * math.sin(ang)], axis=1)


# ---------------------------------------------------------------------------
# Sound generators (all take keyword options and return stereo float arrays)
# ---------------------------------------------------------------------------
def _sine(freq: float, dur: float, amp: float = 0.4, decay: float | None = None) -> np.ndarray:
    t = t_axis(dur)
    x = np.sin(2 * math.pi * freq * t) * amp
    if decay:
        x *= np.exp(-t / decay)
    return x


def chime(freq: float = 880.0, dur: float = 1.4, bright: float = 1.0, **_: Any) -> np.ndarray:
    """Bell/chime with inharmonic partials."""
    t = t_axis(dur)
    partials = [(1.0, 1.0, 1.2), (2.0, 0.45 * bright, 0.7), (2.76, 0.28 * bright, 0.45),
                (5.4, 0.16 * bright, 0.22), (8.93, 0.08 * bright, 0.12)]
    x = np.zeros_like(t)
    for mult, a, d in partials:
        x += a * np.sin(2 * math.pi * freq * mult * t) * np.exp(-t / (d * dur * 0.55))
    x *= np.clip(t / 0.004, 0, 1) * 0.42
    return _pan(x, 0.0)


def sparkle(dur: float = 0.9, seed: int = 7, notes: int = 12, **_: Any) -> np.ndarray:
    """Ascending shimmer of tiny bells."""
    rng = np.random.default_rng(seed)
    n = int(dur * SR)
    out = np.zeros((n, 2))
    scale = [1046.5, 1174.7, 1318.5, 1396.9, 1568.0, 1760.0, 2093.0, 2349.3]
    for i in range(notes):
        f = scale[int(rng.integers(0, len(scale)))] * (1 + 0.002 * rng.standard_normal())
        start = int((i / notes) * dur * 0.7 * SR)
        length = int(min(dur - start / SR, 0.45) * SR)
        if length <= 0:
            continue
        tt = np.arange(length) / SR
        part = np.sin(2 * math.pi * f * tt) * np.exp(-tt / 0.11) * 0.12
        part += np.sin(2 * math.pi * f * 2.01 * tt) * np.exp(-tt / 0.05) * 0.05
        part *= np.clip(tt / 0.002, 0, 1)
        p = float(rng.uniform(-0.7, 0.7))
        ang = (p + 1) * math.pi / 4
        out[start:start + length, 0] += part * math.cos(ang)
        out[start:start + length, 1] += part * math.sin(ang)
    return out


def pop(freq: float = 320.0, dur: float = 0.16, **_: Any) -> np.ndarray:
    """Bubbly pop: fast downward pitch sweep."""
    t = t_axis(dur)
    f = freq * (1.0 + 1.8 * np.exp(-t / 0.035))
    phase = 2 * math.pi * np.cumsum(f) / SR
    x = np.sin(phase) * np.exp(-t / (dur * 0.28)) * 0.55
    x += np.sin(2 * math.pi * 2400 * t) * np.exp(-t / 0.006) * 0.12
    return _pan(fade_edges(x), 0.0)


def click(freq: float = 1500.0, dur: float = 0.07, **_: Any) -> np.ndarray:
    t = t_axis(dur)
    x = np.sin(2 * math.pi * freq * t) * np.exp(-t / 0.012) * 0.4
    x += _smooth_noise(len(t), 3) * np.exp(-t / 0.004) * 0.15
    return _pan(fade_edges(x), 0.0)


def whoosh(dur: float = 0.5, f0: float = 350.0, f1: float = 2800.0, seed: int = 2, **_: Any) -> np.ndarray:
    """Airy rising sweep with a shaped noise wash."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    env = np.sin(np.clip(t / dur, 0, 1) * math.pi) ** 1.6
    sweep = np.sin(2 * math.pi * (f0 * t + (f1 - f0) * t * t / (2 * dur))) * 0.16
    noise = _smooth_noise(n, seed, smooth=9) * 0.5
    # crude band emphasis by mixing delayed copies
    noise2 = _smooth_noise(n, seed + 1, smooth=3) * 0.25
    x = (sweep + noise * 0.45 + noise2 * 0.2) * env * 0.75
    # subtle stereo motion
    pan = np.linspace(-0.35, 0.35, n)
    ang = (pan + 1) * math.pi / 4
    out = np.stack([x * np.cos(ang), x * np.sin(ang)], axis=1)
    return fade_edges(out, fade_in_ms=20, fade_out_ms=40)


def riser(dur: float = 1.2, f0: float = 180.0, f1: float = 1400.0, **_: Any) -> np.ndarray:
    """Tension riser: rising tone + noise crescendo."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    u = t / dur
    freq = f0 * (f1 / f0) ** (u ** 1.6)
    phase = 2 * math.pi * np.cumsum(freq) / SR
    tone = (np.sin(phase) + 0.4 * np.sin(2 * phase) + 0.2 * np.sin(3 * phase)) * 0.16
    noise = _smooth_noise(n, 11, smooth=7) * 0.3 * (u ** 2.2)
    x = (tone * (u ** 1.5) + noise) * (u ** 1.3)
    return _pan(fade_edges(x, fade_out_ms=8), 0.0)


def thud(dur: float = 0.32, freq: float = 85.0, **_: Any) -> np.ndarray:
    """Low impact / bass thump."""
    t = t_axis(dur)
    f = freq * (0.55 + 0.45 * np.exp(-t / 0.05))
    phase = 2 * math.pi * np.cumsum(f) / SR
    x = np.sin(phase) * np.exp(-t / 0.09) * 0.65
    x += _smooth_noise(len(t), 5) * np.exp(-t / 0.015) * 0.12
    return _pan(fade_edges(x), 0.0)


def impact(dur: float = 0.6, **_: Any) -> np.ndarray:
    t = t_axis(dur)
    x = np.zeros_like(t)
    for delay, a in ((0.0, 1.0), (0.075, 0.45)):
        n0 = int(delay * SR)
        seg = thud(dur - delay, 75.0)[:, 0] * a
        x[n0:n0 + len(seg)] += seg
    x += _smooth_noise(len(t), 8) * np.exp(-t / 0.08) * 0.18
    return _pan(fade_edges(x), 0.0)


def bass_drop(dur: float = 1.0, f0: float = 220.0, f1: float = 42.0, **_: Any) -> np.ndarray:
    t = t_axis(dur)
    u = t / dur
    freq = f0 * (f1 / f0) ** (u ** 0.7)
    phase = 2 * math.pi * np.cumsum(freq) / SR
    x = np.sin(phase) * (1 - 0.6 * u) * 0.55
    x += np.sin(2 * phase) * 0.12 * (1 - u)
    x *= np.clip(t / 0.01, 0, 1) * np.clip((dur - t) / 0.08, 0, 1)
    return _pan(x, 0.0)


def swish(dur: float = 0.22, **_: Any) -> np.ndarray:
    """Quick percussive swish for small moves / card flips."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    env = np.exp(-((t - dur * 0.35) ** 2) / (2 * (dur * 0.16) ** 2))
    x = _smooth_noise(n, 21, smooth=5) * env * 0.5
    sweep = np.sin(2 * math.pi * (900 * t + 4000 * t * t / dur)) * env * 0.08
    return _pan(fade_edges(x + sweep, fade_out_ms=10), 0.0)


def ping(freq: float = 1320.0, dur: float = 0.5, **_: Any) -> np.ndarray:
    t = t_axis(dur)
    x = (np.sin(2 * math.pi * freq * t) + 0.3 * np.sin(2 * math.pi * freq * 2 * t)) * np.exp(-t / 0.11) * 0.35
    x *= np.clip(t / 0.003, 0, 1)
    return _pan(fade_edges(x), 0.0)


def pad(root: float = 110.0, dur: float = 3.0, chord: tuple[float, ...] = (1.0, 1.5, 2.0, 2.5), **_: Any) -> np.ndarray:
    """Soft ambient pad chord (good as a music bed under auto animations)."""
    t = t_axis(dur)
    x = np.zeros_like(t)
    for i, m in enumerate(chord):
        f = root * m
        det = 1 + 0.004 * (i - 1.5)
        x += np.sin(2 * math.pi * f * t) * 0.11 + np.sin(2 * math.pi * f * det * t + i) * 0.08
        x += np.sin(2 * math.pi * 2 * f * t) * 0.025
    lfo = 0.75 + 0.25 * np.sin(2 * math.pi * 0.18 * t)
    env = np.sin(np.clip(t / dur, 0, 1) * math.pi) ** 0.6
    x = x * lfo * env * 0.35
    # gentle stereo width
    left = x + 0.05 * np.sin(2 * math.pi * root * 0.5 * t) * env
    right = x - 0.05 * np.sin(2 * math.pi * root * 0.5 * t) * env
    return np.stack([left, right], axis=1)


def arp(notes: Iterable[float] = (220.0, 277.18, 329.63, 440.0), step_ms: float = 160.0,
        note_ms: float = 220.0, **_: Any) -> np.ndarray:
    """Sequence of soft plucked tones (simple melodic bed)."""
    notes = list(notes)
    dur = ((len(notes) - 1) * step_ms + note_ms) / 1000.0
    n = int(dur * SR)
    out = np.zeros((n + SR // 4, 2))
    for i, f in enumerate(notes):
        t = t_axis(note_ms / 1000.0)
        x = (np.sin(2 * math.pi * f * t) + 0.35 * np.sin(4 * math.pi * f * t) + 0.12 * np.sin(6 * math.pi * f * t))
        x *= np.exp(-t / (note_ms / 1000.0 * 0.35)) * np.clip(t / 0.006, 0, 1) * 0.28
        start = int(i * step_ms / 1000.0 * SR)
        p = -0.2 if i % 2 == 0 else 0.2
        ang = (p + 1) * math.pi / 4
        out[start:start + len(x), 0] += x * math.cos(ang)
        out[start:start + len(x), 1] += x * math.sin(ang)
    return fade_edges(out, fade_out_ms=30)


SOUNDS: dict[str, Callable[..., np.ndarray]] = {
    "chime": chime, "sparkle": sparkle, "pop": pop, "click": click, "whoosh": whoosh,
    "riser": riser, "thud": thud, "impact": impact, "bass_drop": bass_drop, "swish": swish,
    "ping": ping, "pad": pad, "arp": arp,
}


def create_sound(name: str, **params: Any) -> np.ndarray:
    """Create a named sound (see :data:`SOUNDS`)."""
    if name not in SOUNDS:
        raise KeyError(f"Unknown sound {name!r}; available: {sorted(SOUNDS)}")
    return SOUNDS[name](**params)


# ---------------------------------------------------------------------------
# Cue mixing
# ---------------------------------------------------------------------------
@dataclass
class SoundCue:
    """A sound placed at ``at_ms`` on a slide's auto timeline."""

    sound: str
    at_ms: float
    gain: float = 1.0
    pan: float = 0.0
    params: dict[str, Any] = field(default_factory=dict)

    def at(self, ms: float) -> "SoundCue":
        c = SoundCue(self.sound, ms, self.gain, self.pan, dict(self.params))
        return c


def mix_cues(cues: Iterable[SoundCue | dict[str, Any]], total_ms: float, *,
             sr: int = SR, gain: float = 1.0, tail_ms: float = 300.0,
             normalize: bool = True) -> np.ndarray:
    """Mix cues into a stereo buffer spanning ``total_ms`` (+ tail)."""
    total_n = int(round((total_ms + tail_ms) / 1000.0 * sr))
    buf = np.zeros((max(1, total_n), 2))
    for cue in cues:
        if isinstance(cue, dict):
            cue = SoundCue(**cue)
        sig = create_sound(cue.sound, **cue.params)
        if sig.ndim == 1:
            sig = _pan(sig, cue.pan)
        elif cue.pan:
            ang = (max(-1.0, min(1.0, cue.pan)) + 1) * math.pi / 4
            mono = sig.mean(axis=1)
            sig = np.stack([mono * math.cos(ang), mono * math.sin(ang)], axis=1)
        start = int(round(cue.at_ms / 1000.0 * sr))
        if start < 0:
            # trim the portion before t=0 rather than shifting the buffer
            sig = sig[-start:]
            start = 0
        if start >= total_n or len(sig) == 0:
            continue
        end = min(total_n, start + len(sig))
        if end <= start:
            continue
        buf[start:end] += sig[:end - start] * cue.gain * gain
    peak = float(np.max(np.abs(buf))) if buf.size else 0.0
    if normalize and peak > 0.01:
        target = 10 ** (-1.5 / 20)  # -1.5 dBFS
        if peak > target:
            buf *= target / peak
    return buf.astype(np.float32)


def make_soundtrack(path: str | os.PathLike, cues: Iterable[SoundCue | dict[str, Any]],
                    total_ms: float, *, sr: int = SR, gain: float = 1.0,
                    tail_ms: float = 300.0, normalize: bool = True) -> str:
    """Synthesize a mixed soundtrack WAV for a slide timeline."""
    buf = mix_cues(cues, total_ms, sr=sr, gain=gain, tail_ms=tail_ms, normalize=normalize)
    return write_wav(path, buf, sr=sr)


def describe_sounds() -> list[tuple[str, str]]:
    """(name, short description) for docs/CLI."""
    return [
        ("chime", "bell / success chime"),
        ("sparkle", "ascending shimmer of tiny bells"),
        ("pop", "bubbly pop for small entrances"),
        ("click", "short UI click"),
        ("whoosh", "air whoosh sweep for moves/wipes"),
        ("riser", "tension riser before a reveal"),
        ("thud", "low thump for landings"),
        ("impact", "double-hit impact for big reveals"),
        ("bass_drop", "descending bass drop"),
        ("swish", "quick swish for cards/flips"),
        ("ping", "clean notification ping"),
        ("pad", "ambient pad chord (music bed)"),
        ("arp", "plucked arpeggio (music bed)"),
    ]
