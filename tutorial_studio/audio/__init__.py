"""Audio processing modules for Tutorial Studio."""

from tutorial_studio.audio.mastering import master_audio_timeline, mux_video_and_audio
from tutorial_studio.audio.sfx import SUPPORTED_SFX, ensure_procedural_sfx, resolve_scene_sfx
from tutorial_studio.audio.bgm import SUPPORTED_BGM_PRESETS, ensure_procedural_bgm
from tutorial_studio.audio.lipsync import extract_mouth_cues
from tutorial_studio.audio.captions import (
    extract_word_timestamps_whisper,
    build_karaoke_cues_from_words,
    build_karaoke_timeline,
    write_srt_and_chapters,
    burn_captions_on_video,
)

__all__ = [
    "SUPPORTED_SFX",
    "ensure_procedural_sfx",
    "resolve_scene_sfx",
    "extract_mouth_cues",
    "master_audio_timeline",
    "mux_video_and_audio",
    "extract_word_timestamps_whisper",
    "build_karaoke_cues_from_words",
    "build_karaoke_timeline",
    "write_srt_and_chapters",
    "burn_captions_on_video",
]