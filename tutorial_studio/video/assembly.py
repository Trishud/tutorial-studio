"""Video assembly: combine intro/outro cards, screen recording, transitions into final MP4."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from tutorial_studio.config import AssemblyResult, RecordedScene
from tutorial_studio.utils.ffmpeg import get_h264_encoder_args, probe_duration, run_cmd


@dataclass
class AssemblyResultLocal:
    intro_duration: float
    main_duration: float
    outro_start: float
    total_duration: float


def assemble_youtube_video(
    *,
    intro_png: Path | None,
    intro_video: Path | None,
    intro_audio: Path | None,
    intro_duration: float,
    outro_png: Path | None,
    outro_video: Path | None,
    outro_audio: Path | None,
    outro_duration: float,
    raw_screen_video: Path,
    scenes: list[RecordedScene],
    out_mp4: Path,
    work_dir: Path,
    bgm_path: Path | None,
    video_width: int = 1920,
    video_height: int = 1080,
    transition: str = "smoothleft",
    transition_dur: float = 0.6,
) -> AssemblyResultLocal:
    """Assemble final YouTube-ready MP4 from components."""
    work_dir.mkdir(parents=True, exist_ok=True)
    out_mp4.parent.mkdir(parents=True, exist_ok=True)

    # Build filter_complex for concatenation
    filter_parts: list[str] = []
    input_files: list[str] = []
    input_idx = 0

    # Helper to add video input
    def add_video_input(path: Path, label: str) -> str:
        nonlocal input_idx
        input_files.append(str(path))
        idx = input_idx
        input_idx += 1
        filter_parts.append(f"[{idx}:v]scale={video_width}:{video_height}:flags=lanczos:force_original_aspect_ratio=decrease,pad={video_width}:{video_height}:(ow-iw)/2:(oh-ih)/2:color=white,setsar=1,fps=30[{label}]")
        return f"[{label}]"

    # Helper to add audio input
    def add_audio_input(path: Path, label: str) -> str:
        nonlocal input_idx
        input_files.append(str(path))
        idx = input_idx
        input_idx += 1
        filter_parts.append(f"[{idx}:a]aresample=48000[{label}]")
        return f"[{label}]"

    video_segments: list[str] = []
    audio_segments: list[str] = []

    # Intro
    if intro_duration > 0:
        if intro_video:
            v_label = add_video_input(intro_video, "intro_v")
            video_segments.append(v_label)
        elif intro_png:
            # Create video from static PNG
            intro_vid = work_dir / "intro_from_png.mp4"
            run_cmd([
                "ffmpeg", "-y", "-v", "error", "-loop", "1",
                "-i", str(intro_png),
                "-t", f"{intro_duration:.3f}",
                "-vf", f"scale={video_width}:{video_height}:flags=lanczos:force_original_aspect_ratio=decrease,pad={video_width}:{video_height}:(ow-iw)/2:(oh-ih)/2:color=white,fps=30",
                *get_h264_encoder_args(quality="high"),
                "-pix_fmt", "yuv420p",
                str(intro_vid)
            ], "ffmpeg:intro_from_png")
            v_label = add_video_input(intro_vid, "intro_v")
            video_segments.append(v_label)
        else:
            # Black video
            intro_vid = work_dir / "intro_black.mp4"
            run_cmd([
                "ffmpeg", "-y", "-v", "error", "-f", "lavfi",
                "-i", f"color=black:size={video_width}x{video_height}:rate=30",
                "-t", f"{intro_duration:.3f}",
                *get_h264_encoder_args(quality="high"),
                "-pix_fmt", "yuv420p",
                str(intro_vid)
            ], "ffmpeg:intro_black")
            v_label = add_video_input(intro_vid, "intro_v")
            video_segments.append(v_label)

        if intro_audio:
            a_label = add_audio_input(intro_audio, "intro_a")
            audio_segments.append(a_label)
        else:
            # Silent audio
            a_label = f"[silence_a{len(audio_segments)}]"
            filter_parts.append(f"anullsrc=r=48000:cl=stereo,atrim=0:{intro_duration:.3f}{a_label}")
            audio_segments.append(a_label)

    # Main content (screen recording sliced by scenes)
    # We need to slice the raw recording per scene
    main_video_segments: list[str] = []
    main_audio_segments: list[str] = []

    raw_vid_label = add_video_input(raw_screen_video, "raw_v")
    raw_aud_label = add_audio_input(raw_screen_video, "raw_a") if intro_audio is None else None  # Screen recording may not have audio

    # Actually, the screen recording has no audio (we add VO separately)
    # So we just slice the video
    for i, sc in enumerate(scenes):
        seg_start = sc.start_sec
        seg_dur = max(0.5, sc.end_sec - seg_start) if sc.end_sec > seg_start else sc.audio_duration + sc.spec.post_pause_sec
        target_dur = max(seg_dur, sc.audio_duration + sc.spec.post_pause_sec)

        seg_vid = work_dir / f"scene_{i:02d}_video.mp4"
        run_cmd([
            "ffmpeg", "-y", "-v", "error",
            "-ss", f"{seg_start:.3f}",
            "-t", f"{seg_dur:.3f}",
            "-i", str(raw_screen_video),
            "-vf", f"scale={video_width}:{video_height}:flags=lanczos:force_original_aspect_ratio=decrease,pad={video_width}:{video_height}:(ow-iw)/2:(oh-ih)/2:color=white,fps=30",
            *get_h264_encoder_args(quality="high"),
            "-an",
            str(seg_vid),
        ], f"ffmpeg:scene_slice:{sc.spec.id}")

        v_label = add_video_input(seg_vid, f"sc{i}_v")
        main_video_segments.append(v_label)

        # Audio for this scene will be added in master_audio_timeline
        # Here we just need silent placeholder
        a_label = f"[silence_sc{i}]"
        filter_parts.append(f"anullsrc=r=48000:cl=stereo,atrim=0:{target_dur:.3f}{a_label}")
        main_audio_segments.append(a_label)

    video_segments.extend(main_video_segments)
    audio_segments.extend(main_audio_segments)

    # Outro
    if outro_duration > 0:
        if outro_video:
            v_label = add_video_input(outro_video, "outro_v")
            video_segments.append(v_label)
        elif outro_png:
            outro_vid = work_dir / "outro_from_png.mp4"
            run_cmd([
                "ffmpeg", "-y", "-v", "error", "-loop", "1",
                "-i", str(outro_png),
                "-t", f"{outro_duration:.3f}",
                "-vf", f"scale={video_width}:{video_height}:flags=lanczos:force_original_aspect_ratio=decrease,pad={video_width}:{video_height}:(ow-iw)/2:(oh-ih)/2:color=white,fps=30",
                *get_h264_encoder_args(quality="high"),
                "-pix_fmt", "yuv420p",
                str(outro_vid)
            ], "ffmpeg:outro_from_png")
            v_label = add_video_input(outro_vid, "outro_v")
            video_segments.append(v_label)
        else:
            outro_vid = work_dir / "outro_black.mp4"
            run_cmd([
                "ffmpeg", "-y", "-v", "error", "-f", "lavfi",
                "-i", f"color=black:size={video_width}x{video_height}:rate=30",
                "-t", f"{outro_duration:.3f}",
                *get_h264_encoder_args(quality="high"),
                "-pix_fmt", "yuv420p",
                str(outro_vid)
            ], "ffmpeg:outro_black")
            v_label = add_video_input(outro_vid, "outro_v")
            video_segments.append(v_label)

        if outro_audio:
            a_label = add_audio_input(outro_audio, "outro_a")
            audio_segments.append(a_label)
        else:
            a_label = f"[silence_outro]"
            filter_parts.append(f"anullsrc=r=48000:cl=stereo,atrim=0:{outro_duration:.3f}{a_label}")
            audio_segments.append(a_label)

    # Concatenate video
    concat_v = "".join(video_segments)
    filter_parts.append(f"{concat_v}concat=n={len(video_segments)}:v=1:a=0[video_concat]")

    # Concatenate audio (placeholder - real audio mixed in master_audio_timeline)
    concat_a = "".join(audio_segments)
    filter_parts.append(f"{concat_a}concat=n={len(audio_segments)}:v=0:a=1[audio_concat]")

    # Build final command - we output video only, audio will be mixed separately
    temp_video = work_dir / "concat_video_only.mp4"
    cmd = [
        "ffmpeg", "-y", "-v", "error",
    ]
    for f in input_files:
        cmd.extend(["-i", f])
    cmd.extend([
        "-filter_complex", ";".join(filter_parts),
        "-map", "[video_concat]",
        *get_h264_encoder_args(quality="high"),
        "-pix_fmt", "yuv420p",
        str(temp_video),
    ])
    run_cmd(cmd, "ffmpeg:concat_video")

    # Calculate durations
    intro_dur = intro_duration
    main_dur = sum(max(0.5, sc.end_sec - sc.start_sec) if sc.end_sec > sc.start_sec else sc.audio_duration + sc.spec.post_pause_sec for sc in scenes)
    outro_start = intro_dur + main_dur
    total_dur = outro_start + outro_duration

    # Move temp video to final location (will be replaced by mux_video_and_audio with proper audio)
    import shutil
    shutil.move(str(temp_video), str(out_mp4))

    return AssemblyResultLocal(
        intro_duration=intro_dur,
        main_duration=main_dur,
        outro_start=outro_start,
        total_duration=total_dur,
    )