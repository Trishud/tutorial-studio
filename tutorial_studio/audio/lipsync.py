"""Optional Rhubarb Lip Sync integration with deterministic offline fallback.

Outputs normalized mouth-shape cues ``[{"start": s, "end": e, "value": "A".."H"|"X"}]``
matching Rhubarb Lip Sync's standard Preston Blair viseme alphabet:
- ``X``: rest / closed silent mouth
- ``A``: closed lips (P, B, M)
- ``B``: slightly open teeth (consonants / default talk)
- ``C``: open mouth (E, AE, AH)
- ``D``: wide open mouth (AA, stressed vowels)
- ``E``: rounded open (AO, ER)
- ``F``: puckered lips (OO, UW, W)
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

import numpy as np

from tutorial_studio.utils.ffmpeg import run_cmd

_VOWEL_CYCLE = ("B", "C", "D", "B", "E", "C", "F", "B")


def _try_rhubarb_cli(audio_path: Path, work_dir: Path) -> list[dict[str, Any]] | None:
    rhubarb_bin = shutil.which("rhubarb")
    if not rhubarb_bin:
        return None
    wav_path = work_dir / f".rhubarb_{audio_path.stem}.wav"
    try:
        run_cmd(
            [
                "ffmpeg", "-y", "-v", "error",
                "-i", str(audio_path),
                "-ac", "1", "-ar", "16000",
                str(wav_path),
            ],
            "ffmpeg:rhubarb_wav",
        )
        proc = subprocess.run(
            [rhubarb_bin, "-f", "json", "--recognizer", "phonetic", str(wav_path)],
            capture_output=True,
            text=True,
            timeout=60,
        )
        if proc.returncode != 0:
            return None
        data = json.loads(proc.stdout)
        cues = data.get("mouthCues")
        if isinstance(cues, list) and cues:
            return [
                {
                    "start": round(float(c["start"]), 3),
                    "end": round(float(c["end"]), 3),
                    "value": str(c.get("value", "X")).upper()[:1] or "X",
                }
                for c in cues
                if float(c["end"]) > float(c["start"])
            ]
    except Exception:
        return None
    finally:
        wav_path.unlink(missing_ok=True)
    return None


def _cues_from_word_timestamps(
    word_timestamps: list[dict[str, Any]],
    total_duration: float,
) -> list[dict[str, Any]]:
    cues: list[dict[str, Any]] = []
    cursor = 0.0
    for w_idx, w in enumerate(word_timestamps):
        ws = max(cursor, float(w.get("start", cursor)))
        we = max(ws + 0.06, float(w.get("end", ws + 0.2)))
        if ws - cursor > 0.05:
            cues.append({"start": round(cursor, 3), "end": round(ws, 3), "value": "X"})
        word = str(w.get("word", "")).strip().lower()
        # Guess 1–3 syllable beats per word for lively natural motion
        syl_count = max(1, min(3, max(1, len(word) // 3)))
        step = (we - ws) / syl_count
        for s_idx in range(syl_count):
            t0 = ws + s_idx * step
            t1 = ws + (s_idx + 1) * step
            if any(ch in word for ch in ("o", "u", "w")) and s_idx == 0:
                viseme = "F"
            elif any(ch in word for ch in ("a",)) and s_idx == 0:
                viseme = "D"
            elif any(ch in word for ch in ("m", "p", "b")) and s_idx == syl_count - 1:
                viseme = "A"
            else:
                viseme = _VOWEL_CYCLE[(w_idx * 2 + s_idx) % len(_VOWEL_CYCLE)]
            cues.append({"start": round(t0, 3), "end": round(t1, 3), "value": viseme})
        cursor = we
    if total_duration > cursor + 0.04:
        cues.append({"start": round(cursor, 3), "end": round(total_duration, 3), "value": "X"})
    return cues


def _cues_from_amplitude(audio_path: Path, total_duration: float) -> list[dict[str, Any]]:
    try:
        proc = subprocess.run(
            [
                "ffmpeg", "-v", "error",
                "-i", str(audio_path),
                "-ac", "1", "-ar", "8000",
                "-f", "f32le", "-",
            ],
            capture_output=True,
            timeout=20,
        )
        if proc.returncode != 0 or not proc.stdout:
            return [{"start": 0.0, "end": round(total_duration, 3), "value": "B"}]
        samples = np.frombuffer(proc.stdout, dtype=np.float32)
        sr = 8000
        win = int(sr * 0.075)  # 75 ms frames
        if len(samples) < win:
            return [{"start": 0.0, "end": round(total_duration, 3), "value": "B"}]
        n_frames = len(samples) // win
        rms = np.sqrt(np.mean(samples[: n_frames * win].reshape(n_frames, win) ** 2, axis=1))
        peak = float(np.percentile(rms, 95)) or 1e-4
        cues: list[dict[str, Any]] = []
        for idx, val in enumerate(rms):
            ratio = float(val) / peak
            if ratio < 0.14:
                vis = "X"
            elif ratio < 0.34:
                vis = "B"
            elif ratio < 0.62:
                vis = "C"
            else:
                vis = "D"
            t0 = round(idx * 0.075, 3)
            t1 = round(min(total_duration, (idx + 1) * 0.075), 3)
            if cues and cues[-1]["value"] == vis:
                cues[-1]["end"] = t1
            elif t1 > t0:
                cues.append({"start": t0, "end": t1, "value": vis})
        return cues or [{"start": 0.0, "end": round(total_duration, 3), "value": "B"}]
    except Exception:
        return [{"start": 0.0, "end": round(total_duration, 3), "value": "B"}]


def extract_mouth_cues(
    audio_path: Path | None,
    *,
    audio_duration: float,
    word_timestamps: list[dict[str, Any]] | None = None,
    cache_dir: Path | None = None,
) -> list[dict[str, Any]]:
    """Return timed Preston Blair mouth-shape cues for a cartoon character."""
    if audio_path is None or audio_duration <= 0:
        return []
    work_dir = (cache_dir or audio_path.parent) / "lipsync"
    work_dir.mkdir(parents=True, exist_ok=True)
    rhubarb_cues = _try_rhubarb_cli(audio_path, work_dir)
    if rhubarb_cues:
        return rhubarb_cues
    if word_timestamps:
        return _cues_from_word_timestamps(word_timestamps, audio_duration)
    return _cues_from_amplitude(audio_path, audio_duration)
