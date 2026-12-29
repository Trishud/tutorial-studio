#!/usr/bin/env python3
"""Reusable HyperFrames launch-film and Shorts templates.

Templates (re-exports showcase templates from ``hf_showcase_templates``):
- ``kinetic_hook``: Voice-synced masked baseline rise / weight-drop hero hook.
- ``stat_beat``: Single focal metric with integer-safe count-up & accent bar.
- ``feature_spotlight``: Clip-path window reveal + pan/zoom + callout badge.
- ``brand_lockup``: Crisp architectural closing wordmark / logo + CTA lockup.
"""

from __future__ import annotations

import html as html_lib
import re
from typing import Any

from engine import BrandTheme
from hf_motion import (
    align_groups_to_words,
    build_idle_drift_tween,
    build_kinetic_css,
    build_kinetic_headline,
    resolve_surface_tokens,
)
from hf_showcase_templates import (
    render_brand_lockup_template,
    render_feature_spotlight_template,
)
from hf_transitions import build_transition_tweens, wrap_hf_template

__all__ = [
    "LAUNCH_VISUAL_TYPES",
    "render_brand_lockup_template",
    "render_feature_spotlight_template",
    "render_kinetic_hook_template",
    "render_stat_beat_template",
]

LAUNCH_VISUAL_TYPES: tuple[str, ...] = (
    "kinetic_hook",
    "stat_beat",
    "feature_spotlight",
    "brand_lockup",
)


def _parse_counter_target(raw_value: str) -> tuple[float, int, str, str] | None:
    """Parse prefix/number/suffix (e.g. '<40' or '99.9%') for crisp numeric count-up."""
    m = re.fullmatch(r"([^\d\-]*)(-?\d+(?:\.\d+)?)(.*)", raw_value.strip())
    if not m:
        return None
    prefix, num_str, suffix = m.groups()
    decimals = len(num_str.split(".")[1]) if "." in num_str else 0
    return float(num_str), decimals, prefix, suffix


def render_kinetic_hook_template(
    comp_id: str,
    *,
    brand: BrandTheme,
    width: int,
    height: int,
    duration: float,
    scene: Any,
    trans_in: str,
    trans_out: str,
    background_image_rel: str | None = None,
) -> str:
    """Voice-synced hero hook with masked baseline word rises or weight drops."""
    esc = html_lib.escape
    vis: dict[str, Any] = scene.visual or {}
    tokens = resolve_surface_tokens(vis, brand, default_theme=str(vis.get("theme") or "dark"))
    is_vertical = height > width

    headline_raw = str(vis.get("headline") or scene.title)
    accent_text = str(vis.get("accent_text") or "")
    mark_text = str(vis.get("mark") or "")
    mark_kind = str(vis.get("mark_kind") or "highlight")
    k_style = str(vis.get("kinetic_style") or "rise_line")
    split_mode = "phrase" if (k_style == "weight_phrase" or "|" in headline_raw) else "words"
    groups = align_groups_to_words(
        headline_raw,
        audio_duration=float(scene.audio_duration or duration),
        word_timestamps=getattr(scene, "word_timestamps", None),
        audio_offset=float(getattr(scene, "audio_offset", 0.0)),
        split_mode=split_mode,
        accent_text=accent_text,
        mark_text=mark_text,
    )

    exit_line_at = max(1.0, duration - 0.34) if vis.get("line_exit") == "mask_up" else None
    hl_html, hl_tweens = build_kinetic_headline(
        comp_id,
        groups,
        tokens,
        style=k_style,
        mark_kind=mark_kind,
        exit_at=exit_line_at,
    )

    show_brand = bool(vis.get("show_brand", True))
    sub_text = str(vis.get("subtitle") or scene.subtitle or "").strip()
    footer_text = str(vis.get("footer") or scene.footer or "").strip()
    h1_size = 78 if (is_vertical and len(headline_raw) <= 28) else (66 if is_vertical else 96)
    sub_size = 28 if is_vertical else 34
    pad = "96px 132px" if is_vertical else "84px 128px"

    bg_html = ""
    bg_css = f"background: {tokens.bg};"
    bg_tween: list[str] = []
    if background_image_rel:
        bg_html = (
            f'<img id="{comp_id}-bg" class="kh-bg" src="{esc(background_image_rel)}" alt="" />'
            f'<div class="kh-scrim"></div>'
        )
        bg_css = "background: #020617;"
        bg_tween.append(build_idle_drift_tween(f"#{comp_id}-bg", duration, scale_from=1.0, scale_to=1.06, y_to=-8))

    brand_html = ""
    if show_brand:
        chip_label = esc(str(vis.get("badge") or brand.name))
        brand_html = (
            f'<div id="{comp_id}-brand" class="kh-brand">'
            f'<span class="kh-dot">{esc(brand.logo_letter)}</span>'
            f'<span>{chip_label}</span>'
            f"</div>"
        )

    sub_html = f'<p id="{comp_id}-sub" class="kh-sub">{esc(sub_text)}</p>' if sub_text else ""
    foot_html = f'<div id="{comp_id}-foot" class="kh-foot">{esc(footer_text)}</div>' if footer_text else ""

    css = f"""
    #root {{ {bg_css} color: {tokens.ink}; }}
    .kh-grid {{
      position: absolute; inset: 0; pointer-events: none;
      background-image:
        linear-gradient({tokens.grid_line} 1px, transparent 1px),
        linear-gradient(90deg, {tokens.grid_line} 1px, transparent 1px);
      background-size: 96px 96px;
    }}
    .kh-bg {{ position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; z-index: 0; }}
    .kh-scrim {{
      position: absolute; inset: 0; z-index: 1;
      background: linear-gradient(180deg, rgba(11,17,32,0.70) 0%, rgba(11,17,32,0.82) 100%);
    }}
    .kh-inner {{
      position: relative; z-index: 2; width: 100%; max-width: {820 if is_vertical else 1560}px;
      padding: {pad}; display: flex; flex-direction: column; align-items: center; gap: {34 if is_vertical else 30}px;
    }}
    .kh-brand {{
      display: inline-flex; align-items: center; gap: 14px;
      padding: 10px 22px 10px 12px; border-radius: 999px;
      background: {tokens.surface}; border: 1.5px solid {tokens.border};
      font-size: 24px; font-weight: 700; color: {tokens.ink};
    }}
    .kh-dot {{
      width: 34px; height: 34px; border-radius: 10px; background: {tokens.accent};
      color: {tokens.accent_ink}; display: flex; align-items: center; justify-content: center;
      font-size: 20px; font-weight: 800;
    }}
    .kh-title {{
      font-size: {h1_size}px; font-weight: 700; line-height: 1.12;
      letter-spacing: -0.032em; color: {tokens.ink}; margin: 0;
    }}
    .kh-rule {{
      width: {160 if is_vertical else 220}px; height: 6px; border-radius: 999px;
      background: {tokens.accent}; transform-origin: center center;
    }}
    .kh-sub {{
      font-size: {sub_size}px; font-weight: 500; line-height: 1.4;
      color: {tokens.muted}; text-align: center; max-width: {740 if is_vertical else 1120}px; margin: 0;
    }}
    .kh-foot {{ font-size: 24px; font-weight: 600; color: {tokens.muted}; letter-spacing: 0.01em; }}
    .kh-prog {{
      position: absolute; left: 0; right: 0; bottom: 0; height: 6px;
      background: {tokens.accent}; transform-origin: left center; z-index: 5;
    }}
    {build_kinetic_css(k_style, tokens)}
"""

    body = f"""
      {bg_html}
      <div class="kh-grid"></div>
      <div id="{comp_id}-inner" class="kh-inner">
        {brand_html}
        <h1 class="kh-title kt-line">{hl_html}</h1>
        <div id="{comp_id}-rule" class="kh-rule"></div>
        {sub_html}
        {foot_html}
      </div>
      <div id="{comp_id}-prog" class="kh-prog"></div>
"""

    tweens = [
        *bg_tween,
        build_idle_drift_tween(f"#{comp_id}-inner", duration, scale_from=1.0, scale_to=1.024, y_to=-6),
        f'.fromTo("#{comp_id}-rule", {{ scaleX: 0 }}, {{ scaleX: 1, duration: 0.48, ease: "expo.out" }}, 0.16)',
        f'.fromTo("#{comp_id}-prog", {{ scaleX: 0 }}, {{ scaleX: 1, duration: {duration:.3f}, ease: "none" }}, 0)',
    ]
    if show_brand:
        tweens.append(
            f'.fromTo("#{comp_id}-brand", {{ opacity: 0, y: 16 }}, {{ opacity: 1, y: 0, duration: 0.34, ease: "expo.out" }}, 0.04)'
        )
    tweens.extend(hl_tweens)
    if sub_text:
        sub_at = round(min(max(0.35, duration * 0.35), (groups[-1].start + 0.18) if groups else 0.45), 3)
        tweens.append(
            f'.fromTo("#{comp_id}-sub", {{ opacity: 0, y: 18 }}, {{ opacity: 1, y: 0, duration: 0.38, ease: "expo.out" }}, {sub_at:.3f})'
        )
    if footer_text:
        tweens.append(
            f'.fromTo("#{comp_id}-foot", {{ opacity: 0, y: 12 }}, {{ opacity: 1, y: 0, duration: 0.32, ease: "expo.out" }}, 0.28)'
        )
    tweens.extend(
        build_transition_tweens(
            f"#{comp_id}-stage", duration, trans_in=trans_in, trans_out=trans_out, width=width, height=height
        )
    )
    return wrap_hf_template(comp_id, width, height, css, body, tweens)


def render_stat_beat_template(
    comp_id: str,
    *,
    brand: BrandTheme,
    width: int,
    height: int,
    duration: float,
    scene: Any,
    trans_in: str,
    trans_out: str,
) -> str:
    """Single focal metric with clean integer/decimal count-up and context line."""
    esc = html_lib.escape
    vis: dict[str, Any] = scene.visual or {}
    tokens = resolve_surface_tokens(vis, brand, default_theme=str(vis.get("theme") or "dark"))
    is_vertical = height > width

    raw_value = str(vis.get("value") or vis.get("metric") or scene.title)
    unit = str(vis.get("unit") or "")
    label = str(vis.get("label") or scene.subtitle or "")
    delta = str(vis.get("delta") or "")
    note = str(vis.get("note") or "")
    animate_count = bool(vis.get("count_up", True))

    val_size = 172 if is_vertical else 210
    lbl_size = 42 if is_vertical else 52
    pad = "88px 128px" if is_vertical else "80px 128px"

    parsed = _parse_counter_target(raw_value) if animate_count else None
    count_js = ""
    pre_js = ""
    if parsed is not None:
        target_num, decimals, prefix, suffix = parsed
        start_num = float(vis.get("count_from", 0))
        val_display = f"{prefix}{start_num:.{decimals}f}{suffix}" if decimals else f"{prefix}{int(round(start_num))}{suffix}"
        pre_js = f"const {comp_id}_cnt = {{ n: {start_num} }};"
        count_js = (
            f'.fromTo({comp_id}_cnt, '
            f'{{ n: {start_num} }}, '
            f'{{ n: {target_num}, duration: 0.78, ease: "expo.out", '
            f'onUpdate: function() {{ '
            f'const el = document.getElementById("{comp_id}-num"); '
            f'if (el) el.textContent = {prefix!r} + ({comp_id}_cnt.n).toFixed({decimals}) + {suffix!r}; '
            f'}} }}, 0.14)'
        )
    else:
        val_display = raw_value

    delta_html = f'<div id="{comp_id}-delta" class="sb-delta">{esc(delta)}</div>' if delta else ""
    note_html = f'<p id="{comp_id}-note" class="sb-note">{esc(note)}</p>' if note else ""
    unit_html = f'<span class="sb-unit">{esc(unit)}</span>' if unit else ""

    css = f"""
    #root {{ background: {tokens.bg}; color: {tokens.ink}; }}
    .sb-card {{
      position: relative; width: 100%; max-width: {820 if is_vertical else 1440}px;
      padding: {pad}; display: flex; flex-direction: column; align-items: center; text-align: center;
      gap: 26px;
    }}
    .sb-metric {{
      display: inline-flex; align-items: baseline; justify-content: center; gap: 12px;
      font-variant-numeric: tabular-nums;
    }}
    .sb-num {{
      font-size: {val_size}px; font-weight: 800; line-height: 0.96;
      letter-spacing: -0.045em; color: {tokens.ink};
    }}
    .sb-unit {{ font-size: {int(val_size * 0.42)}px; font-weight: 700; color: {tokens.accent}; letter-spacing: -0.02em; }}
    .sb-bar-track {{
      width: {420 if is_vertical else 540}px; height: 8px; border-radius: 999px;
      background: {tokens.border}; overflow: hidden;
    }}
    .sb-bar-fill {{ width: 100%; height: 100%; background: {tokens.accent}; transform-origin: left center; }}
    .sb-label {{
      font-size: {lbl_size}px; font-weight: 700; line-height: 1.18;
      letter-spacing: -0.025em; color: {tokens.ink}; margin: 0; max-width: 1120px;
    }}
    .sb-delta {{
      display: inline-block; padding: 12px 26px; border-radius: 999px;
      background: {tokens.accent}; color: {tokens.accent_ink};
      font-size: 26px; font-weight: 700;
    }}
    .sb-note {{ font-size: 28px; font-weight: 500; line-height: 1.4; color: {tokens.muted}; max-width: 960px; margin: 0; }}
    .sb-mask {{ display: inline-block; overflow: hidden; padding: 0.04em 0 0.12em; }}
    .sb-mask > * {{ display: inline-block; }}
"""

    body = f"""
      <div id="{comp_id}-card" class="sb-card">
        <div class="sb-metric">
          <span class="sb-mask"><span id="{comp_id}-num" class="sb-num">{esc(val_display)}</span></span>
          {unit_html}
        </div>
        <div class="sb-bar-track"><div id="{comp_id}-bar" class="sb-bar-fill"></div></div>
        <h2 class="sb-label"><span class="sb-mask"><span id="{comp_id}-lbl">{esc(label)}</span></span></h2>
        {delta_html}
        {note_html}
      </div>
"""

    tweens = [
        build_idle_drift_tween(f"#{comp_id}-card", duration, scale_from=1.0, scale_to=1.028, y_to=-6),
        f'.fromTo("#{comp_id}-num", {{ yPercent: 108 }}, {{ yPercent: 0, duration: 0.48, ease: "expo.out" }}, 0.06)',
        f'.fromTo("#{comp_id}-bar", {{ scaleX: 0 }}, {{ scaleX: 1, duration: 0.62, ease: "expo.out" }}, 0.16)',
        f'.fromTo("#{comp_id}-lbl", {{ yPercent: 112 }}, {{ yPercent: 0, duration: 0.44, ease: "expo.out" }}, 0.24)',
    ]
    if count_js:
        tweens.append(count_js)
    if delta:
        tweens.append(
            f'.fromTo("#{comp_id}-delta", {{ scale: 0.88, opacity: 0 }}, {{ scale: 1, opacity: 1, duration: 0.34, ease: "expo.out" }}, 0.46)'
        )
    if note:
        tweens.append(
            f'.fromTo("#{comp_id}-note", {{ y: 16, opacity: 0 }}, {{ y: 0, opacity: 1, duration: 0.36, ease: "expo.out" }}, 0.54)'
        )
    tweens.extend(
        build_transition_tweens(
            f"#{comp_id}-stage", duration, trans_in=trans_in, trans_out=trans_out, width=width, height=height
        )
    )
    return wrap_hf_template(comp_id, width, height, css, body, tweens, pre_js=pre_js)
