"""Procedural background music (BGM) bed generator.

Synthesizes gentle, copyright-free looping ambient / upbeat synth beds locally
with NumPy + soundfile so storyboards can use ``audio.bgm: "auto:warm"`` or
``"auto:upbeat"`` without supplying an external MP3 file.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

import numpy as np
import soundfile as sf

BGM_SAMPLE_RATE = 48000
SUPPORTED_BGM_PRESETS: tuple[str, ...] = ("warm", "upbeat", "calm")


def _chord_pad(freqs: tuple[float, ...], dur: float, sr: int = BGM_SAMPLE_RATE) -> np.ndarray:
    n = int(sr * dur)
    t = np.linspace(0.0, dur, n, endpoint=False, dtype=np.float32)
    sig = np.zeros(n, dtype=np.float32)
    for f in freqs:
        sig += (
            0.55 * np.sin(2.0 * np.pi * f * t)
            + 0.25 * np.sin(2.0 * np.pi * (f * 1.003) * t)
            + 0.12 * np.sin(2.0 * np.pi * (f * 2.0) * t)
        )
    # Soft attack/release envelope for seamless chord transitions
    env = np.ones(n, dtype=np.float32)
    fade = min(n // 4, int(sr * 0.35))
    if fade > 0:
        env[:fade] = np.linspace(0.0, 1.0, fade, dtype=np.float32) ** 1.3
        env[-fade:] = np.linspace(1.0, 0.0, fade, dtype=np.float32) ** 1.3
    return sig * env


def ensure_procedural_bgm(
    preset: str,
    cache_dir: Path,
    *,
    loop_seconds: float = 16.0,
) -> Path:
    """Generate (or return cached) stereo 48 kHz WAV BGM loop for a preset."""
    name = preset.strip().lower()
    if name not in SUPPORTED_BGM_PRESETS:
        raise ValueError(
            f"Unknown BGM preset {preset!r}. Supported: {', '.join(SUPPORTED_BGM_PRESETS)}"
        )
    bgm_dir = cache_dir / "bgm"
    bgm_dir.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256(f"{name}|{loop_seconds:.1f}|v1".encode()).hexdigest()[:10]
    out_wav = bgm_dir / f"bgm_{name}_{digest}.wav"
    if out_wav.exists() and out_wav.stat().st_size > 0:
        return out_wav

    if name == "warm":
        chords = [
            (130.81, 164.81, 196.00, 246.94),  # Cmaj7
            (110.00, 130.81, 164.81, 196.00),  # Am7
            (174.61, 220.00, 261.63, 329.63),  # Fmaj7
            (146.83, 196.00, 246.94, 293.66),  # G6
        ]
    elif name == "upbeat":
        chords = [
            (196.00, 246.94, 293.66, 392.00),  # G
            (146.83, 220.00, 293.66, 369.99),  # D
            (164.81, 196.00, 246.94, 329.63),  # Em
            (130.81, 164.81, 196.00, 261.63),  # C
        ]
    else:  # calm
        chords = [
            (110.00, 164.81, 220.00, 261.63),  # Am
            (130.81, 196.00, 261.63, 329.63),  # C
            (146.83, 220.00, 293.66, 349.23),  # Dm
            (174.61, 220.00, 261.63, 349.23),  # F
        ]

    chord_dur = max(1.5, loop_seconds / len(chords))
    parts = [_chord_pad(c, chord_dur) for c in chords]
    mono = np.concatenate(parts)

    if name == "upbeat":
        # Subtle soft pulse on quarter beats
        sr = BGM_SAMPLE_RATE
        t = np.linspace(0.0, len(mono) / sr, len(mono), endpoint=False, dtype=np.float32)
        pulse = 0.82 + 0.18 * np.sin(2.0 * np.pi * 2.0 * t)
        mono = mono * pulse

    peak = float(np.max(np.abs(mono))) or 1.0
    mono = (mono / peak * 0.55).astype(np.float32)

    # Gentle stereo widening via 12 ms Haas delay on right channel
    shift = int(BGM_SAMPLE_RATE * 0.012)
    right = np.roll(mono, shift)
    stereo = np.stack([mono, right], axis=1)
    sf.write(str(out_wav), stereo, BGM_SAMPLE_RATE, subtype="PCM_16")
    return out_wav
