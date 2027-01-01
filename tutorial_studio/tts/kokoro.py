"""Kokoro-82M TTS provider (local Apple Silicon MLX)."""

from __future__ import annotations

import numpy as np
import soundfile as sf
from pathlib import Path
from typing import Any

from tutorial_studio.tts.base import TTSProvider
from tutorial_studio.utils.ffmpeg import run_cmd, probe_duration

KOKORO_MODEL_ID = "mlx-community/Kokoro-82M-bf16"

KOKORO_VOICES: tuple[tuple[str, str], ...] = (
    ("af_heart", "Warm female English (default)"),
    ("af_bella", "Bright female English"),
    ("am_michael", "Clear deep male English"),
    ("bf_emma", "Crisp British female English"),
    ("bm_george", "British male English"),
    ("hf_alpha", "Local offline Hindi female"),
)

STUDIO_VOX_FILTERS = (
    "highpass=f=85,"
    "equalizer=f=220:width_type=o:width=1.2:g=1.4,"
    "equalizer=f=3200:width_type=o:width=1.2:g=1.8,"
    "acompressor=threshold=-18dB:ratio=1.8:attack=25:release=250:knee=6"
)
LOUDNORM_FILTER = "loudnorm=I=-14:TP=-1.5:LRA=11"


def _kokoro_lang_code(voice: str) -> str:
    if voice.startswith(("bf_", "bm_")):
        return "b"
    if voice.startswith(("hf_", "hm_")):
        return "h"
    return "a"


def _load_kokoro_model() -> Any:
    try:
        from mlx_audio.tts.utils import load_model
    except ImportError as exc:
        raise RuntimeError(
            "Local Kokoro TTS requires 'mlx-audio' (Apple Silicon macOS). "
            "Install it with `pip install '.[mlx]'` or switch to `--provider edge`."
        ) from exc
    return load_model(KOKORO_MODEL_ID)


def _measure_two_pass_loudnorm(audio_path: Path, af_prefix: str | None = None) -> str:
    """Measure audio loudness in pass 1 and return a constant-gain linear=true loudnorm filter."""
    af = f"{af_prefix},{LOUDNORM_FILTER}:print_format=json" if af_prefix else f"{LOUDNORM_FILTER}:print_format=json"
    proc = run_cmd(
        ["ffmpeg", "-y", "-i", str(audio_path), "-af", af, "-f", "null", "-"],
        f"ffmpeg:loudnorm_measure:{audio_path.name}",
    )
    # The output is in stderr for ffmpeg
    # We need to run with capture_output to get stderr
    import subprocess
    proc = subprocess.run(
        ["ffmpeg", "-y", "-i", str(audio_path), "-af", af, "-f", "null", "-"],
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        return LOUDNORM_FILTER
    import re
    match = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", proc.stderr, re.DOTALL)
    if not match:
        return LOUDNORM_FILTER
    try:
        import json
        m = json.loads(match.group(0))
        return (
            f"{LOUDNORM_FILTER}:"
            f"measured_I={m['input_i']}:measured_TP={m['input_tp']}:"
            f"measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:"
            f"offset={m['target_offset']}:linear=true:print_format=summary"
        )
    except Exception:
        return LOUDNORM_FILTER


def _master_mp3_in_place(src_mp3: Path, dst_mp3: Path, label: str = "master_single") -> None:
    tmp_mp3 = dst_mp3.with_name(f".{dst_mp3.stem}.master.tmp.mp3")
    try:
        loudnorm = _measure_two_pass_loudnorm(src_mp3, STUDIO_VOX_FILTERS)
        run_cmd(
            [
                "ffmpeg", "-y", "-v", "error",
                "-i", str(src_mp3),
                "-af", loudnorm,
                "-c:a", "libmp3lame", "-b:a", "192k", "-ar", "48000",
                str(tmp_mp3),
            ],
            f"ffmpeg:{label}",
        )
        probe_duration(tmp_mp3)
        tmp_mp3.replace(dst_mp3)
    finally:
        tmp_mp3.unlink(missing_ok=True)


class KokoroTTSProvider(TTSProvider):
    """Kokoro-82M TTS via mlx-audio (Apple Silicon)."""

    def __init__(self) -> None:
        self._model = None

    @property
    def provider_name(self) -> str:
        return "kokoro"

    def _get_model(self) -> Any:
        if self._model is None:
            self._model = _load_kokoro_model()
        return self._model

    def get_available_voices(self) -> list[tuple[str, str]]:
        return list(KOKORO_VOICES)

    def synthesize(
        self,
        text: str,
        out_path: Path,
        *,
        voice: str = "af_heart",
        speed: float = 1.0,
        master: bool = False,
        **kwargs: Any,
    ) -> float:
        if not text.strip():
            raise ValueError("Narration text cannot be empty.")

        out_path.parent.mkdir(parents=True, exist_ok=True)

        model = self._get_model()
        lang_code = _kokoro_lang_code(voice)

        sr = getattr(model, "sample_rate", 24000)
        chunks = [
            np.array(res.audio, dtype=np.float32).reshape(-1)
            for res in model.generate(
                text=text,
                voice=voice,
                speed=speed,
                lang_code=lang_code,
            )
        ]
        if not chunks:
            raise RuntimeError(f"Kokoro produced no audio chunks for text: {text!r}")

        wav_tmp = out_path.with_name(f".{out_path.stem}.tmp.wav")
        mp3_tmp = out_path.with_name(f".{out_path.stem}.tmp.mp3")
        try:
            sf.write(str(wav_tmp), np.concatenate(chunks), sr)
            cmd = ["ffmpeg", "-y", "-v", "error", "-i", str(wav_tmp)]
            if master:
                loudnorm = _measure_two_pass_loudnorm(wav_tmp, STUDIO_VOX_FILTERS)
                cmd.extend(["-af", loudnorm])
            cmd.extend(["-c:a", "libmp3lame", "-b:a", "192k", "-ar", "48000", str(mp3_tmp)])
            run_cmd(cmd, "ffmpeg:kokoro")
            probe_duration(mp3_tmp)
            mp3_tmp.replace(out_path)
        finally:
            wav_tmp.unlink(missing_ok=True)
            mp3_tmp.unlink(missing_ok=True)

        return probe_duration(out_path)