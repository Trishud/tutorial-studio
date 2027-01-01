"""Kinetic typography and voice-synced timing helpers for HyperFrames.

Adapts pure HTML/CSS/GSAP equivalents of MIT-licensed motion-design patterns
(masked baseline word rises, spoken-group weight drops, clip-path highlight
sweeps, and continuous subtle camera drift) with zero heavy imaging deps.
"""

from __future__ import annotations

import html as html_lib
import re
from dataclasses import dataclass
from typing import Any

from tutorial_studio.config import BrandTheme
from tutorial_studio.utils.color import validate_css_color


@dataclass(frozen=True)
class TimedPhraseGroup:
    """Single word or spoken group with resolved scene-relative timing."""

    text: str
    start: float
    end: float
    is_accent: bool = False
    is_marked: bool = False


@dataclass(frozen=True)
class SurfaceTokens:
    """High-contrast flat editorial surface tokens for launch templates."""

    mode: str
    bg: str
    surface: str
    border: str
    ink: str
    muted: str
    accent: str
    accent_dark: str
    accent_ink: str
    grid_line: str


def _hex_to_rgb(color: str) -> tuple[int, int, int] | None:
    raw = color.strip().lstrip("#")
    if len(raw) == 3:
        raw = "".join(ch * 2 for ch in raw)
    if len(raw) != 6 or not re.fullmatch(r"[0-9a-fA-F]{6}", raw):
        return None
    return int(raw[0:2], 16), int(raw[2:4], 16), int(raw[4:6], 16)


def pick_contrast_ink(bg_color: str, *, dark: str = "#0f172a", light: str = "#ffffff") -> str:
    """Return dark or light ink with stronger WCAG relative luminance contrast."""
    rgb = _hex_to_rgb(bg_color)
    if rgb is None:
        return light

    def _chan(c: int) -> float:
        s = c / 255.0
        return s / 12.92 if s <= 0.03928 else ((s + 0.055) / 1.055) ** 2.4

    r, g, b = rgb
    lum = 0.2126 * _chan(r) + 0.7152 * _chan(g) + 0.0722 * _chan(b)
    return dark if lum > 0.42 else light


def resolve_surface_tokens(vis: dict[str, Any], brand: BrandTheme, *, default_theme: str = "dark") -> SurfaceTokens:
    """Build flat, high-contrast color tokens without muddy default gradients."""
    accent = validate_css_color(str(vis.get("accent_color") or brand.accent_color), "#2563eb")
    accent_dark = validate_css_color(brand.accent_dark, "#1d4ed8")
    accent_ink = pick_contrast_ink(accent)
    mode = str(vis.get("theme") or default_theme).strip().lower()

    if mode == "light":
        return SurfaceTokens(
            mode="light",
            bg="#f8fafc",
            surface="#ffffff",
            border="#e2e8f0",
            ink="#0f172a",
            muted="#64748b",
            accent=accent,
            accent_dark=accent_dark,
            accent_ink=accent_ink,
            grid_line="#e2e8f0",
        )
    if mode == "accent":
        return SurfaceTokens(
            mode="accent",
            bg=f"radial-gradient(circle at 50% 50%, color-mix(in srgb, {accent} 15%, #0f172a) 0%, #0f172a 100%)",
            surface="rgba(15, 23, 42, 0.8)",
            border=f"color-mix(in srgb, {accent} 40%, transparent)",
            ink="#ffffff",
            muted="#94a3b8",
            accent=accent,
            accent_dark=accent_dark,
            accent_ink=accent_ink,
            grid_line=f"color-mix(in srgb, {accent} 30%, transparent)",
        )
    # dark (default)
    return SurfaceTokens(
        mode="dark",
        bg="#0f172a",
        surface="#1e293b",
        border="#334155",
        ink="#ffffff",
        muted="#94a3b8",
        accent=accent,
        accent_dark=accent_dark,
        accent_ink=accent_ink,
        grid_line="#334155",
    )


def align_groups_to_words(
    headline: str,
    *,
    audio_duration: float,
    word_timestamps: list[dict[str, Any]] | None,
    mark_text: str | None = None,
    mark_kind: str = "highlight",
) -> list[TimedPhraseGroup]:
    """Align `|`-separated groups to Whisper word timestamps; fallback to even spacing."""
    # Split by | for explicit groups, then by words
    raw_groups = [g.strip() for g in headline.split("|") if g.strip()]
    if not raw_groups:
        raw_groups = [headline.strip()]

    # If no explicit groups and no word_timestamps, split each word as its own group
    if len(raw_groups) == 1 and not word_timestamps:
        words = raw_groups[0].split()
        if len(words) > 1:
            raw_groups = words

    if word_timestamps:
        # Flatten words
        words = [(w["word"].strip(), w["start"], w["end"]) for w in word_timestamps if w["word"].strip()]
        if words:
            groups: list[TimedPhraseGroup] = []
            word_idx = 0
            for grp in raw_groups:
                grp_words = grp.split()
                if not grp_words:
                    continue
                start = words[word_idx][1]
                end = words[min(word_idx + len(grp_words) - 1, len(words) - 1)][2]
                is_accent = False
                is_marked = False
                if mark_text and mark_text in grp:
                    is_marked = True
                groups.append(TimedPhraseGroup(
                    text=grp,
                    start=start,
                    end=end,
                    is_accent=is_accent,
                    is_marked=is_marked,
                ))
                word_idx += len(grp_words)
            return groups

    # Fallback: even spacing
    n = len(raw_groups)
    if n == 0:
        return []
    dur = audio_duration / n
    return [
        TimedPhraseGroup(
            text=g,
            start=i * dur,
            end=(i + 1) * dur,
            is_marked=bool(mark_text and mark_text in g),
        )
        for i, g in enumerate(raw_groups)
    ]