"""HyperFrames type definitions."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class HyperFramesSceneInput:
    """Resolved scene input for HyperFrames project compilation."""

    id: str
    chapter_num: str
    title: str
    subtitle: str
    duration: float
    audio_path: Path | None
    audio_duration: float
    audio_offset: float = 0.0
    visual: dict[str, Any] = field(default_factory=dict)
    composition_src: Path | None = None
    captured_video: Path | None = None
    background_image: Path | None = None
    eyebrow: str = ""
    pills: list[str] = field(default_factory=list)
    footer: str | None = None
    kind: str = "scene"  # "intro" | "scene" | "outro"
    word_timestamps: list[dict[str, Any]] | None = None
    viseme_cues: list[dict[str, Any]] | None = None


@dataclass
class HyperFramesBuildResult:
    """Result of compiling and rendering a HyperFrames project."""

    project_dir: Path
    video_path: Path
    total_duration: float
    intro_duration: float
    outro_start: float
    scene_timings: list[tuple[float, float]]  # (start_sec, end_sec) relative to main start
    check_report: dict[str, Any] | None = None