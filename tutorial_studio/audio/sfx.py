"""Procedural sound-effects (SFX) synthesizer and cue resolver.

Generates clean, zero-dependency cartoon and UI sound effects locally using
NumPy + soundfile (48 kHz mono WAV), cached by SHA-256 under ``<cache_dir>/sfx``.
Custom ``.wav`` / ``.mp3`` / ``.ogg`` file paths are also supported.
"""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

import numpy as np
import soundfile as sf

SFX_SAMPLE_RATE = 48000

SUPPORTED_SFX: tuple[str, ...] = (
    "pop",
    "whoosh",
    "swoosh",
    "boing",
    "chime",
    "ding",
    "click",
    "thud",
    "sparkle",
    "alert",
)


def _env_ad(n: int, attack_s: float, sr: int = SFX_SAMPLE_RATE) -> np.ndarray:
    attack = max(1, int(attack_s * sr))
    env = np.ones(n, dtype=np.float32)
    if attack < n:
        env[:attack] = np.linspace(0.0, 1.0, attack, dtype=np.float32)
    decay_n = max(1, n - attack)
    env[attack:] = np.exp(-np.linspace(0.0, 5.2, decay_n, dtype=np.float32))
    return env


def _normalize(sig: np.ndarray, peak: float = 0.85) -> np.ndarray:
    m = float(np.max(np.abs(sig)))
    if m < 1e-6:
        return sig.astype(np.float32)
    return (sig / m * peak).astype(np.float32)


def _synthesize_preset(name: str, pitch_scale: float = 1.0) -> np.ndarray:
    sr = SFX_SAMPLE_RATE
    ps = max(0.5, min(2.0, float(pitch_scale)))

    if name == "pop":
        dur = 0.14
        t = np.linspace(0.0, dur, int(sr * dur), endpoint=False)
        freq = (240.0 + 780.0 * np.exp(-t * 28.0)) * ps
        phase = 2.0 * np.pi * np.cumsum(freq) / sr
        return _normalize(np.sin(phase) * _env_ad(len(t), 0.004, sr))

    if name == "click":
        dur = 0.06
        t = np.linspace(0.0, dur, int(sr * dur), endpoint=False)
        tone = np.sin(2.0 * np.pi * 1600.0 * ps * t) * np.exp(-t * 95.0)
        rng = np.random.default_rng(7)
        noise = rng.normal(0.0, 1.0, len(t)) * np.exp(-t * 140.0)
        return _normalize(0.65 * tone + 0.35 * noise)

    if name in ("whoosh", "swoosh"):
        dur = 0.42 if name == "whoosh" else 0.28
        n = int(sr * dur)
        rng = np.random.default_rng(17 if name == "whoosh" else 23)
        white = rng.normal(0.0, 1.0, n).astype(np.float32)
        # Moving-average sweeping filter via two blended smoothed bands
        k_lo = max(3, int(24 / ps))
        k_hi = max(2, int(6 / ps))
        lo = np.convolve(white, np.ones(k_lo, dtype=np.float32) / k_lo, mode="same")
        hi = np.convolve(white, np.ones(k_hi, dtype=np.float32) / k_hi, mode="same")
        u = np.linspace(0.0, 1.0, n, dtype=np.float32)
        sweep = np.maximum(0.0, np.sin(np.pi * u)) ** 1.6
        blend = (1.0 - u) * lo + u * hi if name == "whoosh" else u * lo + (1.0 - u) * hi
        air = np.sin(2.0 * np.pi * np.cumsum((180.0 + 420.0 * sweep) * ps) / sr) * 0.12
        return _normalize((blend * 1.4 + air) * sweep, peak=0.72)

    if name == "boing":
        dur = 0.52
        t = np.linspace(0.0, dur, int(sr * dur), endpoint=False)
        base = (190.0 + 240.0 * (1.0 - np.exp(-t * 12.0))) * ps
        wobble = 65.0 * ps * np.sin(2.0 * np.pi * 13.0 * t) * np.exp(-t * 3.5)
        phase = 2.0 * np.pi * np.cumsum(base + wobble) / sr
        body = np.sin(phase) + 0.25 * np.sin(2.0 * phase)
        return _normalize(body * _env_ad(len(t), 0.008, sr))

    if name == "chime":
        dur = 0.90
        t = np.linspace(0.0, dur, int(sr * dur), endpoint=False)
        sig = np.zeros_like(t)
        for idx, hz in enumerate((523.25, 659.25, 783.99, 1046.5)):
            t0 = idx * 0.065
            mask = t >= t0
            dt = np.maximum(0.0, t - t0)
            note = (
                np.sin(2.0 * np.pi * hz * ps * dt)
                + 0.30 * np.sin(2.0 * np.pi * hz * 2.0 * ps * dt)
            ) * np.exp(-dt * 4.8)
            sig += np.where(mask, note, 0.0)
        return _normalize(sig, peak=0.78)

    if name == "ding":
        dur = 0.65
        t = np.linspace(0.0, dur, int(sr * dur), endpoint=False)
        hz = 1318.5 * ps
        sig = (
            np.sin(2.0 * np.pi * hz * t)
            + 0.42 * np.sin(2.0 * np.pi * hz * 2.76 * t) * np.exp(-t * 9.0)
            + 0.22 * np.sin(2.0 * np.pi * hz * 4.07 * t) * np.exp(-t * 14.0)
        ) * _env_ad(len(t), 0.003, sr)
        return _normalize(sig, peak=0.75)

    if name == "thud":
        dur = 0.30
        t = np.linspace(0.0, dur, int(sr * dur), endpoint=False)
        freq = (135.0 * np.exp(-t * 14.0) + 42.0) * ps
        phase = 2.0 * np.pi * np.cumsum(freq) / sr
        return _normalize(np.sin(phase) * _env_ad(len(t), 0.004, sr))

    if name == "sparkle":
        dur = 0.72
        t = np.linspace(0.0, dur, int(sr * dur), endpoint=False)
        sig = np.zeros_like(t)
        notes = (1046.5, 1318.5, 1568.0, 2093.0, 2637.0)
        for idx, hz in enumerate(notes):
            t0 = idx * 0.075
            dt = np.maximum(0.0, t - t0)
            mask = t >= t0
            sig += np.where(
                mask,
                np.sin(2.0 * np.pi * hz * ps * dt) * np.exp(-dt * 8.5),
                0.0,
            )
        return _normalize(sig, peak=0.70)

    if name == "alert":
        dur = 0.44
        t = np.linspace(0.0, dur, int(sr * dur), endpoint=False)
        sig = np.zeros_like(t)
        for start, hz in ((0.0, 660.0), (0.16, 880.0)):
            dt = np.maximum(0.0, t - start)
            mask = (t >= start) & (t < start + 0.14)
            sig += np.where(mask, np.sin(2.0 * np.pi * hz * ps * dt) * np.exp(-dt * 10.0), 0.0)
        return _normalize(sig, peak=0.72)

    raise ValueError(
        f"Unknown SFX preset {name!r}. Supported: {', '.join(SUPPORTED_SFX)}"
    )


def ensure_procedural_sfx(
    name: str,
    cache_dir: Path,
    *,
    pitch_scale: float = 1.0,
) -> Path:
    """Return a cached 48 kHz mono WAV path for a procedural SFX preset."""
    preset = name.strip().lower()
    if preset not in SUPPORTED_SFX:
        raise ValueError(
            f"Unknown SFX preset {name!r}. Supported: {', '.join(SUPPORTED_SFX)}"
        )
    sfx_dir = cache_dir / "sfx"
    sfx_dir.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256(f"{preset}|{pitch_scale:.3f}|v1".encode()).hexdigest()[:10]
    out_wav = sfx_dir / f"{preset}_{digest}.wav"
    if not out_wav.exists() or out_wav.stat().st_size == 0:
        samples = _synthesize_preset(preset, pitch_scale=pitch_scale)
        sf.write(str(out_wav), samples, SFX_SAMPLE_RATE, subtype="PCM_16")
    return out_wav


def resolve_scene_sfx(
    sfx_specs: list[dict[str, Any]] | None,
    *,
    scene_start_sec: float,
    scene_duration: float,
    base_dir: Path,
    cache_dir: Path,
) -> list[tuple[Path, float, float]]:
    """Resolve a scene's ``sfx`` list into ``(audio_path, global_start_sec, volume)`` tuples."""
    if not sfx_specs:
        return []
    events: list[tuple[Path, float, float]] = []
    for idx, raw in enumerate(sfx_specs, start=1):
        if not isinstance(raw, dict):
            raise ValueError(f"SFX cue #{idx} must be a mapping, got: {raw!r}")
        offset = float(raw.get("at", 0.0))
        if offset < 0:
            offset = max(0.0, scene_duration + offset)
        volume = float(raw.get("volume", 0.55))
        volume = max(0.0, min(2.0, volume))
        pitch = float(raw.get("pitch", 1.0))

        raw_path = raw.get("path") or raw.get("file")
        raw_name = raw.get("name") or raw.get("preset")
        if raw_path:
            p = Path(str(raw_path)).expanduser()
            resolved = p.resolve() if p.is_absolute() else (base_dir / p).resolve()
            if not resolved.exists():
                raise FileNotFoundError(f"SFX audio file not found: {resolved}")
            audio_path = resolved
        elif raw_name:
            audio_path = ensure_procedural_sfx(str(raw_name), cache_dir, pitch_scale=pitch)
        else:
            raise ValueError(f"SFX cue #{idx} must define 'name' (preset) or 'path' (file).")

        events.append((audio_path, max(0.0, scene_start_sec + offset), volume))
    return events
