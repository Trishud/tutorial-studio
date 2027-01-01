"""Audio mastering: EQ, compression, loudness normalization, BGM ducking."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

from tutorial_studio.utils.ffmpeg import run_cmd, probe_duration, get_h264_encoder_args

STUDIO_VOX_FILTERS = (
    "highpass=f=85,"
    "equalizer=f=220:width_type=o:width=1.2:g=1.4,"
    "equalizer=f=3200:width_type=o:width=1.2:g=1.8,"
    "acompressor=threshold=-18dB:ratio=1.8:attack=25:release=250:knee=6"
)
LOUDNORM_FILTER = "loudnorm=I=-14:TP=-1.5:LRA=11"


def _measure_two_pass_loudnorm(audio_path: Path, af_prefix: str | None = None) -> str:
    """Measure audio loudness in pass 1 and return a constant-gain linear=true loudnorm filter."""
    af = f"{af_prefix},{LOUDNORM_FILTER}:print_format=json" if af_prefix else f"{LOUDNORM_FILTER}:print_format=json"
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


def master_audio_timeline(
    *,
    total_video_dur: float,
    intro_audio: Path | None,
    intro_duration: float,
    outro_audio: Path | None,
    outro_start: float,
    outro_duration: float,
    scenes: list[Any],
    work_dir: Path,
    bgm_path: Path | None,
    effective_intro_offset: float,
    sfx_events: list[tuple[Path, float, float]] | None = None,
) -> Path:
    """Mix VO (with adelay + EQ + two-pass -14 LUFS), timed SFX, and auto-ducked BGM."""
    work_dir.mkdir(parents=True, exist_ok=True)
    mixed_audio = work_dir / "mixed_audio_master.mp3"

    vo_inputs: list[tuple[Path, float, float]] = []
    if intro_audio and intro_duration > 0:
        vo_inputs.append((intro_audio, 0.30, intro_duration))
    for sc in scenes:
        vo_inputs.append((sc.audio_path, max(0.0, sc.start_sec + effective_intro_offset), sc.audio_duration))
    if outro_audio and outro_duration > 0:
        vo_inputs.append((outro_audio, max(0.0, outro_start + 0.30), outro_duration))

    sfx_list = list(sfx_events or [])
    cmd = ["ffmpeg", "-y", "-v", "error"]
    input_idx = 0
    filter_parts: list[str] = []

    vo_labels: list[str] = []
    for path, start_sec, _ in vo_inputs:
        cmd.extend(["-i", str(path)])
        delay_ms = max(0, int(round(start_sec * 1000.0)))
        lbl = f"vo{input_idx}"
        delay_filter = f",adelay={delay_ms}|{delay_ms}" if delay_ms > 0 else ""
        filter_parts.append(
            f"[{input_idx}:a]aresample=48000,aformat=channel_layouts=stereo{delay_filter}[{lbl}]"
        )
        vo_labels.append(f"[{lbl}]")
        input_idx += 1

    # Step 1: Mix VO timeline cleanly onto a silence bed so loudnorm measures true voice level
    if vo_labels:
        # Build VO-only master stem first for accurate two-pass loudnorm measurement
        vo_stem = work_dir / "vo_stem_raw.wav"
        vo_cmd = ["ffmpeg", "-y", "-v", "error"]
        for path, _, _ in vo_inputs:
            vo_cmd.extend(["-i", str(path)])
        vo_parts = []
        for idx, (_, start_sec, _) in enumerate(vo_inputs):
            delay_ms = max(0, int(round(start_sec * 1000.0)))
            delay_f = f",adelay={delay_ms}|{delay_ms}" if delay_ms > 0 else ""
            vo_parts.append(
                f"[{idx}:a]aresample=48000,aformat=channel_layouts=stereo{delay_f}[v{idx}]"
            )
        mix_in = "".join(f"[v{i}]" for i in range(len(vo_inputs)))
        vo_parts.append(
            f"{mix_in}amix=inputs={len(vo_inputs)}:duration=longest:dropout_transition=0:normalize=0,"
            f"{STUDIO_VOX_FILTERS},apad,atrim=0:{total_video_dur:.3f},asetpts=PTS-STARTPTS[vo_out]"
        )
        vo_cmd.extend(["-filter_complex", ";".join(vo_parts), "-map", "[vo_out]", "-ar", "48000", "-ac", "2", str(vo_stem)])
        run_cmd(vo_cmd, "ffmpeg:vo_stem")
        loudnorm_filter = _measure_two_pass_loudnorm(vo_stem)

        # Master final mix from vo_stem + optional sfx + optional bgm
        cmd = ["ffmpeg", "-y", "-v", "error", "-i", str(vo_stem)]
        filter_parts = [f"[0:a]{loudnorm_filter}[vo_master]"]
        input_idx = 1
        mix_labels = ["[vo_master]"]
    else:
        cmd = ["ffmpeg", "-y", "-v", "error"]
        filter_parts = [f"anullsrc=r=48000:cl=stereo,atrim=0:{total_video_dur:.3f}[vo_master]"]
        input_idx = 0
        mix_labels = ["[vo_master]"]

    # Add timed SFX cues (each positioned via adelay + gain)
    for sfx_path, start_sec, vol in sfx_list:
        cmd.extend(["-i", str(sfx_path)])
        delay_ms = max(0, int(round(start_sec * 1000.0)))
        delay_f = f",adelay={delay_ms}|{delay_ms}" if delay_ms > 0 else ""
        lbl = f"sfx{input_idx}"
        filter_parts.append(
            f"[{input_idx}:a]aresample=48000,aformat=channel_layouts=stereo,volume={vol:.3f}{delay_f}[{lbl}]"
        )
        mix_labels.append(f"[{lbl}]")
        input_idx += 1

    # Add BGM with fade-in/out and sidechain ducking under voice
    if bgm_path:
        cmd.extend(["-stream_loop", "-1", "-i", str(bgm_path)])
        fade_out_st = max(0.0, total_video_dur - 1.5)
        filter_parts.append(
            f"[{input_idx}:a]aresample=48000,aformat=channel_layouts=stereo,"
            f"atrim=0:{total_video_dur:.3f},asetpts=PTS-STARTPTS,"
            f"volume=0.14,afade=t=in:st=0:d=0.9,afade=t=out:st={fade_out_st:.3f}:d=1.5[bgm_raw]"
        )
        filter_parts.append("[vo_master]asplit=2[vo_for_mix][vo_for_sc]")
        filter_parts.append(
            "[bgm_raw][vo_for_sc]sidechaincompress=threshold=0.02:ratio=6:attack=25:release=350[bgm_duck]"
        )
        mix_labels[0] = "[vo_for_mix]"
        mix_labels.append("[bgm_duck]")

    if len(mix_labels) == 1:
        filter_parts.append(f"{mix_labels[0]}alimiter=limit=0.95,atrim=0:{total_video_dur:.3f},asetpts=PTS-STARTPTS[out]")
    else:
        joined = "".join(mix_labels)
        filter_parts.append(
            f"{joined}amix=inputs={len(mix_labels)}:duration=first:dropout_transition=0:normalize=0,"
            f"alimiter=limit=0.95,atrim=0:{total_video_dur:.3f},asetpts=PTS-STARTPTS[out]"
        )

    cmd.extend(["-filter_complex", ";".join(filter_parts)])
    cmd.extend(["-map", "[out]", "-c:a", "libmp3lame", "-b:a", "192k", "-ar", "48000", str(mixed_audio)])

    run_cmd(cmd, "ffmpeg:master_audio_timeline")
    probe_duration(mixed_audio)
    return mixed_audio


def mux_video_and_audio(video_path: Path, audio_path: Path, out_mp4: Path) -> None:
    """Mux video and audio into final MP4."""
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    run_cmd(
        [
            "ffmpeg", "-y", "-v", "error",
            "-i", str(video_path),
            "-i", str(audio_path),
            "-map", "0:v:0",
            "-map", "1:a:0",
            *get_h264_encoder_args(quality="high"),
            "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
            "-movflags", "+faststart",
            "-shortest",
            str(out_mp4),
        ],
        "ffmpeg:mux",
    )
    probe_duration(out_mp4)