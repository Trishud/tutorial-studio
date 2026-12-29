#!/usr/bin/env python3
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

from engine import BrandTheme, _validate_css_color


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
    accent = _validate_css_color(str(vis.get("accent_color") or brand.accent_color), "#2563eb")
    accent_dark = _validate_css_color(brand.accent_dark, "#1d4ed8")
    accent_ink = pick_contrast_ink(accent)
    mode = str(vis.get("theme") or default_theme).strip().lower()

    if mode == "light":
        return SurfaceTokens(
            mode="light",
            bg="#f8fafc",
            surface="#ffffff",
            border="#cbd5e1",
            ink="#0f172a",
            muted="#334155",
            accent=accent,
            accent_dark=accent_dark,
            accent_ink=accent_ink,
            grid_line="rgba(15, 23, 42, 0.05)",
        )
    if mode == "accent":
        ink = pick_contrast_ink(accent)
        muted = "rgba(15, 23, 42, 0.86)" if ink == "#0f172a" else "rgba(248, 250, 252, 0.88)"
        return SurfaceTokens(
            mode="accent",
            bg=accent,
            surface="rgba(255, 255, 255, 0.14)" if ink == "#ffffff" else "rgba(15, 23, 42, 0.08)",
            border="rgba(255, 255, 255, 0.30)" if ink == "#ffffff" else "rgba(15, 23, 42, 0.22)",
            ink=ink,
            muted=muted,
            accent=ink,
            accent_dark=accent_dark,
            accent_ink=accent,
            grid_line="rgba(255, 255, 255, 0.08)" if ink == "#ffffff" else "rgba(15, 23, 42, 0.08)",
        )
    return SurfaceTokens(
        mode="dark",
        bg="#0b1120",
        surface="#111827",
        border="rgba(148, 163, 184, 0.26)",
        ink="#f8fafc",
        muted="#cbd5e1",
        accent=accent,
        accent_dark=accent_dark,
        accent_ink=accent_ink,
        grid_line="rgba(148, 163, 184, 0.07)",
    )


def _norm_token(token: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", token.lower())


def _split_display_groups(raw_text: str, *, mode: str = "words") -> list[str]:
    """Split headline text into explicit '|' groups or individual words."""
    cleaned = " ".join(raw_text.strip().split())
    if not cleaned:
        return []
    if "|" in cleaned:
        groups = [" ".join(part.strip().split()) for part in cleaned.split("|")]
        return [g for g in groups if g]
    words = cleaned.split(" ")
    if mode == "phrase" and len(words) > 4:
        chunks: list[str] = []
        idx = 0
        while idx < len(words):
            step = 2 if (len(words) - idx) != 3 else 3
            chunks.append(" ".join(words[idx : idx + step]))
            idx += step
        return chunks
    return words


def _phrase_token_flags(groups: list[str], target_phrase: str) -> list[bool]:
    """Mark groups containing the first contiguous token match of target_phrase."""
    flags = [False] * len(groups)
    t_tokens = [_norm_token(tok) for tok in target_phrase.split() if _norm_token(tok)]
    if not t_tokens or not groups:
        return flags
    flat: list[tuple[str, int]] = []
    for g_idx, grp in enumerate(groups):
        for tok in grp.split():
            nt = _norm_token(tok)
            if nt:
                flat.append((nt, g_idx))
    span = len(t_tokens)
    for i in range(len(flat) - span + 1):
        if all(flat[i + k][0] == t_tokens[k] for k in range(span)):
            for k in range(span):
                flags[flat[i + k][1]] = True
            return flags
    return flags


def align_groups_to_words(
    text: str,
    *,
    audio_duration: float,
    word_timestamps: list[dict[str, Any]] | None = None,
    audio_offset: float = 0.0,
    split_mode: str = "words",
    accent_text: str = "",
    mark_text: str = "",
    lead_in: float = 0.08,
    max_window: float | None = None,
) -> list[TimedPhraseGroup]:
    """Align display words/groups to TTS word timestamps with proportional fallback.

    Accepts Whisper-style ``[{"word": str, "start": float, "end": float}, ...]``
    timestamps measured relative to the audio clip start. When unavailable or
    unmatched, falls back deterministically to character-weighted cadence.
    """
    groups = _split_display_groups(text, mode=split_mode)
    if not groups:
        return []

    accent_flags = _phrase_token_flags(groups, accent_text)
    mark_flags = _phrase_token_flags(groups, mark_text)

    effective_dur = max(0.35, float(audio_duration or 1.6))
    if max_window is not None:
        effective_dur = min(effective_dur, max(0.35, max_window))
    win_start = max(0.0, float(audio_offset) + lead_in)
    win_end = max(win_start + 0.30, float(audio_offset) + effective_dur - 0.08)

    # Attempt monotonic matching against Whisper word timestamps when present.
    matched_times: list[tuple[float, float] | None] = [None] * len(groups)
    if word_timestamps:
        norm_ts = [
            (_norm_token(str(item.get("word", ""))), float(item.get("start", 0.0)), float(item.get("end", 0.0)))
            for item in word_timestamps
            if _norm_token(str(item.get("word", "")))
        ]
        cursor = 0
        for g_idx, grp in enumerate(groups):
            parts = [_norm_token(p) for p in grp.split() if _norm_token(p)]
            if not parts:
                continue
            first_match: float | None = None
            last_end: float | None = None
            scan = cursor
            for target in parts:
                found_at = None
                for pos in range(scan, min(len(norm_ts), scan + 8)):
                    cand, c_start, c_end = norm_ts[pos]
                    if cand == target or (len(target) >= 3 and (cand.startswith(target) or target.startswith(cand))):
                        found_at = (pos, c_start, c_end)
                        break
                if found_at is not None:
                    pos, c_start, c_end = found_at
                    if first_match is None:
                        first_match = c_start
                    last_end = max(c_start + 0.08, c_end)
                    scan = pos + 1
            if first_match is not None and last_end is not None:
                st = max(win_start, min(win_end - 0.05, float(audio_offset) + first_match))
                en = max(st + 0.08, min(win_end + 0.15, float(audio_offset) + last_end))
                matched_times[g_idx] = (st, en)
                cursor = scan

    # Fill missing timings proportionally between known anchors (or full window).
    weights = [max(2, len(_norm_token(g))) for g in groups]
    total_w = float(sum(weights))
    span = win_end - win_start
    resolved: list[tuple[float, float]] = []
    acc_w = 0.0
    prev_start = win_start - 0.04
    for idx, w in enumerate(weights):
        prop_start = win_start + span * (acc_w / total_w)
        prop_end = win_start + span * ((acc_w + w) / total_w)
        acc_w += w
        item = matched_times[idx]
        if item is not None:
            st = max(prev_start + 0.04, item[0])
            en = max(st + 0.08, item[1])
        else:
            st = max(prev_start + 0.04, prop_start)
            en = max(st + 0.08, prop_end)
        st = min(st, max(win_start, win_end - 0.04))
        en = max(st + 0.08, en)
        resolved.append((round(st, 3), round(en, 3)))
        prev_start = st

    return [
        TimedPhraseGroup(
            text=grp,
            start=st,
            end=en,
            is_accent=accent_flags[idx],
            is_marked=mark_flags[idx],
        )
        for idx, (grp, (st, en)) in enumerate(zip(groups, resolved))
    ]


def build_kinetic_css(style: str, tokens: SurfaceTokens) -> str:
    """Shared CSS rules for masked baseline rises, weight drops, and highlight sweeps."""
    base = f"""
    .kt-line {{
      display: flex; flex-wrap: wrap; justify-content: center; align-items: baseline;
      gap: 0.14em 0.28em; text-align: center;
    }}
    .kt-mask {{
      display: inline-block; overflow: hidden; vertical-align: top;
      padding: 0.06em 0.04em 0.16em 0.04em;
      margin: -0.06em -0.04em -0.16em -0.04em;
    }}
    .kt-word {{
      display: inline-block; will-change: transform, color;
    }}
    .kt-word.is-accent {{ color: {tokens.accent}; }}
    .kt-hl-wrap {{
      position: relative; display: inline-block; padding: 0.02em 0.14em;
      border-radius: 0.16em; isolation: isolate;
    }}
    .kt-hl-wrap > .kt-word {{ position: relative; z-index: 1; }}
    .kt-hl-bg {{
      position: absolute; inset: 0; border-radius: 0.14em;
      background: {tokens.accent}; z-index: 0;
      clip-path: inset(0% 100% 0% 0%);
      will-change: clip-path;
    }}
    .kt-ul-wrap {{ position: relative; display: inline-block; }}
    .kt-ul-bar {{
      position: absolute; left: 0; right: 0; bottom: 0.02em; height: 0.09em;
      border-radius: 999px; background: {tokens.accent};
      clip-path: inset(0% 100% 0% 0%);
      will-change: clip-path;
    }}
"""
    if style == "weight_phrase":
        return base + "\n    .kt-word { transform-origin: center bottom; }\n"
    return base


def build_kinetic_headline(
    comp_id: str,
    groups: list[TimedPhraseGroup],
    tokens: SurfaceTokens,
    *,
    style: str = "rise_line",
    mark_kind: str = "highlight",
    exit_at: float | None = None,
) -> tuple[str, list[str]]:
    """Render HTML markup + GSAP fromTo tweens for a kinetic headline line."""
    esc = html_lib.escape
    spans: list[str] = []
    tweens: list[str] = []
    eff_style = style if style in ("rise_line", "weight_phrase") else "rise_line"
    eff_mark = "underline" if mark_kind == "underline" else "highlight"

    for idx, grp in enumerate(groups, start=1):
        wid = f"{comp_id}-kw-{idx}"
        cls = "kt-word is-accent" if (grp.is_accent and not grp.is_marked) else "kt-word"
        inner = f'<span id="{wid}" class="{cls}">{esc(grp.text)}</span>'

        if grp.is_marked:
            mid = f"{comp_id}-km-{idx}"
            if eff_mark == "underline":
                inner = f'<span class="kt-ul-wrap">{inner}<span id="{mid}" class="kt-ul-bar"></span></span>'
            else:
                inner = f'<span class="kt-hl-wrap"><span id="{mid}" class="kt-hl-bg"></span>{inner}</span>'

        spans.append(f'<span class="kt-mask">{inner}</span>')

        if eff_style == "weight_phrase":
            tweens.append(
                f'.fromTo("#{wid}", '
                f'{{ yPercent: 28, scale: 1.15, opacity: 0.01 }}, '
                f'{{ yPercent: 0, scale: 1, opacity: 1, duration: 0.30, ease: "expo.out" }}, '
                f'{grp.start:.3f})'
            )
        else:
            # Cinetic RiseLine: clean baseline mask rise with zero opacity fade.
            tweens.append(
                f'.fromTo("#{wid}", '
                f'{{ yPercent: 118 }}, '
                f'{{ yPercent: 0, duration: 0.42, ease: "expo.out" }}, '
                f'{grp.start:.3f})'
            )

        if grp.is_marked:
            mid = f"{comp_id}-km-{idx}"
            mark_at = round(grp.start + 0.14, 3)
            tweens.append(
                f'.fromTo("#{mid}", '
                f'{{ clipPath: "inset(0% 100% 0% 0%)" }}, '
                f'{{ clipPath: "inset(0% 0% 0% 0%)", duration: 0.36, ease: "power3.inOut" }}, '
                f'{mark_at:.3f})'
            )
            if eff_mark == "highlight":
                tweens.append(
                    f'.fromTo("#{wid}", '
                    f'{{ color: "{tokens.ink}" }}, '
                    f'{{ color: "{tokens.accent_ink}", duration: 0.22, ease: "power2.out", immediateRender: false }}, '
                    f'{mark_at + 0.08:.3f})'
                )

        if exit_at is not None:
            stagger_exit = round(exit_at + (len(groups) - idx) * 0.025, 3)
            tweens.append(
                f'.fromTo("#{wid}", '
                f'{{ yPercent: 0 }}, '
                f'{{ yPercent: -120, duration: 0.24, ease: "power3.in", immediateRender: false }}, '
                f'{stagger_exit:.3f})'
            )

    return "".join(spans), tweens


def build_idle_drift_tween(
    selector: str,
    duration: float,
    *,
    scale_from: float = 1.0,
    scale_to: float = 1.028,
    y_to: float = -6.0,
) -> str:
    """Continuous subtle camera creep so held beats remain alive without dead holds."""
    return (
        f'.fromTo("{selector}", '
        f'{{ scale: {scale_from:.4f}, y: 0 }}, '
        f'{{ scale: {scale_to:.4f}, y: {y_to:.1f}, duration: {max(0.5, duration):.3f}, ease: "none" }}, '
        f'0)'
    )
