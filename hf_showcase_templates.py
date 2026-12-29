#!/usr/bin/env python3
"""HyperFrames showcase & closing lockup templates.

Templates:
- ``feature_spotlight``: Clip-path window reveal + pan/zoom + callout badge.
- ``brand_lockup``: Crisp architectural closing wordmark / logo + CTA lockup.
"""

from __future__ import annotations

import html as html_lib
from typing import Any

from engine import BrandTheme
from hf_motion import build_idle_drift_tween, resolve_surface_tokens
from hf_transitions import build_transition_tweens, wrap_hf_template


def render_feature_spotlight_template(
    comp_id: str,
    *,
    brand: BrandTheme,
    width: int,
    height: int,
    duration: float,
    scene: Any,
    image_rel: str,
    trans_in: str,
    trans_out: str,
) -> str:
    """Clip-path window-open reveal around real UI media with zoom + callout badge."""
    esc = html_lib.escape
    vis: dict[str, Any] = scene.visual or {}
    tokens = resolve_surface_tokens(vis, brand, default_theme=str(vis.get("theme") or "light"))
    is_vertical = height > width

    headline = str(vis.get("headline") or scene.title)
    subtitle = str(vis.get("subtitle") or scene.subtitle or "")
    frame_w = 840 if is_vertical else 1600
    frame_h = 560 if is_vertical else 760
    img_fit = str(vis.get("fit") or ("contain" if is_vertical else "cover")).strip().lower()
    if img_fit not in ("cover", "contain"):
        img_fit = "contain" if is_vertical else "cover"
    zoom = vis.get("zoom") or {}
    z_scale = float(zoom.get("scale", 1.12))
    z_x = int(zoom.get("x", 0))
    z_y = int(zoom.get("y", 0))
    z_at = float(zoom.get("at", min(0.9, duration * 0.25)))
    z_dur = float(zoom.get("duration", 1.25))

    callout = vis.get("callout")
    callout_html = ""
    callout_tween: list[str] = []
    if isinstance(callout, dict) and callout.get("text"):
        cx = int(callout.get("x", 48))
        cy = int(callout.get("y", 48))
        c_at = float(callout.get("at", z_at + 0.35))
        callout_html = (
            f'<div id="{comp_id}-call" class="fs-callout" '
            f'style="left:{cx}px;top:{cy}px;">{esc(str(callout["text"]))}</div>'
        )
        callout_tween.append(
            f'.fromTo("#{comp_id}-call", {{ scale: 0.88, opacity: 0, y: 10 }}, '
            f'{{ scale: 1, opacity: 1, y: 0, duration: 0.34, ease: "expo.out" }}, {c_at:.3f})'
        )

    sub_html = f'<div id="{comp_id}-sub" class="fs-sub">{esc(subtitle)}</div>' if subtitle else ""

    css = f"""
    #root {{ background: {tokens.bg}; color: {tokens.ink}; }}
    .fs-wrap {{
      display: flex; flex-direction: column; align-items: center; gap: {28 if is_vertical else 24}px;
      padding: {140 if is_vertical else 44}px {110 if is_vertical else 96}px;
      width: 100%; max-width: {frame_w + 220}px;
    }}
    .fs-head {{
      width: {frame_w}px; display: flex; flex-direction: {"column" if is_vertical else "row"};
      align-items: {"flex-start" if is_vertical else "baseline"}; justify-content: space-between; gap: 14px;
    }}
    .fs-title {{
      font-size: {44 if is_vertical else 50}px; font-weight: 800; line-height: 1.08;
      letter-spacing: -0.03em; color: {tokens.ink}; margin: 0;
    }}
    .fs-sub {{ font-size: 26px; font-weight: 600; color: {tokens.accent}; white-space: nowrap; }}
    .fs-frame {{
      position: relative; width: {frame_w}px; height: {frame_h}px;
      border-radius: 26px; overflow: hidden;
      border: 2px solid {tokens.border}; background: {tokens.surface};
      box-shadow: 0 28px 70px rgba(2, 6, 23, 0.22);
      will-change: clip-path, transform;
    }}
    .fs-img {{
      width: 100%; height: 100%; object-fit: {img_fit}; object-position: center center;
      transform-origin: center center;
    }}
    .fs-callout {{
      position: absolute; padding: 14px 24px; border-radius: 14px;
      background: {tokens.accent}; color: {tokens.accent_ink};
      font-size: 24px; font-weight: 700;
      box-shadow: 0 12px 28px rgba(2, 6, 23, 0.30);
    }}
    .fs-mask {{ display: inline-block; overflow: hidden; padding-bottom: 0.1em; }}
    .fs-mask > * {{ display: inline-block; }}
"""

    body = f"""
      <div class="fs-wrap">
        <div class="fs-head">
          <h2 class="fs-title"><span class="fs-mask"><span id="{comp_id}-h">{esc(headline)}</span></span></h2>
          {sub_html}
        </div>
        <div id="{comp_id}-frame" class="fs-frame">
          <img id="{comp_id}-img" class="fs-img" src="{esc(image_rel)}" alt="" />
          {callout_html}
        </div>
      </div>
"""

    tweens = [
        f'.fromTo("#{comp_id}-h", {{ yPercent: 112 }}, {{ yPercent: 0, duration: 0.40, ease: "expo.out" }}, 0.08)',
        f'.fromTo("#{comp_id}-frame", {{ clipPath: "inset(16% 12% 16% 12% round 28px)", scale: 0.96 }}, '
        f'{{ clipPath: "inset(0% 0% 0% 0% round 26px)", scale: 1, duration: 0.56, ease: "expo.out" }}, 0.06)',
        f'.fromTo("#{comp_id}-img", {{ scale: 1, x: 0, y: 0 }}, '
        f'{{ scale: {z_scale:.3f}, x: {z_x}, y: {z_y}, duration: {z_dur:.3f}, ease: "power2.inOut" }}, {z_at:.3f})',
    ]
    if subtitle:
        tweens.append(
            f'.fromTo("#{comp_id}-sub", {{ opacity: 0, y: 14 }}, '
            f'{{ opacity: 1, y: 0, duration: 0.34, ease: "expo.out" }}, 0.22)'
        )
    tweens.extend(callout_tween)
    tweens.extend(
        build_transition_tweens(
            f"#{comp_id}-stage", duration, trans_in=trans_in, trans_out=trans_out, width=width, height=height
        )
    )
    return wrap_hf_template(comp_id, width, height, css, body, tweens)


def render_brand_lockup_template(
    comp_id: str,
    *,
    brand: BrandTheme,
    width: int,
    height: int,
    duration: float,
    scene: Any,
    trans_in: str,
    trans_out: str,
    logo_image_rel: str | None = None,
) -> str:
    """Crisp architectural closing lockup with monogram/logo, wordmark, and CTA."""
    esc = html_lib.escape
    vis: dict[str, Any] = scene.visual or {}
    tokens = resolve_surface_tokens(vis, brand, default_theme=str(vis.get("theme") or "dark"))
    is_vertical = height > width

    headline = str(vis.get("headline") or scene.title or brand.name)
    sub_text = str(vis.get("subtitle") or scene.subtitle or brand.tagline)
    cta_label = str(vis.get("cta_label") or "")
    cta_url = str(vis.get("url") or scene.footer or brand.website)

    mark_html = (
        f'<img id="{comp_id}-mark" class="bl-logo-img" src="{esc(logo_image_rel)}" alt="{esc(brand.name)}" />'
        if logo_image_rel
        else f'<div id="{comp_id}-mark" class="bl-monogram">{esc(brand.logo_letter)}</div>'
    )
    cta_html = f'<div id="{comp_id}-cta" class="bl-cta">{esc(cta_label)}</div>' if cta_label else ""

    css = f"""
    #root {{ background: {tokens.bg}; color: {tokens.ink}; }}
    .bl-frame {{
      position: relative; width: 100%; max-width: {820 if is_vertical else 1320}px;
      padding: {"88px 124px" if is_vertical else "72px"}; display: flex; flex-direction: column;
      align-items: center; text-align: center; gap: {30 if is_vertical else 28}px;
    }}
    .bl-monogram {{
      width: 112px; height: 112px; border-radius: 28px;
      background: {tokens.accent}; color: {tokens.accent_ink};
      display: flex; align-items: center; justify-content: center;
      font-size: 62px; font-weight: 800; letter-spacing: -0.04em;
    }}
    .bl-logo-img {{ max-height: 112px; max-width: 280px; object-fit: contain; }}
    .bl-brand {{
      font-size: {52 if is_vertical else 68}px; font-weight: 800;
      letter-spacing: -0.035em; color: {tokens.ink}; margin: 0;
    }}
    .bl-head {{
      font-size: {38 if is_vertical else 52}px; font-weight: 600;
      line-height: 1.22; letter-spacing: -0.025em; color: {tokens.ink}; margin: 0;
    }}
    .bl-sub {{ font-size: {24 if is_vertical else 28}px; font-weight: 500; color: {tokens.muted}; margin: 0; }}
    .bl-actions {{
      display: flex; flex-wrap: wrap; align-items: center; justify-content: center; gap: 16px;
      margin-top: 8px;
    }}
    .bl-cta {{
      padding: 16px 32px; border-radius: 14px; background: {tokens.accent};
      color: {tokens.accent_ink}; font-size: {24 if is_vertical else 28}px; font-weight: 700;
    }}
    .bl-url {{
      padding: 16px 28px; border-radius: 14px;
      background: {tokens.surface}; border: 1.5px solid {tokens.border};
      color: {tokens.ink}; font-size: {24 if is_vertical else 28}px; font-weight: 700;
    }}
    .bl-mask {{ display: inline-block; overflow: hidden; padding-bottom: 0.12em; }}
    .bl-mask > * {{ display: inline-block; }}
"""

    body = f"""
      <div id="{comp_id}-frame" class="bl-frame">
        {mark_html}
        <h2 class="bl-brand"><span class="bl-mask"><span id="{comp_id}-brand">{esc(brand.name)}</span></span></h2>
        <div class="bl-head"><span class="bl-mask"><span id="{comp_id}-head">{esc(headline)}</span></span></div>
        <p id="{comp_id}-sub" class="bl-sub">{esc(sub_text)}</p>
        <div id="{comp_id}-actions" class="bl-actions">
          {cta_html}
          <div class="bl-url">{esc(cta_url)}</div>
        </div>
      </div>
"""

    tweens = [
        build_idle_drift_tween(f"#{comp_id}-frame", duration, scale_from=1.0, scale_to=1.02, y_to=-4),
        f'.fromTo("#{comp_id}-mark", {{ scale: 0.72, opacity: 0 }}, {{ scale: 1, opacity: 1, duration: 0.42, ease: "expo.out" }}, 0.06)',
        f'.fromTo("#{comp_id}-brand", {{ yPercent: 112 }}, {{ yPercent: 0, duration: 0.40, ease: "expo.out" }}, 0.16)',
        f'.fromTo("#{comp_id}-head", {{ yPercent: 112 }}, {{ yPercent: 0, duration: 0.42, ease: "expo.out" }}, 0.28)',
        f'.fromTo("#{comp_id}-sub", {{ opacity: 0, y: 14 }}, {{ opacity: 1, y: 0, duration: 0.34, ease: "expo.out" }}, 0.40)',
        f'.fromTo("#{comp_id}-actions", {{ opacity: 0, y: 16 }}, {{ opacity: 1, y: 0, duration: 0.36, ease: "expo.out" }}, 0.50)',
    ]
    tweens.extend(
        build_transition_tweens(
            f"#{comp_id}-stage", duration, trans_in=trans_in, trans_out=trans_out, width=width, height=height
        )
    )
    return wrap_hf_template(comp_id, width, height, css, body, tweens)
