"""Captions: SRT generation, Whisper alignment, karaoke cues."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

from tutorial_studio.config import AssemblyResult, BrandTheme, RecordedScene
from tutorial_studio.utils.ffmpeg import run_cmd, probe_duration


DEFAULT_WHISPER_MODEL = "mlx-community/whisper-large-v3-turbo"


def extract_word_timestamps_whisper(
    audio_path: Path,
    *,
    model_id: str = DEFAULT_WHISPER_MODEL,
    cache_dir: Path | None = None,
) -> list[dict[str, Any]]:
    """Extract word-level timestamps using mlx-whisper (with SHA-256 JSON sidecar cache)."""
    if not audio_path.exists():
        return []
    try:
        import mlx_whisper  # type: ignore[import-not-found]
    except ImportError:
        return []

    digest = hashlib.sha256(audio_path.read_bytes() + model_id.encode("utf-8")).hexdigest()[:16]
    cache_file = (cache_dir or audio_path.parent) / f"{audio_path.stem}.words.{digest}.json"
    if cache_file.exists():
        try:
            data = json.loads(cache_file.read_text(encoding="utf-8"))
            if isinstance(data, list):
                return data
        except Exception:
            pass

    result = mlx_whisper.transcribe(
        str(audio_path),
        path_or_hf_repo=model_id,
        word_timestamps=True,
        verbose=False,
    )
    words: list[dict[str, Any]] = []
    for seg in result.get("segments") or []:
        for w in seg.get("words") or []:
            tok = str(w.get("word") or "").strip()
            if not tok:
                continue
            start_s = float(w.get("start", 0.0))
            end_s = float(w.get("end", start_s + 0.1))
            if end_s <= start_s:
                end_s = start_s + 0.08
            words.append({"word": tok, "start": start_s, "end": end_s})

    try:
        tmp = cache_file.with_suffix(".tmp")
        tmp.write_text(json.dumps(words), encoding="utf-8")
        tmp.replace(cache_file)
    except Exception:
        pass
    return words


def build_karaoke_cues_from_words(
    words: list[dict[str, Any]],
    *,
    offset_sec: float = 0.0,
    max_words_per_cue: int = 5,
    max_chars_per_cue: int = 34,
) -> list[dict[str, Any]]:
    """Group word timestamps into active-word karaoke caption frames."""
    if not words:
        return []
    groups: list[list[dict[str, Any]]] = []
    cur: list[dict[str, Any]] = []
    cur_chars = 0
    for w in words:
        tok = str(w["word"]).strip()
        if not tok:
            continue
        add_len = len(tok) + (1 if cur else 0)
        if cur and (len(cur) >= max_words_per_cue or cur_chars + add_len > max_chars_per_cue):
            groups.append(cur)
            cur = []
            cur_chars = 0
        cur.append(w)
        cur_chars += len(tok) + (1 if len(cur) > 1 else 0)
        if tok.endswith((".", "!", "?", "।")) and len(cur) >= 2:
            groups.append(cur)
            cur = []
            cur_chars = 0
    if cur:
        groups.append(cur)

    frames: list[dict[str, Any]] = []
    for grp in groups:
        grp_texts = [str(x["word"]).strip() for x in grp]
        for idx, item in enumerate(grp):
            start_s = offset_sec + float(item["start"])
            if idx + 1 < len(grp):
                end_s = offset_sec + max(float(item["end"]), float(grp[idx + 1]["start"]))
            else:
                end_s = offset_sec + float(item["end"]) + 0.06
            if end_s <= start_s:
                end_s = start_s + 0.08
            frames.append(
                {
                    "start": start_s,
                    "end": end_s,
                    "words": grp_texts,
                    "active_idx": idx,
                }
            )
    # Clamp consecutive frames so no two karaoke pills ever overlap visually.
    for i in range(len(frames) - 1):
        nxt_start = float(frames[i + 1]["start"])
        if float(frames[i]["end"]) > nxt_start:
            frames[i]["end"] = max(float(frames[i]["start"]) + 0.02, nxt_start)
    return frames


def build_karaoke_timeline(
    *,
    intro_audio: Path | None,
    intro_duration: float,
    outro_audio: Path | None,
    outro_start: float,
    outro_duration: float,
    scenes: list[RecordedScene],
    cache_dir: Path | None = None,
    model_id: str = DEFAULT_WHISPER_MODEL,
) -> list[dict[str, Any]]:
    """Build combined word-level karaoke cues for intro, scenes, and outro via mlx-whisper."""
    all_frames: list[dict[str, Any]] = []
    if intro_audio is not None and intro_duration > 0:
        w = extract_word_timestamps_whisper(intro_audio, model_id=model_id, cache_dir=cache_dir)
        all_frames.extend(build_karaoke_cues_from_words(w, offset_sec=0.30))
    for sc in scenes:
        w = extract_word_timestamps_whisper(sc.audio_path, model_id=model_id, cache_dir=cache_dir)
        all_frames.extend(build_karaoke_cues_from_words(w, offset_sec=intro_duration + sc.start_sec))
    if outro_audio is not None and outro_duration > 0:
        w = extract_word_timestamps_whisper(outro_audio, model_id=model_id, cache_dir=cache_dir)
        all_frames.extend(build_karaoke_cues_from_words(w, offset_sec=outro_start + 0.30))
    return all_frames


def format_srt_time(seconds: float) -> str:
    """Format seconds as SRT timestamp (HH:MM:SS,mmm)."""
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    millis = int(round((seconds - int(seconds)) * 1000))
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"


def write_srt_and_chapters(
    out_srt: Path,
    out_desc: Path,
    *,
    brand: BrandTheme,
    video_title: str,
    description_body: str,
    tags: str,
    intro_narration: str | None,
    intro_duration: float,
    intro_audio_duration: float | None,
    outro_narration: str | None,
    outro_start: float,
    outro_duration: float,
    outro_audio_duration: float | None,
    scenes: list[RecordedScene],
    intro_label: str = "Introduction",
    outro_label: str = "Summary",
) -> list[dict[str, Any]]:
    """Write .srt subtitles and YouTube chapters/description file. Returns SRT cues for burning."""
    out_srt.parent.mkdir(parents=True, exist_ok=True)
    out_desc.parent.mkdir(parents=True, exist_ok=True)

    cues: list[dict[str, Any]] = []
    cue_idx = 1

    def add_cue(text: str, start: float, end: float) -> None:
        nonlocal cue_idx
        cues.append({"index": cue_idx, "start": start, "end": end, "text": text})
        cue_idx += 1

    # Intro
    if intro_narration and intro_duration > 0:
        add_cue(intro_narration, 0.0, intro_duration)

    # Scenes
    for sc in scenes:
        add_cue(sc.spec.narration, intro_duration + sc.start_sec, intro_duration + sc.end_sec)

    # Outro
    if outro_narration and outro_duration > 0:
        add_cue(outro_narration, outro_start, outro_start + outro_duration)

    # Write SRT
    srt_lines = []
    for c in cues:
        srt_lines.append(str(c["index"]))
        srt_lines.append(f"{format_srt_time(c['start'])} --> {format_srt_time(c['end'])}")
        srt_lines.append(c["text"])
        srt_lines.append("")
    out_srt.write_text("\n".join(srt_lines), encoding="utf-8")

    # Write YouTube description + chapters
    chap_lines = []
    t = 0.0
    if intro_narration and intro_duration > 0:
        chap_lines.append(f"{format_srt_time(t)} {intro_label}")
        t += intro_duration
    for sc in scenes:
        chap_lines.append(f"{format_srt_time(intro_duration + sc.start_sec)} {sc.spec.chapter_num}. {sc.spec.title}")
    if outro_narration and outro_duration > 0:
        chap_lines.append(f"{format_srt_time(outro_start)} {outro_label}")

    desc_parts = [
        video_title,
        "",
        description_body,
        "",
        "CHAPTERS:",
        *chap_lines,
        "",
        "TAGS:",
        tags,
        "",
        f"Produced with Tutorial Studio — {brand.website}",
    ]
    out_desc.write_text("\n".join(desc_parts), encoding="utf-8")

    return cues


def burn_captions_on_video(
    in_video: Path,
    cues: list[dict[str, Any]],
    out_video: Path,
    *,
    width: int,
    height: int,
    work_dir: Path,
    brand: BrandTheme,
    caption_style: str = "pill",
    karaoke_cues: list[dict[str, Any]] | None = None,
) -> None:
    """Burn captions onto video using FFmpeg drawtext (pill) or karaoke overlay."""
    work_dir.mkdir(parents=True, exist_ok=True)

    if caption_style == "karaoke" and karaoke_cues:
        # Karaoke: generate ASS subtitle file with per-word highlighting
        _burn_karaoke_captions(in_video, out_video, karaoke_cues, width, height, work_dir, brand)
    else:
        # Pill style: simple centered captions
        _burn_pill_captions(in_video, out_video, cues, width, height, work_dir, brand)


def _burn_pill_captions(
    in_video: Path,
    out_video: Path,
    cues: list[dict[str, Any]],
    width: int,
    height: int,
    work_dir: Path,
    brand: BrandTheme,
) -> None:
    """Burn pill-style captions using FFmpeg drawtext."""
    # Generate ASS file for pill captions
    ass_path = work_dir / "captions_pill.ass"
    _write_pill_ass(ass_path, cues, width, height, brand)

    run_cmd(
        [
            "ffmpeg", "-y", "-v", "error",
            "-i", str(in_video),
            "-vf", f"ass={ass_path}",
            *get_h264_encoder_args(quality="high"),
            "-c:a", "copy",
            str(out_video),
        ],
        "ffmpeg:burn_pill_captions",
    )


def _burn_karaoke_captions(
    in_video: Path,
    out_video: Path,
    karaoke_cues: list[dict[str, Any]],
    width: int,
    height: int,
    work_dir: Path,
    brand: BrandTheme,
) -> None:
    """Burn karaoke-style captions using FFmpeg with ASS."""
    ass_path = work_dir / "captions_karaoke.ass"
    _write_karaoke_ass(ass_path, karaoke_cues, width, height, brand)

    run_cmd(
        [
            "ffmpeg", "-y", "-v", "error",
            "-i", str(in_video),
            "-vf", f"ass={ass_path}",
            *get_h264_encoder_args(quality="high"),
            "-c:a", "copy",
            str(out_video),
        ],
        "ffmpeg:burn_karaoke_captions",
    )


def _write_pill_ass(
    ass_path: Path,
    cues: list[dict[str, Any]],
    width: int,
    height: int,
    brand: BrandTheme,
) -> None:
    """Write ASS subtitle file for pill-style captions."""
    accent = brand.accent_color
    accent_dark = brand.accent_dark
    is_vertical = height > width

    # ASS header
    lines = [
        "[Script Info]",
        "Title: Tutorial Studio Captions",
        "ScriptType: v4.00+",
        f"PlayResX: {width}",
        f"PlayResY: {height}",
        "WrapStyle: 0",
        "ScaledBorderAndShadow: yes",
        "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        f"Style: Pill,Inter,{28 if is_vertical else 32},&H00FFFFFF,&H000000FF,&H{accent_dark[1:]}FF,&H80000000,1,0,0,0,100,100,0,0,1,2,0,2,20,20,40,1",
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]

    for c in cues:
        start = _ass_time(c["start"])
        end = _ass_time(c["end"])
        text = c["text"].replace("\n", "\\N")
        lines.append(f"Dialogue: 0,{start},{end},Pill,,0,0,0,,{text}")

    ass_path.write_text("\n".join(lines), encoding="utf-8")


def _write_karaoke_ass(
    ass_path: Path,
    karaoke_cues: list[dict[str, Any]],
    width: int,
    height: int,
    brand: BrandTheme,
) -> None:
    """Write ASS subtitle file for karaoke-style (active word highlight) captions."""
    accent = brand.accent_color
    accent_dark = brand.accent_dark
    is_vertical = height > width
    font_size = 28 if is_vertical else 32

    # ASS header with karaoke style
    lines = [
        "[Script Info]",
        "Title: Tutorial Studio Karaoke Captions",
        "ScriptType: v4.00+",
        f"PlayResX: {width}",
        f"PlayResY: {height}",
        "WrapStyle: 0",
        "ScaledBorderAndShadow: yes",
        "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        f"Style: Karaoke,Inter,{font_size},&H00FFFFFF,&H000000FF,&H{accent_dark[1:]}FF,&H80000000,1,0,0,0,100,100,0,0,1,2,0,2,20,20,40,1",
        f"Style: KaraokeActive,Inter,{font_size},&H{accent[1:]}FF,&H000000FF,&H{accent_dark[1:]}FF,&H80000000,1,0,0,0,100,100,0,0,1,2,0,2,20,20,40,1",
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]

    for cue in karaoke_cues:
        start = _ass_time(cue["start"])
        end = _ass_time(cue["end"])
        words = cue["words"]
        active_idx = cue["active_idx"]

        # Build karaoke inline tags
        parts = []
        for i, w in enumerate(words):
            if i == active_idx:
                parts.append(r"{\rKaraokeActive}" + w)
            else:
                parts.append(r"{\rKaraoke}" + w)
        text = " ".join(parts)

        lines.append(f"Dialogue: 0,{start},{end},Karaoke,,0,0,0,,{text}")

    ass_path.write_text("\n".join(lines), encoding="utf-8")


def _ass_time(seconds: float) -> str:
    """Format seconds as ASS timestamp (H:MM:SS.cc)."""
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = seconds % 60
    return f"{hours}:{minutes:02d}:{secs:05.2f}"