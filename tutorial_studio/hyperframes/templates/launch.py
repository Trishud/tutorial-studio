"""Launch film & Shorts visual templates for HyperFrames.

Includes:
- kinetic_hook: voice-synced masked baseline word rises / spoken-group weight drops
- stat_beat: single focal metric with crisp numeric count-up
- feature_spotlight: clip-path window reveal + zoom + callout
- brand_lockup: flat architectural closing lockup
"""

from __future__ import annotations

import html as html_lib
from typing import Any

from tutorial_studio.config import BrandTheme
from tutorial_studio.hyperframes.types import HyperFramesSceneInput

LAUNCH_VISUAL_TYPES = {
    "kinetic_hook",
    "stat_beat",
    "feature_spotlight",
    "brand_lockup",
}


def _esc(s: str) -> str:
    return html_lib.escape(str(s))


def render_kinetic_hook_template(
    comp_id: str,
    *,
    brand: BrandTheme,
    width: int,
    height: int,
    duration: float,
    scene: HyperFramesSceneInput,
    trans_in: str = "none",
    trans_out: str = "none",
    background_image_rel: str | None = None,
) -> str:
    """Voice-synced kinetic typography hook.

    Visual config (scene.visual):
    - text: str (required) — full narration text
    - accent_text: str — phrase to highlight in accent color
    - mark: str — "|" separated groups for weight_phrase mode
    - mark_kind: "highlight" | "underline" — highlight style
    - line_exit: "mask_up" | "fade" — how lines exit
    - voice_sync: bool — enable word-level sync (requires word_timestamps)
    - theme: "dark" | "light" | "accent"
    """
    esc = _esc
    vis = scene.visual or {}
    accent = brand.accent_color
    accent_dark = brand.accent_dark
    is_vertical = height > width

    text = str(vis.get("text") or scene.title)
    accent_phrase = str(vis.get("accent_text") or "")
    mark = str(vis.get("mark") or "")
    mark_kind = str(vis.get("mark_kind") or "highlight")
    line_exit = str(vis.get("line_exit") or "mask_up")
    voice_sync = bool(vis.get("voice_sync", True))
    theme = str(vis.get("theme") or "dark")

    # Build word groups from mark separators or auto-split
    if mark:
        groups = [g.strip() for g in mark.split("|") if g.strip()]
    else:
        # Auto-split into ~8 word groups
        words = text.split()
        groups = [" ".join(words[i:i+8]) for i in range(0, len(words), 8)]

    # Colors per theme
    if theme == "dark":
        bg = "#0f172a"
        fg = "#ffffff"
        mute = "#64748b"
    elif theme == "light":
        bg = "#ffffff"
        fg = "#0f172a"
        mute = "#64748b"
    else:  # accent
        bg = f"radial-gradient(circle at 50% 50%, color-mix(in srgb, {accent} 15%, #0f172a) 0%, #0f172a 100%)"
        fg = "#ffffff"
        mute = "#94a3b8"

    fade_out_at = max(0.3, duration - 0.35)

    # Build GSAP timeline for each group
    group_elements = []
    group_tweens = []
    y_start = -((len(groups) - 1) * 1.2) / 2 * 100  # Center vertically

    for idx, group in enumerate(groups):
        gid = f"{comp_id}-group-{idx}"
        y_pos = y_start + idx * 120

        # Highlight accent phrase
        if accent_phrase and accent_phrase in group:
            parts = group.split(accent_phrase, 1)
            group_html = f'{esc(parts[0])}<span class="accent">{esc(accent_phrase)}</span>{esc(parts[1])}'
        else:
            group_html = esc(group)

        group_elements.append(
            f'<div id="{gid}" class="kinetic-group" style="transform: translateY({y_pos}px);">{group_html}</div>'
        )

        # Entrance animation
        if voice_sync and scene.word_timestamps:
            # Word-level sync would be handled by HyperFrames data attributes
            # For now, use staggered entrance
            t_at = idx * 0.35
        else:
            t_at = idx * 0.35

        group_tweens.append(
            f'.fromTo("#{gid}", {{ opacity: 0, y: 40 }}, {{ opacity: 1, y: 0, duration: 0.6, ease: "power3.out" }}, {t_at:.2f})'
        )

        # Exit animation
        if line_exit == "mask_up":
            exit_tween = (
                f'.fromTo("#{gid}", {{ opacity: 1, clipPath: "inset(0 0 0 0)" }}, '
                f'{{ opacity: 0, clipPath: "inset(100% 0 0 0)", duration: 0.4, ease: "power2.in" }}, {fade_out_at - 0.1:.2f})'
            )
        else:
            exit_tween = (
                f'.fromTo("#{gid}", {{ opacity: 1 }}, {{ opacity: 0, duration: 0.3, ease: "power2.in" }}, {fade_out_at:.2f})'
            )
        group_tweens.append(exit_tween)

    return f"""<template>
  <style>
    #root {{
      position: absolute; inset: 0;
      background: {bg};
      display: flex; flex-direction: column; align-items: center; justify-content: center;
      font-family: Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      color: {fg}; text-align: center; overflow: hidden;
    }}
    .kinetic-group {{
      position: absolute; left: 50%; top: 50%;
      transform: translate(-50%, -50%);
      font-size: {56 if is_vertical else 72}px;
      font-weight: 800; line-height: 1.15; letter-spacing: -0.02em;
      white-space: nowrap; max-width: 90%;
    }}
    .kinetic-group .accent {{
      color: {accent};
      {f'text-decoration: underline; text-decoration-color: {accent}; text-decoration-thickness: 3px; text-underline-offset: 4px;' if mark_kind == "underline" else ''}
    }}
    .kinetic-group .word {{
      display: inline-block;
      will-change: transform, opacity;
    }}
  </style>

  <div id="root" data-composition-id="{comp_id}" data-width="{width}" data-height="{height}">
    {"".join(group_elements)}
  </div>

  <script>
    const tl = gsap.timeline({{ paused: true }});
    {"      ".join(group_tweens)}
    .fromTo("#root", {{ opacity: 1 }}, {{ opacity: 0, duration: 0.32, ease: "power2.in" }}, {fade_out_at:.2f});
    window.__timelines = window.__timelines || {{}};
    window.__timelines["{comp_id}"] = tl;
  </script>
</template>
"""


def render_stat_beat_template(
    comp_id: str,
    *,
    brand: BrandTheme,
    width: int,
    height: int,
    duration: float,
    scene: HyperFramesSceneInput,
    trans_in: str = "none",
    trans_out: str = "none",
) -> str:
    """Single focal metric with numeric count-up and accent progress bar."""
    esc = _esc
    vis = scene.visual or {}
    accent = brand.accent_color
    accent_dark = brand.accent_dark
    is_vertical = height > width

    value = str(vis.get("value") or "0")
    unit = str(vis.get("unit") or "")
    count_from = float(vis.get("count_from") or 0)
    label = str(vis.get("label") or scene.title)
    delta = vis.get("delta")
    note = str(vis.get("note") or "")
    theme = str(vis.get("theme") or "dark")

    if theme == "dark":
        bg = "#0f172a"
        fg = "#ffffff"
        mute = "#94a3b8"
        card_bg = "#1e293b"
        border = "#334155"
    elif theme == "light":
        bg = "#ffffff"
        fg = "#0f172a"
        mute = "#64748b"
        card_bg = "#f8fafc"
        border = "#e2e8f0"
    else:
        bg = f"radial-gradient(circle at 50% 50%, color-mix(in srgb, {accent} 15%, #0f172a) 0%, #0f172a 100%)"
        fg = "#ffffff"
        mute = "#94a3b8"
        card_bg = "rgba(15, 23, 42, 0.8)"
        border = f"color-mix(in srgb, {accent} 40%, transparent)"

    fade_out_at = max(0.3, duration - 0.35)

    # Count-up uses GSAP's onUpdate
    count_var = f"{comp_id}_count"

    return f"""<template>
  <style>
    #root {{
      position: absolute; inset: 0;
      background: {bg};
      display: flex; flex-direction: column; align-items: center; justify-content: center;
      font-family: Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      color: {fg}; text_align: center;
    }}
    .stat-badge {{
      display: inline-flex; align-items: center; gap: 10px;
      padding: 10px 22px; border_radius: 999px;
      background: {card_bg}; border: 1.5px solid {border};
      margin-bottom: 28px; font-size: 18px; font-weight: 600; color: {accent};
    }}
    .stat-value {{
      font-size: {72 if is_vertical else 96}px; font-weight: 800; line-height: 1;
      letter-spacing: -0.03em; color: {fg}; margin-bottom: 8px;
    }}
    .stat-unit {{ font-size: 28px; font-weight: 500; color: {accent}; margin-left: 4px; }}
    .stat-label {{
      font-size: 24px; font-weight: 500; color: {mute}; margin-bottom: 24px;
    }}
    .stat-progress {{
      width: 60%; max-width: 480px; height: 6px;
      background: {border}; border_radius: 3px; overflow: hidden;
    }}
    .stat-bar {{
      width: 0%; height: 100%; background: linear-gradient(90deg, {accent}, {accent_dark});
      border_radius: 3px;
    }}
    .stat-delta {{ margin-top: 16px; font-size: 20px; font-weight: 600; color: {accent}; }}
    .stat-note {{ margin-top: 8px; font-size: 18px; color: {mute}; }}
  </style>

  <div id="root" data-composition-id="{comp_id}" data-width="{width}" data-height="{height}">
    <div class="stat-badge">{esc(label)}</div>
    <div class="stat-value" id="{comp_id}-value"><span id="{comp_id}-num">0</span><span class="stat-unit">{esc(unit)}</span></div>
    <div class="stat-label">{esc(label)}</div>
    <div class="stat-progress"><div id="{comp_id}-bar" class="stat-bar"></div></div>
    {f'<div class="stat-delta" id="{comp_id}-delta">{esc(str(delta))}</div>' if delta else ''}
    {f'<div class="stat-note">{esc(note)}</div>' if note else ''}
  </div>

  <script>
    const {comp_id}_cnt = {{ val: {count_from} }};
    const tl = gsap.timeline({{ paused: true }});
    tl.fromTo(".stat-badge", {{ opacity: 0, y: 20 }}, {{ opacity: 1, y: 0, duration: 0.4, ease: "power3.out" }}, 0.05)
      .fromTo("#{comp_id}-value", {{ opacity: 0, scale: 0.8 }}, {{ opacity: 1, scale: 1, duration: 0.6, ease: "elastic.out(1, 0.5)" }}, 0.2)
      .to("#{comp_id}-bar", {{ width: "100%", duration: {duration * 0.6:.2f}, ease: "power2.out" }}, 0.3)
      .fromTo({comp_id}_cnt, {{ val: {count_from} }}, {{ val: {value}, duration: {duration * 0.6:.2f}, ease: "power2.out",
        onUpdate: function() {{
          document.getElementById("{comp_id}-num").textContent = Math.round({comp_id}_cnt.val);
        }} }}, 0.3)
      .fromTo("#root", {{ opacity: 1 }}, {{ opacity: 0, duration: 0.32, ease: "power2.in" }}, {fade_out_at:.2f});
    window.__timelines = window.__timelines || {{}};
    window.__timelines["{comp_id}"] = tl;
  </script>
</template>
"""


def render_feature_spotlight_template(
    comp_id: str,
    *,
    brand: BrandTheme,
    width: int,
    height: int,
    duration: float,
    scene: HyperFramesSceneInput,
    image_rel: str,
    trans_in: str = "none",
    trans_out: str = "none",
) -> str:
    """Clip-path window reveal around image with camera zoom and optional callout badge."""
    esc = _esc
    vis = scene.visual or {}
    accent = brand.accent_color
    accent_dark = brand.accent_dark
    is_vertical = height > width

    kicker = str(vis.get("kicker") or f"Chapter {scene.chapter_num}")
    headline = str(vis.get("headline") or scene.title)
    sub = str(vis.get("subtitle") or scene.subtitle or "")
    callout = vis.get("callout")
    fit = str(vis.get("fit") or ("contain" if is_vertical else "cover"))
    zoom = vis.get("zoom") or {}
    theme = str(vis.get("theme") or "dark")

    if theme == "dark":
        bg = "#0f172a"
        fg = "#ffffff"
        card_bg = "rgba(15, 23, 42, 0.9)"
        border = "rgba(148, 163, 184, 0.3)"
    else:
        bg = "#ffffff"
        fg = "#0f172a"
        card_bg = "rgba(255, 255, 255, 0.9)"
        border = "rgba(148, 163, 184, 0.3)"

    zoom_scale = float(zoom.get("scale", 1.2))
    zoom_x = int(zoom.get("x", 0))
    zoom_y = int(zoom.get("y", 0))
    zoom_at = float(zoom.get("at", min(1.0, duration * 0.3)))
    zoom_dur = float(zoom.get("duration", 1.5))

    fade_out_at = max(0.3, duration - 0.35)

    callout_html = ""
    callout_tween = ""
    if callout:
        callout_text = esc(str(callout.get("text", "")))
        callout_pos = callout.get("position", "top-right")
        callout_html = f'<div id="{comp_id}-callout" class="spotlight-callout">{callout_text}</div>'
        pos_styles = {
            "top-right": "top: 20px; right: 20px;",
            "top-left": "top: 20px; left: 20px;",
            "bottom-right": "bottom: 20px; right: 20px;",
            "bottom-left": "bottom: 20px; left: 20px;",
        }
        callout_tween = (
            f'.fromTo("#{comp_id}-callout", {{ opacity: 0, scale: 0.8 }}, {{ opacity: 1, scale: 1, duration: 0.4, ease: "power3.out" }}, {zoom_at + 0.3:.2f})'
        )

    return f"""<template>
  <style>
    #root {{
      position: absolute; inset: 0;
      background: {bg};
      display: flex; flex-direction: column; align-items: center; justify-content: center;
      font-family: Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      color: {fg}; text-align: center;
    }}
    .spotlight-kicker {{
      font-size: 18px; font-weight: 700; color: {accent};
      text-transform: uppercase; letter-spacing: 0.08em; margin-bottom: 8px;
    }}
    .spotlight-headline {{
      font-size: {42 if is_vertical else 52}px; font-weight: 800; line-height: 1.1;
      letter-spacing: -0.025em; max-width: 800px; margin-bottom: 16px;
    }}
    .spotlight-sub {{
      font-size: 22px; font-weight: 400; color: {accent if is_vertical else "#94a3b8"}; margin-bottom: 32px; max-width: 700px;
    }}
    .spotlight-frame {{
      position: relative; width: {720 if is_vertical else 1200}px; height: {1000 if is_vertical else 680}px;
      border-radius: 24px; overflow: hidden; border: 2px solid {border};
      box-shadow: 0 32px 80px rgba(0, 0, 0, 0.4);
    }}
    .spotlight-image {{
      width: 100%; height: 100%; object-fit: {fit}; object-position: center;
      transform-origin: 50% 50%;
    }}
    .spotlight-reveal {{
      position: absolute; inset: 0;
      background: {bg};
      clip-path: inset(50% 50% 50% 50%);
      transition: clip-path 0.8s cubic-bezier(0.22, 1, 0.36, 1);
    }}
    .spotlight-callout {{
      position: absolute; {pos_styles.get(callout.get("position", "top-right") if callout else "top-right", "top: 20px; right: 20px;")}
      padding: 12px 24px; border-radius: 999px;
      background: linear-gradient(135deg, {accent}, {accent_dark});
      color: #fff; font-size: 18px; font-weight: 700;
      box-shadow: 0 8px 24px color-mix(in srgb, {accent} 40%, transparent);
      z-index: 10;
    }}
  </style>

  <div id="root" data-composition-id="{comp_id}" data-width="{width}" data-height="{height}">
    <div class="spotlight-kicker">{esc(kicker)}</div>
    <h1 class="spotlight-headline">{esc(headline)}</h1>
    <p class="spotlight-sub">{esc(sub)}</p>
    <div class="spotlight-frame">
      <img id="{comp_id}-image" class="spotlight-image" src="{esc(image_rel)}" alt="" />
      <div id="{comp_id}-reveal" class="spotlight-reveal"></div>
      {callout_html}
    </div>
  </div>

  <script>
    const tl = gsap.timeline({{ paused: true }});
    tl.fromTo(".spotlight-kicker", {{ opacity: 0, y: 20 }}, {{ opacity: 1, y: 0, duration: 0.4, ease: "power3.out" }}, 0.05)
      .fromTo(".spotlight-headline", {{ opacity: 0, y: 28 }}, {{ opacity: 1, y: 0, duration: 0.5, ease: "power3.out" }}, 0.2)
      .fromTo(".spotlight-sub", {{ opacity: 0, y: 20 }}, {{ opacity: 1, y: 0, duration: 0.4, ease: "power3.out" }}, 0.4)
      .fromTo("#{comp_id}-reveal", {{ clipPath: "inset(50% 50% 50% 50%)" }}, {{ clipPath: "inset(0% 0% 0% 0%)", duration: 0.8, ease: "power3.out" }}, 0.3)
      .to("#{comp_id}-image", {{ scale: {zoom_scale:.2f}, x: {zoom_x}, y: {zoom_y}, duration: {zoom_dur:.2f}, ease: "power2.inOut" }}, {zoom_at:.2f})
      {callout_tween}
      .fromTo("#root", {{ opacity: 1 }}, {{ opacity: 0, duration: 0.32, ease: "power2.in" }}, {fade_out_at:.2f});
    window.__timelines = window.__timelines || {{}};
    window.__timelines["{comp_id}"] = tl;
  </script>
</template>
"""


def render_brand_lockup_template(
    comp_id: str,
    *,
    brand: BrandTheme,
    width: int,
    height: int,
    duration: float,
    scene: HyperFramesSceneInput,
    trans_in: str = "none",
    trans_out: str = "none",
    logo_image_rel: str | None = None,
) -> str:
    """Flat architectural closing lockup with monogram/logo, wordmark, headline, CTA."""
    esc = _esc
    vis = scene.visual or {}
    accent = brand.accent_color
    accent_dark = brand.accent_dark
    is_vertical = height > width

    headline = str(vis.get("headline") or scene.title)
    sub = str(vis.get("subtitle") or scene.subtitle or brand.tagline)
    cta_label = str(vis.get("cta_label") or "Get Started →")
    cta_url = str(vis.get("url") or scene.footer or brand.website)
    theme = str(vis.get("theme") or "dark")

    if theme == "dark":
        bg = "#0f172a"
        fg = "#ffffff"
        card_bg = "rgba(15, 23, 42, 0.8)"
    else:
        bg = "#ffffff"
        fg = "#0f172a"
        card_bg = "rgba(255, 255, 255, 0.9)"

    fade_out_at = max(0.3, duration - 0.35)

    logo_html = ""
    if logo_image_rel:
        logo_html = f'<img id="{comp_id}-logo" class="lockup-logo-img" src="{esc(logo_image_rel)}" alt="{esc(brand.name)}" />'
    else:
        logo_html = f'<div id="{comp_id}-logo" class="lockup-logo">{esc(brand.logo_letter)}</div>'

    return f"""<template>
  <style>
    #root {{
      position: absolute; inset: 0;
      background: {bg};
      display: flex; flex-direction: column; align-items: center; justify-content: center;
      font-family: Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      color: {fg}; text-align: center; padding: 60px;
    }}
    .lockup-mark {{ display: flex; align-items: center; gap: 20px; margin-bottom: 28px; }}
    .lockup-logo {{
      width: 72px; height: 72px; border-radius: 18px;
      background: linear-gradient(135deg, {accent}, {accent_dark});
      display: flex; align-items: center; justify-content: center;
      font-size: 38px; font-weight: 800; color: #fff;
    }}
    .lockup-logo-img {{
      width: 80px; height: 80px; border-radius: 16px;
      object-fit: contain; background: #fff; padding: 8px;
      border: 1.5px solid color-mix(in srgb, {accent} 30%, transparent);
    }}
    .lockup-wordmark {{ font-size: {48 if is_vertical else 60}px; font-weight: 800; letter-spacing: -0.03em; }}
    .lockup-headline {{
      font-size: {52 if is_vertical else 68}px; font-weight: 800;
      letter-spacing: -0.035em; line-height: 1.1; margin: 24px 0 16px; max-width: 1000px;
    }}
    .lockup-sub {{ font-size: {24 if is_vertical else 30}px; font-weight: 400; color: #94a3b8; margin-bottom: 40px; max-width: 800px; }}
    .lockup-cta-row {{ display: flex; flex-wrap: wrap; align-items: center; justify-content: center; gap: 16px; }}
    .lockup-btn {{
      padding: 18px 36px; border-radius: 14px; background: {accent};
      color: #fff; font-size: 24px; font-weight: 700;
      box-shadow: 0 12px 32px color-mix(in srgb, {accent} 40%, transparent);
    }}
    .lockup-url {{
      padding: 18px 28px; border-radius: 14px; background: rgba(255,255,255,0.08);
      border: 1.5px solid rgba(255,255,255,0.2); color: #fff; font-size: 24px; font-weight: 600;
    }}
  </style>

  <div id="root" data-composition-id="{comp_id}" data-width="{width}" data-height="{height}">
    <div class="lockup-mark">
      {logo_html}
      <div class="lockup-wordmark">{esc(brand.name)}</div>
    </div>
    <h2 class="lockup-headline">{esc(headline)}</h2>
    <p class="lockup-sub">{esc(sub)}</p>
    <div class="lockup-cta-row">
      <div class="lockup-btn">{esc(cta_label)}</div>
      <div class="lockup-url">{esc(cta_url)}</div>
    </div>
  </div>

  <script>
    const tl = gsap.timeline({{ paused: true }});
    tl.fromTo(".lockup-mark", {{ opacity: 0, scale: 0.9 }}, {{ opacity: 1, scale: 1, duration: 0.45, ease: "power3.out" }}, 0.1)
      .fromTo(".lockup-headline", {{ opacity: 0, y: 24 }}, {{ opacity: 1, y: 0, duration: 0.5, ease: "power3.out" }}, 0.3)
      .fromTo(".lockup-sub", {{ opacity: 0, y: 18 }}, {{ opacity: 1, y: 0, duration: 0.45, ease: "power3.out" }}, 0.5)
      .fromTo(".lockup-cta-row", {{ opacity: 0, y: 20 }}, {{ opacity: 1, y: 0, duration: 0.45, ease: "power3.out" }}, 0.7)
      .fromTo("#root", {{ opacity: 1 }}, {{ opacity: 0, duration: 0.32, ease: "power2.in" }}, {fade_out_at:.2f});
    window.__timelines = window.__timelines || {{}};
    window.__timelines["{comp_id}"] = tl;
  </script>
</template>
"""