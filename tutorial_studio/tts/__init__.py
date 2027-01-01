"""TTS (Text-to-Speech) providers for Tutorial Studio."""

from tutorial_studio.tts.base import TTSProvider, TTSProviderFactory
from tutorial_studio.tts.kokoro import KokoroTTSProvider
from tutorial_studio.tts.qwen3 import Qwen3TTSProvider
from tutorial_studio.tts.edge import EdgeTTSProvider
from tutorial_studio.tts.cache import (
    apply_pronunciation,
    synthesize_all_narration,
    synthesize_single_clip,
)

# Register providers
TTSProviderFactory.register("kokoro", KokoroTTSProvider)
TTSProviderFactory.register("qwen3", Qwen3TTSProvider)
TTSProviderFactory.register("edge", EdgeTTSProvider)

# Default voices
DEFAULT_KOKORO_VOICE = "af_heart"
DEFAULT_EDGE_EN_VOICE = "en-IN-NeerjaExpressiveNeural"
DEFAULT_EDGE_HI_VOICE = "hi-IN-SwaraNeural"

KOKORO_VOICES = KokoroTTSProvider().get_available_voices()
EDGE_VOICES = EdgeTTSProvider().get_available_voices()

__all__ = [
    "TTSProvider",
    "TTSProviderFactory",
    "KokoroTTSProvider",
    "Qwen3TTSProvider",
    "EdgeTTSProvider",
    "apply_pronunciation",
    "synthesize_all_narration",
    "synthesize_single_clip",
    "DEFAULT_KOKORO_VOICE",
    "DEFAULT_EDGE_EN_VOICE",
    "DEFAULT_EDGE_HI_VOICE",
    "KOKORO_VOICES",
    "EDGE_VOICES",
]