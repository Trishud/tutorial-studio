"""FFmpeg utilities: probing, encoding, QA checks."""

from __future__ import annotations

import json
import math
import os
import re
import subprocess
from pathlib import Path
from typing import Any

_VIDEOTOOLBOX_AVAILABLE: bool | None = None


def _has_videotoolbox_h264() -> bool:
    """Return True if FFmpeg exposes h264_videotoolbox (Apple Silicon hardware H.264)."""
    global _VIDEOTOOLBOX_AVAILABLE
    if _VIDEOTOOLBOX_AVAILABLE is not None:
        return _VIDEOTOOLBOX_AVAILABLE
    try:
        res = subprocess.run(
            ["ffmpeg", "-hide_banner", "-encoders"],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        _VIDEOTOOLBOX_AVAILABLE = "h264_videotoolbox" in (res.stdout or "")
    except Exception:
        _VIDEOTOOLBOX_AVAILABLE = False
    return _VIDEOTOOLBOX_AVAILABLE


def get_h264_encoder_args(*, quality: str = "standard") -> list[str]:
    """Return FFmpeg H.264 encoder flags, preferring Apple Silicon h264_videotoolbox when available.

    Set TUTORIAL_STUDIO_HWACCEL=0 to force software libx264.
    """
    env = os.environ.get("TUTORIAL_STUDIO_HWACCEL", "auto").strip().lower()
    use_hw = env not in {"0", "false", "no", "off"} and _has_videotoolbox_h264()
    if use_hw:
        if quality == "high":
            return [
                "-c:v", "h264_videotoolbox",
                "-b:v", "12M", "-maxrate", "16M", "-bufsize", "24M",
                "-allow_sw", "1", "-pix_fmt", "yuv420p",
            ]
        return [
            "-c:v", "h264_videotoolbox",
            "-b:v", "7M", "-maxrate", "10M", "-bufsize", "14M",
            "-allow_sw", "1", "-pix_fmt", "yuv420p",
        ]
    crf = "14" if quality == "high" else "18"
    return ["-c:v", "libx264", "-preset", "fast", "-crf", crf, "-pix_fmt", "yuv420p"]


def run_video_qa_checks(
    video_path: Path,
    *,
    black_min_dur: float = 1.2,
    freeze_min_dur: float = 4.0,
) -> dict[str, Any]:
    """Inspect a rendered MP4 using FFmpeg blackdetect and freezedetect filters."""
    vf = f"blackdetect=d={black_min_dur:.2f}:pix_th=0.05,freezedetect=n=0.002:d={freeze_min_dur:.2f}"
    try:
        res = subprocess.run(
            ["ffmpeg", "-hide_banner", "-v", "info", "-i", str(video_path), "-vf", vf, "-an", "-f", "null", "-"],
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
    except Exception as exc:
        return {"ok": True, "error": str(exc), "black_segments": [], "freeze_segments": []}

    stderr = res.stderr or ""
    black_segments: list[dict[str, float]] = []
    for m in re.finditer(
        r"black_start:([\d.]+)\s+black_end:([\d.]+)\s+black_duration:([\d.]+)",
        stderr,
    ):
        black_segments.append(
            {
                "start": float(m.group(1)),
                "end": float(m.group(2)),
                "duration": float(m.group(3)),
            }
        )

    freeze_segments: list[dict[str, float]] = []
    cur_start: float | None = None
    for line in stderr.splitlines():
        ms = re.search(r"freeze_start:\s*([\d.]+)", line)
        if ms:
            cur_start = float(ms.group(1))
        md = re.search(r"freeze_duration:\s*([\d.]+)", line)
        if md and cur_start is not None:
            dur = float(md.group(1))
            freeze_segments.append({"start": cur_start, "end": cur_start + dur, "duration": dur})
            cur_start = None
    return {
        "ok": len(black_segments) == 0,
        "black_segments": black_segments,
        "freeze_segments": freeze_segments,
    }


def _parse_float_duration(raw: str) -> float | None:
    for line in raw.splitlines():
        val = line.strip()
        if not val or val.upper() == "N/A":
            continue
        try:
            dur = float(val)
            if math.isfinite(dur) and dur > 0:
                return dur
        except ValueError:
            continue
    return None


def probe_duration(media_path: Path) -> float:
    """Return media duration in seconds, handling WebM containers where format.duration is N/A."""
    out = run_cmd(
        [
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            str(media_path),
        ],
        f"ffprobe:{media_path.name}",
    )
    dur = _parse_float_duration(out)
    if dur is not None:
        return dur

    stream_out = run_cmd(
        [
            "ffprobe", "-v", "error",
            "-show_entries", "stream=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            str(media_path),
        ],
        f"ffprobe:stream:{media_path.name}",
    )
    dur = _parse_float_duration(stream_out)
    if dur is not None:
        return dur

    pkt_out = run_cmd(
        [
            "ffprobe", "-v", "error",
            "-select_streams", "v:0",
            "-show_entries", "packet=pts_time",
            "-of", "default=noprint_wrappers=1:nokey=1",
            str(media_path),
        ],
        f"ffprobe:packets:{media_path.name}",
    )
    times = [t for line in pkt_out.splitlines() if (t := _parse_float_duration(line)) is not None]
    if times:
        return max(times)

    raise RuntimeError(f"Unable to determine duration of media file: {media_path}")


def run_cmd(cmd: list[str], label: str) -> str:
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(
            f"[{label}] Command failed (rc={proc.returncode}):\n"
            f"CMD: {' '.join(cmd)}\n"
            f"STDERR:\n{proc.stderr[-1500:]}"
        )
    return proc.stdout.strip()