"""Tutorial Studio — Declarative YouTube tutorial recorder & local TTS studio."""

__version__ = "0.2.0"

# Re-export key public API for backward compatibility
from tutorial_studio.config import (
    BrandTheme,
    AudioConfig,
    YouTubeConfig,
    AuthConfig,
    IntroConfig,
    OutroConfig,
    SceneSpec,
    Storyboard,
)
from tutorial_studio.storyboard.loader import load_storyboard, validate_storyboard
from tutorial_studio.commands.build import build_storyboard
from tutorial_studio.commands.tts import synthesize_clip
from tutorial_studio.commands.voices import list_voices

__all__ = [
    "__version__",
    "BrandTheme",
    "AudioConfig",
    "YouTubeConfig",
    "AuthConfig",
    "IntroConfig",
    "OutroConfig",
    "SceneSpec",
    "Storyboard",
    "load_storyboard",
    "validate_storyboard",
    "build_storyboard",
    "synthesize_clip",
    "list_voices",
]