"""Pydantic configuration models for Tutorial Studio.

Replaces ad-hoc dict handling with validated, typed configuration.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Callable, Literal

from pydantic import BaseModel, Field, field_validator, model_validator


class BrandTheme(BaseModel):
    """Visual theme for overlays, cards, and thumbnails."""

    name: str = "Product Studio"
    tagline: str = "Product Walkthrough"
    logo_letter: str = "P"
    logo_path: str = ""
    accent_color: str = "#2563eb"
    accent_dark: str = "#1d4ed8"
    website: str = "https://example.com"

    @field_validator("accent_color", "accent_dark")
    @classmethod
    def _validate_css_color(cls, v: str) -> str:
        import re
        _CSS_COLOR_RE = re.compile(
            r"^(#[0-9a-fA-F]{3,8}|(?:rgb|rgba|hsl|hsla)\([0-9.,%\s/]+\)|[a-zA-Z]{3,24})$"
        )
        if not _CSS_COLOR_RE.match(v.strip()):
            raise ValueError(f"Invalid CSS color: {v!r}")
        return v.strip()

    @field_validator("logo_letter")
    @classmethod
    def _single_char(cls, v: str) -> str:
        v = v.strip()
        if not v:
            return "P"
        return v[0].upper()


class AudioConfig(BaseModel):
    """TTS and audio mastering configuration."""

    provider: Literal["kokoro", "qwen3", "edge"] = "kokoro"
    voice: str = "af_heart"
    speed: float = 1.0
    bgm: str | None = None
    pronunciation: dict[str, str] = Field(default_factory=dict)
    instruct: str | None = None  # For Qwen3-TTS


class YouTubeConfig(BaseModel):
    """YouTube metadata for generated description/chapters file."""

    title: str = ""
    description: str = ""
    tags: str = ""
    intro_label: str = "Introduction"
    outro_label: str = "Summary"


class AuthConfig(BaseModel):
    """Optional authenticated recording configuration."""

    login_url: str
    email_selector: str
    password_selector: str
    submit_selector: str
    email: str = ""
    password: str = ""
    wait_url_not_contains: str | None = None


class CardConfig(BaseModel):
    """Shared configuration for intro/outro/thumbnail cards."""

    eyebrow: str = ""
    title: str
    subtitle: str = ""
    pills: list[str] = Field(default_factory=list)
    footer: str | None = None
    narration: str = ""
    composition: str | None = None  # Path to custom HyperFrames composition
    visual: dict[str, Any] | None = None  # HyperFrames visual template config
    poster: dict[str, str] | str | None = None  # Orientation-specific background images
    image: dict[str, str] | str | None = None  # Alias for poster

    @model_validator(mode="after")
    def _check_required(self) -> CardConfig:
        if not self.title.strip():
            raise ValueError("title is required")
        if not self.narration.strip():
            raise ValueError("narration is required")
        return self


class IntroConfig(CardConfig):
    """Intro card configuration."""

    eyebrow: str = "Product Walkthrough"


class OutroConfig(CardConfig):
    """Outro card configuration."""

    eyebrow: str = "Get Started"


class ThumbnailConfig(CardConfig):
    """Thumbnail card configuration (narration not required)."""

    narration: str = ""
    eyebrow: str = ""
    pills: list[str] = Field(default_factory=lambda: ["1080p Live Demo"])

    @model_validator(mode="after")
    def _thumbnail_narration_optional(self) -> ThumbnailConfig:
        # Thumbnail doesn't require narration
        return self


class SceneVisualConfig(BaseModel):
    """HyperFrames visual template configuration for a scene."""

    type: str = "card"  # card, kinetic_hook, stat_beat, feature_spotlight, brand_lockup, hero_kpi, ui_focus, split_cards, cta, browser_frame
    # All other fields are template-specific and passed through as-is
    # We use extra="allow" to accept arbitrary template parameters
    model_config = {"extra": "allow"}


class SceneStep(BaseModel):
    """Single declarative browser automation step."""

    # Using a discriminated union would be ideal, but Pydantic v2 doesn't support
    # inline discriminated unions easily. We'll validate in the loader.
    model_config = {"extra": "allow"}


class SceneSpec(BaseModel):
    """A single scene in the tutorial storyboard."""

    id: str = ""
    chapter_num: str = ""
    title: str
    subtitle: str = ""
    narration: str
    post_pause_sec: float = 0.65
    steps: list[dict[str, Any]] = Field(default_factory=list)
    composition: str | None = None
    visual: SceneVisualConfig | dict[str, Any] | None = None
    eyebrow: str = ""
    pills: list[str] = Field(default_factory=list)
    footer: str | None = None
    # Per-scene voice / TTS overrides (unlocks multi-character dialogue)
    provider: Literal["kokoro", "qwen3", "edge"] | None = None
    voice: str | None = None
    speed: float | None = None
    instruct: str | None = None
    # Per-scene sound effects: [{"name": "boing", "at": 0.4, "volume": 0.6}] or {"path": "..."}
    sfx: list[dict[str, Any]] = Field(default_factory=list)
    action: Any = Field(default=None, exclude=True)

    model_config = {"arbitrary_types_allowed": True}

    @field_validator("visual", mode="before")
    @classmethod
    def _coerce_visual(cls, v: Any) -> Any:
        if isinstance(v, dict):
            return SceneVisualConfig(**v)
        return v


class HyperFramesConfig(BaseModel):
    """HyperFrames renderer settings."""

    quality: Literal["draft", "looks", "delivery"] = "looks"
    chroma_subsampling: str = "420"
    workers: int | None = None
    gpu: bool = True
    motion_blur: bool = False
    bin: str | None = None  # Explicit hyperframes binary path
    transition: str = "smoothleft"


class Storyboard(BaseModel):
    """Complete tutorial storyboard configuration."""

    slug: str = ""
    base_url: str = ""
    output_dir: str = "./tutorial_output"
    renderer: Literal["playwright", "hyperframes"] = "playwright"
    orientation: Literal["horizontal", "vertical", "both"] = "horizontal"
    burn_captions: bool = False
    caption_style: Literal["pill", "karaoke"] = "pill"
    fps: int = 30
    hyperframes: HyperFramesConfig = Field(default_factory=HyperFramesConfig)
    fail_on_api_error: bool = True
    api_error_pattern: str = "/api/"
    wait_until: Literal["load", "domcontentloaded", "networkidle", "commit"] = "load"
    timeout_ms: int = 15000
    transition: str = "smoothleft"
    transition_dur: float = 0.6
    animated_cards: bool = True

    brand: BrandTheme = Field(default_factory=BrandTheme)
    audio: AudioConfig = Field(default_factory=AudioConfig)
    youtube: YouTubeConfig = Field(default_factory=YouTubeConfig)
    auth: AuthConfig | None = None
    intro: IntroConfig | None = None
    outro: OutroConfig | None = None
    thumbnail: ThumbnailConfig | None = None
    scenes: list[SceneSpec]

    @model_validator(mode="after")
    def _validate_scenes(self) -> Storyboard:
        if not self.scenes:
            raise ValueError("At least one scene is required")
        seen_ids: set[str] = set()
        for idx, sc in enumerate(self.scenes, start=1):
            sc_id = sc.id or f"{idx:02d}_scene"
            # Sanitize like the original code
            import re
            clean = re.sub(r"[^a-zA-Z0-9_-]+", "_", sc_id.strip()).strip("_")
            clean = clean or f"{idx:02d}_scene"
            if clean in seen_ids:
                raise ValueError(f"Duplicate scene id after sanitization: {clean!r}")
            seen_ids.add(clean)
            sc.id = clean
            if not sc.chapter_num:
                sc.chapter_num = f"{idx:02d}"
        return self

    @model_validator(mode="after")
    def _validate_base_url(self) -> Storyboard:
        needs_browser = any(sc.steps for sc in self.scenes) or self.auth is not None
        if needs_browser and not self.base_url and self.renderer == "playwright":
            raise ValueError("base_url is required when scenes have steps or auth is configured")
        return self


# Type alias for the action callable used in the old engine
# We keep this for backward compatibility during migration
SceneAction = Callable[["StudioPage"], None]


class RecordedScene(BaseModel):
    """A scene that has been recorded/rendered with timing info."""

    spec: SceneSpec
    audio_path: Path
    audio_duration: float
    start_sec: float = 0.0
    end_sec: float = 0.0

    model_config = {"arbitrary_types_allowed": True}


class AssemblyResult(BaseModel):
    """Result of video assembly."""

    intro_duration: float
    main_duration: float
    outro_start: float
    total_duration: float


# Forward reference for StudioPage (defined in playwright/studio_page.py)
class StudioPage:  # type: ignore[no-redef]
    pass