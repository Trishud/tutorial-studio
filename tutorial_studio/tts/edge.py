"""Edge TTS provider (free Microsoft Neural voices)."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

from tutorial_studio.tts.base import TTSProvider
from tutorial_studio.utils.ffmpeg import run_cmd, probe_duration

DEFAULT_EDGE_EN_VOICE = "en-IN-NeerjaExpressiveNeural"
DEFAULT_EDGE_HI_VOICE = "hi-IN-SwaraNeural"

EDGE_VOICES: tuple[tuple[str, str], ...] = (
    (DEFAULT_EDGE_EN_VOICE, "Expressive Indian English female (default)"),
    ("en-IN-PrabhatNeural", "Indian English male"),
    (DEFAULT_EDGE_HI_VOICE, "Natural conversational Hindi female"),
    ("hi-IN-MadhurNeural", "Natural Hindi male"),
)

STUDIO_VOX_FILTERS = (
    "highpass=f=85,"
    "equalizer=f=220:width_type=o:width=1.2:g=1.4,"
    "equalizer=f=3200:width_type=o:width=1.2:g=1.8,"
    "acompressor=threshold=-18dB:ratio=1.8:attack=25:release=250:knee=6"
)
LOUDNORM_FILTER = "loudnorm=I=-14:TP=-1.5:LRA=11"


def _speed_to_edge_rate(speed: float, rate: str | None = None) -> str:
    if rate is not None:
        return rate
    pct = int(round((speed - 1.0) * 100))
    return f"{pct:+d}%"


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


class EdgeTTSProvider(TTSProvider):
    """Free Microsoft Edge Neural TTS (requires internet)."""

    def __init__(self) -> None:
        pass

    @property
    def provider_name(self) -> str:
        return "edge"

    def get_available_voices(self) -> list[tuple[str, str]]:
        return list(EDGE_VOICES)

    async def _synthesize_one(
        self,
        text: str,
        voice: str,
        out_path: Path,
        *,
        rate: str = "+0%",
        retries: int = 3,
    ) -> None:
        if not text.strip():
            raise ValueError("Narration text cannot be empty.")

        import edge_tts

        mp3_tmp = out_path.with_name(f".{out_path.stem}.tmp.mp3")
        last_err: Exception | None = None
        for attempt in range(1, retries + 1):
            try:
                communicate = edge_tts.Communicate(text, voice=voice, rate=rate)
                await communicate.save(str(mp3_tmp))
                probe_duration(mp3_tmp)
                mp3_tmp.replace(out_path)
                return
            except Exception as exc:
                last_err = exc
                mp3_tmp.unlink(missing_ok=True)
                if attempt < retries:
                    await asyncio.sleep(1.0 * (2 ** (attempt - 1)))
        raise RuntimeError(f"edge-tts failed after {retries} attempts for voice={voice}: {last_err}") from last_err

    def synthesize(
        self,
        text: str,
        out_path: Path,
        *,
        voice: str = DEFAULT_EDGE_EN_VOICE,
        speed: float = 1.0,
        master: bool = False,
        rate: str | None = None,
        **kwargs: Any,
    ) -> float:
        edge_rate = _speed_to_edge_rate(speed, rate)
        out_path.parent.mkdir(parents=True, exist_ok=True)

        if master:
            raw_mp3 = out_path.with_name(f".{out_path.stem}.raw.mp3")
            try:
                asyncio.run(self._synthesize_one(text, voice, raw_mp3, rate=edge_rate))
                _master_mp3_in_place(raw_mp3, out_path)
            finally:
                raw_mp3.unlink(missing_ok=True)
        else:
            asyncio.run(self._synthesize_one(text, voice, out_path, rate=edge_rate))

        return probe_duration(out_path)