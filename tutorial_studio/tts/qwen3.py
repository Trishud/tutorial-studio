"""Qwen3-TTS provider (local Apple Silicon MLX)."""

from __future__ import annotations

import numpy as np
import soundfile as sf
from pathlib import Path
from typing import Any

from tutorial_studio.tts.base import TTSProvider
from tutorial_studio.utils.ffmpeg import run_cmd, probe_duration

QWEN3_MODEL_ID = "mlx-community/Qwen3-TTS-12Hz-1.7B-VoiceDesign-4bit"

DEFAULT_QWEN3_INSTRUCT = (
    "Warm, confident, natural Indian English female presenter, "
    "clear studio articulation, smooth conversational pacing, upbeat and friendly tone."
)

STUDIO_VOX_FILTERS = (
    "highpass=f=85,"
    "equalizer=f=220:width_type=o:width=1.2:g=1.4,"
    "equalizer=f=3200:width_type=o:width=1.2:g=1.8,"
    "acompressor=threshold=-18dB:ratio=1.8:attack=25:release=250:knee=6"
)
LOUDNORM_FILTER = "loudnorm=I=-14:TP=-1.5:LRA=11"


def _load_qwen3_model() -> Any:
    try:
        from mlx_audio.tts.utils import load_model
    except ImportError as exc:
        raise RuntimeError(
            "Local Qwen3-TTS requires 'mlx-audio' (Apple Silicon macOS). "
            "Install it with `pip install '.[mlx]'` or switch to `--provider edge`."
        ) from exc
    return load_model(QWEN3_MODEL_ID)


def _measure_two_pass_loudnorm(audio_path: Path, af_prefix: str | None = None) -> str:
    """Measure audio loudness in pass 1 and return a constant-gain linear=true loudnorm filter."""
    af = f"{af_prefix},{LOUDNORM_FILTER}:print_format=json" if af_prefix else f"{LOUDNORM_FILTER}:print_format=json"
    import subprocess
    proc = subprocess.run(
        ["ffmpeg", "-y", "-i", str(audio_path), "-af", af, "-f", "null", "-"],
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        return LOUDNORM_FILTER
    import re
    import json
    match = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", proc.stderr, re.DOTALL)
    if not match:
        return LOUDNORM_FILTER
    try:
        m = json.loads(match.group(0))
        return (
            f"{LOUDNORM_FILTER}:"
            f"measured_I={m['input_i']}:measured_TP={m['input_tp']}:"
            f"measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:"
            f"offset={m['target_offset']}:linear=true:print_format=summary"
        )
    except Exception:
        return LOUDNORM_FILTER


class Qwen3TTSProvider(TTSProvider):
    """Qwen3-TTS VoiceDesign via mlx-audio (Apple Silicon)."""

    def __init__(self) -> None:
        self._model = None

    @property
    def provider_name(self) -> str:
        return "qwen3"

    def _get_model(self) -> Any:
        if self._model is None:
            self._model = _load_qwen3_model()
        return self._model

    def get_available_voices(self) -> list[tuple[str, str]]:
        # Qwen3 uses instruct-based voice design, not fixed voices
        return [("voice_design", "Custom voice via instruct prompt (Qwen3-TTS)")]

    def synthesize(
        self,
        text: str,
        out_path: Path,
        *,
        voice: str = "voice_design",  # Ignored, kept for interface compatibility
        speed: float = 1.0,
        master: bool = False,
        instruct: str = DEFAULT_QWEN3_INSTRUCT,
        **kwargs: Any,
    ) -> float:
        if not text.strip():
            raise ValueError("Narration text cannot be empty.")

        out_path.parent.mkdir(parents=True, exist_ok=True)

        model = self._get_model()

        sr = getattr(model, "sample_rate", 24000)
        chunks = [
            np.array(res.audio, dtype=np.float32).reshape(-1)
            for res in model.generate(
                text=text,
                instruct=instruct,
                speed=speed,
                lang_code="English",
            )
        ]
        if not chunks:
            raise RuntimeError(f"Qwen3-TTS produced no audio chunks for text: {text!r}")

        wav_tmp = out_path.with_name(f".{out_path.stem}.tmp.wav")
        mp3_tmp = out_path.with_name(f".{out_path.stem}.tmp.mp3")
        try:
            sf.write(str(wav_tmp), np.concatenate(chunks), sr)
            cmd = ["ffmpeg", "-y", "-v", "error", "-i", str(wav_tmp)]
            if master:
                loudnorm = _measure_two_pass_loudnorm(wav_tmp, STUDIO_VOX_FILTERS)
                cmd.extend(["-af", loudnorm])
            cmd.extend(["-c:a", "libmp3lame", "-b:a", "192k", "-ar", "48000", str(mp3_tmp)])
            run_cmd(cmd, "ffmpeg:qwen3")
            probe_duration(mp3_tmp)
            mp3_tmp.replace(out_path)
        finally:
            wav_tmp.unlink(missing_ok=True)
            mp3_tmp.unlink(missing_ok=True)

        return probe_duration(out_path)