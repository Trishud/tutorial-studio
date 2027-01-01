"""HyperFrames rendering backend."""

from tutorial_studio.hyperframes.compiler import (
    compile_and_render_hyperframes,
    render_thumbnail_with_hyperframes,
    slice_playwright_recording,
)
from tutorial_studio.hyperframes.motion import TimedPhraseGroup, align_groups_to_words, resolve_surface_tokens
from tutorial_studio.hyperframes.templates import (
    LAUNCH_VISUAL_TYPES,
    render_brand_lockup_template,
    render_feature_spotlight_template,
    render_kinetic_hook_template,
    render_stat_beat_template,
)
from tutorial_studio.hyperframes.transitions import build_transition_tweens, normalize_transition, resolve_scene_transitions
from tutorial_studio.hyperframes.types import HyperFramesBuildResult, HyperFramesSceneInput

__all__ = [
    "HyperFramesBuildResult",
    "HyperFramesSceneInput",
    "compile_and_render_hyperframes",
    "render_thumbnail_with_hyperframes",
    "slice_playwright_recording",
    "LAUNCH_VISUAL_TYPES",
    "render_kinetic_hook_template",
    "render_stat_beat_template",
    "render_feature_spotlight_template",
    "render_brand_lockup_template",
    "build_transition_tweens",
    "normalize_transition",
    "resolve_scene_transitions",
    "TimedPhraseGroup",
    "align_groups_to_words",
    "resolve_surface_tokens",
]