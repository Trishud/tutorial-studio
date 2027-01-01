"""Creative HyperFrames templates: hand-drawn ``whiteboard`` and 2D ``cartoon_scene``.

All output follows HyperFrames invariants:
- Wrapped in ``<template>`` with matching ``data-composition-id`` and ``window.__timelines[id]``
- Pure ``gsap.fromTo(...)`` animations (never ``gsap.from(...)``)
- Zero external network / CDN dependencies (works 100% offline)
"""

from __future__ import annotations

import html as html_lib
import random
from typing import Any

from tutorial_studio.config import BrandTheme
from tutorial_studio.hyperframes.transitions import build_transition_tweens
from tutorial_studio.hyperframes.types import HyperFramesSceneInput

CREATIVE_VISUAL_TYPES: set[str] = {"whiteboard", "cartoon_scene"}


def _contrast_text_on_hex(hex_color: str) -> str:
    """Pick dark or white text for WCAG AA readability over a hex background."""
    h = hex_color.strip().lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    if len(h) != 6:
        return "#ffffff"
    try:
        r, g, b = int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0
        lin = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
        luma = 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)
        return "#0f172b" if luma > 0.32 else "#ffffff"
    except ValueError:
        return "#ffffff"


def _rough_rect_path(x: float, y: float, w: float, h: float, seed: int, jitter: float = 3.2) -> str:
    """Deterministic hand-drawn sketchy rectangle SVG path."""
    rng = random.Random(seed)
    j = lambda: rng.uniform(-jitter, jitter)
    pts = [
        (x + j(), y + j()),
        (x + w + j(), y + j()),
        (x + w + j(), y + h + j()),
        (x + j(), y + h + j()),
    ]
    segs = [f"M {pts[0][0]:.1f} {pts[0][1]:.1f}"]
    for i in range(4):
        p0 = pts[i]
        p1 = pts[(i + 1) % 4]
        mx = (p0[0] + p1[0]) / 2.0 + j() * 0.9
        my = (p0[1] + p1[1]) / 2.0 + j() * 0.9
        segs.append(f"Q {mx:.1f} {my:.1f} {p1[0]:.1f} {p1[1]:.1f}")
    return " ".join(segs)


def _rough_arrow_path(x0: float, y0: float, x1: float, y1: float, seed: int) -> tuple[str, str]:
    rng = random.Random(seed)
    mx = (x0 + x1) / 2.0 + rng.uniform(-4, 4)
    my = (y0 + y1) / 2.0 + rng.uniform(-8, 8)
    shaft = f"M {x0:.1f} {y0:.1f} Q {mx:.1f} {my:.1f} {x1:.1f} {y1:.1f}"
    dx, dy = x1 - x0, y1 - y0
    dist = max(1.0, (dx * dx + dy * dy) ** 0.5)
    ux, uy = dx / dist, dy / dist
    px, py = -uy, ux
    head = (
        f"M {x1 - ux * 18 + px * 11:.1f} {y1 - uy * 18 + py * 11:.1f} "
        f"L {x1:.1f} {y1:.1f} "
        f"L {x1 - ux * 18 - px * 11:.1f} {y1 - uy * 18 - py * 11:.1f}"
    )
    return shaft, head


def render_whiteboard_template(
    comp_id: str,
    *,
    brand: BrandTheme,
    width: int,
    height: int,
    duration: float,
    scene: HyperFramesSceneInput,
    trans_in: str = "fade",
    trans_out: str = "fade",
) -> str:
    """Render an offline hand-drawn sketchy whiteboard diagram/flowchart scene."""
    esc = html_lib.escape
    vis = scene.visual or {}
    accent = brand.accent_color
    is_vertical = height > width
    kicker = str(vis.get("kicker") or f"Step {scene.chapter_num}")
    headline = str(vis.get("headline") or scene.title)
    subtitle = str(vis.get("subtitle") or scene.subtitle or "")
    paper = str(vis.get("paper_color") or "#fdfaf2")
    ink = "#1e293b"

    raw_nodes = vis.get("nodes") or [
        {"label": "1. Idea", "detail": "Write YAML script"},
        {"label": "2. Voice", "detail": "Local TTS + SFX"},
        {"label": "3. Animate", "detail": "SVG + Lip-Sync"},
    ]
    nodes = [n if isinstance(n, dict) else {"label": str(n), "detail": ""} for n in raw_nodes[:4]]
    n = max(1, len(nodes))

    # Layout boxes inside SVG canvas
    if is_vertical:
        box_w, box_h = 760, 175
        gap = 88
        start_x = (width - box_w) / 2.0
        total_h = n * box_h + (n - 1) * gap
        start_y = max(420.0, (height - total_h) / 2.0 + 70.0)
        coords = [(start_x, start_y + i * (box_h + gap)) for i in range(n)]
    else:
        gap = 78
        box_w = min(380.0, (width - 220.0 - gap * (n - 1)) / n)
        box_h = 250.0
        total_w = n * box_w + (n - 1) * gap
        start_x = (width - total_w) / 2.0
        start_y = height * 0.44
        coords = [(start_x + i * (box_w + gap), start_y) for i in range(n)]

    svg_parts: list[str] = []
    html_labels: list[str] = []
    tweens: list[str] = []
    tint_cycle = ["#dbeafe", "#fef3c7", "#dcfce7", "#fce7f3"]

    # Hand-drawn title underline
    ul_y = 268 if is_vertical else 258
    ul_x0 = width * 0.18 if is_vertical else width * 0.28
    ul_x1 = width - ul_x0
    svg_parts.append(
        f'<path id="{comp_id}-ul" d="M {ul_x0:.1f} {ul_y:.1f} Q {width/2:.1f} {ul_y + 10:.1f} {ul_x1:.1f} {ul_y - 3:.1f}" '
        f'fill="none" stroke="{accent}" stroke-width="8" stroke-linecap="round" pathLength="1" '
        f'stroke-dasharray="1" stroke-dashoffset="1" />'
    )
    tweens.append(
        f'.fromTo("#{comp_id}-ul", {{ strokeDashoffset: 1 }}, {{ strokeDashoffset: 0, duration: 0.65, ease: "power2.out" }}, 0.28)'
    )

    step_span = min(1.05, max(0.55, (duration - 1.2) / max(1, n)))
    for i, (node, (bx, by)) in enumerate(zip(nodes, coords)):
        t_at = 0.45 + i * step_span
        fill = str(node.get("color") or tint_cycle[i % len(tint_cycle)])
        rect_path = _rough_rect_path(bx, by, box_w, box_h, seed=41 + i * 17)
        stroke_col = accent if i == n - 1 else ink
        svg_parts.append(
            f'<path id="{comp_id}-boxbg-{i}" d="{rect_path} Z" fill="{fill}" stroke="none" opacity="0" />'
            f'<path id="{comp_id}-box-{i}" d="{rect_path}" fill="none" stroke="{stroke_col}" '
            f'stroke-width="6" stroke-linecap="round" stroke-linejoin="round" pathLength="1" '
            f'stroke-dasharray="1" stroke-dashoffset="1" />'
        )
        tweens.append(
            f'.fromTo("#{comp_id}-box-{i}", {{ strokeDashoffset: 1 }}, {{ strokeDashoffset: 0, duration: 0.58, ease: "power2.inOut" }}, {t_at:.2f})'
            f'.fromTo("#{comp_id}-boxbg-{i}", {{ opacity: 0 }}, {{ opacity: 0.92, duration: 0.35, ease: "power2.out" }}, {t_at + 0.25:.2f})'
            f'.fromTo("#{comp_id}-lbl-{i}", {{ opacity: 0, y: 14 }}, {{ opacity: 1, y: 0, duration: 0.4, ease: "back.out(1.5)" }}, {t_at + 0.22:.2f})'
        )
        label = esc(str(node.get("label", f"Step {i + 1}")))
        detail = esc(str(node.get("detail", "")))
        html_labels.append(
            f'<div id="{comp_id}-lbl-{i}" class="wb-label" style="left:{bx:.1f}px;top:{by:.1f}px;width:{box_w:.1f}px;height:{box_h:.1f}px;">'
            f'<div class="wb-node-title">{label}</div>'
            f'<div class="wb-node-detail">{detail}</div>'
            f"</div>"
        )
        if i < n - 1:
            nx, ny = coords[i + 1]
            if is_vertical:
                shaft, head = _rough_arrow_path(bx + box_w / 2, by + box_h + 12, nx + box_w / 2, ny - 12, seed=99 + i)
            else:
                shaft, head = _rough_arrow_path(bx + box_w + 10, by + box_h / 2, nx - 10, ny + box_h / 2, seed=99 + i)
            arr_t = t_at + 0.48
            svg_parts.append(
                f'<path id="{comp_id}-arr-{i}" d="{shaft}" fill="none" stroke="{ink}" stroke-width="5.5" '
                f'stroke-linecap="round" pathLength="1" stroke-dasharray="1" stroke-dashoffset="1" />'
                f'<path id="{comp_id}-arrh-{i}" d="{head}" fill="none" stroke="{ink}" stroke-width="5.5" '
                f'stroke-linecap="round" stroke-linejoin="round" opacity="0" />'
            )
            tweens.append(
                f'.fromTo("#{comp_id}-arr-{i}", {{ strokeDashoffset: 1 }}, {{ strokeDashoffset: 0, duration: 0.35, ease: "power2.out" }}, {arr_t:.2f})'
                f'.fromTo("#{comp_id}-arrh-{i}", {{ opacity: 0 }}, {{ opacity: 1, duration: 0.15, ease: "power2.out" }}, {arr_t + 0.25:.2f})'
            )

    trans_tweens = build_transition_tweens(
        f"#{comp_id}-stage", duration, trans_in=trans_in, trans_out=trans_out, width=width, height=height
    )
    all_tweens = "\n      ".join(trans_tweens + tweens)
    title_sz = 58 if is_vertical else 70
    sub_block = f'<div id="{comp_id}-sub" class="wb-sub">{esc(subtitle)}</div>' if subtitle else ""

    return f"""<template>
  <style>
    #root {{
      position: absolute; inset: 0; overflow: hidden; background: {paper};
      font-family: Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      color: {ink};
    }}
    #{comp_id}-stage {{
      position: absolute; inset: 0;
      background-color: {paper};
      background-image: radial-gradient(rgba(30, 41, 59, 0.08) 1.5px, transparent 1.5px);
      background-size: 38px 38px;
    }}
    .wb-svg {{ position: absolute; inset: 0; width: 100%; height: 100%; }}
    .wb-head {{
      position: absolute; top: {100 if is_vertical else 76}px; left: 80px; right: 80px;
      text-align: center;
    }}
    .wb-kicker {{
      display: inline-block; padding: 8px 20px; border-radius: 999px;
      background: color-mix(in srgb, {accent} 14%, transparent); color: {accent};
      font-family: Inter, -apple-system, sans-serif; font-size: 20px; font-weight: 800;
      letter-spacing: 0.08em; text-transform: uppercase; margin-bottom: 14px;
    }}
    .wb-title {{ font-size: {title_sz}px; font-weight: 800; line-height: 1.1; color: {ink}; }}
    .wb-sub {{
      position: absolute; bottom: {110 if is_vertical else 72}px; left: 90px; right: 90px;
      text-align: center; font-family: Inter, -apple-system, sans-serif;
      font-size: {28 if is_vertical else 30}px; font-weight: 600; color: #475569;
    }}
    .wb-label {{
      position: absolute; display: flex; flex-direction: column;
      align-items: center; justify-content: center; text-align: center; padding: 22px;
      box-sizing: border-box;
    }}
    .wb-node-title {{ font-size: {36 if is_vertical else 34}px; font-weight: 800; color: {ink}; margin-bottom: 8px; }}
    .wb-node-detail {{
      font-family: Inter, -apple-system, sans-serif;
      font-size: {23 if is_vertical else 22}px; font-weight: 600; color: #334155; line-height: 1.3;
    }}
  </style>
  <div id="root" data-composition-id="{comp_id}" data-width="{width}" data-height="{height}">
    <div id="{comp_id}-stage">
      <svg class="wb-svg" viewBox="0 0 {width} {height}">{"".join(svg_parts)}</svg>
      <div id="{comp_id}-head" class="wb-head">
        <div class="wb-kicker">{esc(kicker)}</div>
        <div class="wb-title">{esc(headline)}</div>
      </div>
      {"".join(html_labels)}
      {sub_block}
    </div>
  </div>
  <script>
    const tl = gsap.timeline({{ paused: true }});
    tl.fromTo("#{comp_id}-head", {{ opacity: 0, y: 18 }}, {{ opacity: 1, y: 0, duration: 0.45, ease: "power3.out" }}, 0.08)
      {all_tweens};
    window.__timelines = window.__timelines || {{}};
    window.__timelines["{comp_id}"] = tl;
  </script>
</template>
"""


def _viseme_mouth_svg(viseme: str) -> str:
    """Return an SVG mouth shape for a Preston Blair viseme code."""
    v = (viseme or "X").upper()[:1]
    if v == "X":
        return '<path d="M -22 4 Q 0 18 22 4" fill="none" stroke="#1e293b" stroke-width="5" stroke-linecap="round"/>'
    if v == "A":
        return '<path d="M -20 6 Q 0 10 20 6" fill="none" stroke="#1e293b" stroke-width="6" stroke-linecap="round"/>'
    if v == "B":
        return '<rect x="-20" y="-2" width="40" height="14" rx="7" fill="#7f1d1d" stroke="#1e293b" stroke-width="3.5"/><rect x="-15" y="-1" width="30" height="5" rx="2" fill="#ffffff"/>'
    if v == "C":
        return '<ellipse cx="0" cy="6" rx="20" ry="13" fill="#7f1d1d" stroke="#1e293b" stroke-width="3.5"/><path d="M -12 13 Q 0 7 12 13" fill="#f87171"/>'
    if v == "D":
        return '<ellipse cx="0" cy="8" rx="22" ry="18" fill="#7f1d1d" stroke="#1e293b" stroke-width="3.5"/><rect x="-14" y="-6" width="28" height="6" rx="2" fill="#ffffff"/><ellipse cx="0" cy="18" rx="12" ry="6" fill="#f87171"/>'
    if v == "E":
        return '<ellipse cx="0" cy="7" rx="16" ry="15" fill="#7f1d1d" stroke="#1e293b" stroke-width="3.5"/>'
    return '<circle cx="0" cy="7" r="11" fill="#7f1d1d" stroke="#1e293b" stroke-width="3.5"/>'


def _build_character_svg(
    prefix: str,
    *,
    shirt_color: str,
    skin_color: str,
    hair_color: str,
    scale: float,
    x: float,
    y: float,
    facing: int = 1,
    active_talker: bool = True,
) -> str:
    mouth_layers = []
    codes = ("X", "A", "B", "C", "D", "E", "F")
    for code in codes:
        op = "1" if code == "X" else "0"
        mouth_layers.append(
            f'<g id="{prefix}-m-{code}" opacity="{op}">{_viseme_mouth_svg(code)}</g>'
        )
    return f"""
      <g id="{prefix}" transform="translate({x:.1f} {y:.1f}) scale({scale * facing:.3f} {scale:.3f})">
        <ellipse cx="0" cy="175" rx="78" ry="18" fill="rgba(15,23,42,0.16)" />
        <g id="{prefix}-body">
          <rect x="-42" y="102" width="28" height="72" rx="14" fill="#334155" />
          <rect x="14" y="102" width="28" height="72" rx="14" fill="#334155" />
          <ellipse cx="-28" cy="174" rx="24" ry="12" fill="#0f172a" />
          <ellipse cx="28" cy="174" rx="24" ry="12" fill="#0f172a" />
          <path d="M -56 26 Q -56 -16 0 -16 Q 56 -16 56 26 L 60 112 Q 0 124 -60 112 Z" fill="{shirt_color}" stroke="#1e293b" stroke-width="5" />
          <g id="{prefix}-arm-l">
            <path d="M -52 14 Q -96 42 -84 94" fill="none" stroke="{shirt_color}" stroke-width="26" stroke-linecap="round"/>
            <path d="M -52 14 Q -96 42 -84 94" fill="none" stroke="#1e293b" stroke-width="4" stroke-linecap="round" opacity="0.28"/>
            <circle cx="-84" cy="96" r="14" fill="{skin_color}" stroke="#1e293b" stroke-width="4"/>
          </g>
          <g id="{prefix}-arm-r">
            <path d="M 52 14 Q 98 20 112 -28" fill="none" stroke="{shirt_color}" stroke-width="26" stroke-linecap="round"/>
            <circle cx="114" cy="-32" r="14" fill="{skin_color}" stroke="#1e293b" stroke-width="4"/>
          </g>
          <g id="{prefix}-head" transform="translate(0 -76)">
            <circle cx="0" cy="0" r="64" fill="{skin_color}" stroke="#1e293b" stroke-width="5" />
            <path d="M -64 -10 Q -62 -72 0 -74 Q 62 -72 64 -10 Q 38 -36 0 -34 Q -36 -36 -64 -10 Z" fill="{hair_color}" stroke="#1e293b" stroke-width="4" />
            <g id="{prefix}-eyes">
              <circle cx="-22" cy="-6" r="8" fill="#1e293b" />
              <circle cx="22" cy="-6" r="8" fill="#1e293b" />
              <circle cx="-19" cy="-9" r="2.8" fill="#ffffff" />
              <circle cx="25" cy="-9" r="2.8" fill="#ffffff" />
            </g>
            <g id="{prefix}-mouth" transform="translate(0 24)">
              {"".join(mouth_layers) if active_talker else _viseme_mouth_svg("X")}
            </g>
            <circle cx="-38" cy="14" r="9" fill="#fb7185" opacity="0.32" />
            <circle cx="38" cy="14" r="9" fill="#fb7185" opacity="0.32" />
          </g>
        </g>
      </g>"""


def render_cartoon_scene_template(
    comp_id: str,
    *,
    brand: BrandTheme,
    width: int,
    height: int,
    duration: float,
    scene: HyperFramesSceneInput,
    trans_in: str = "fade",
    trans_out: str = "fade",
) -> str:
    """Render a flat-vector 2D SVG cartoon scene with lip-sync, blinks, and speech bubble."""
    esc = html_lib.escape
    vis = scene.visual or {}
    is_vertical = height > width
    setting = str(vis.get("setting") or "park").lower()

    palettes = {
        "park": ("#7dd3fc", "#e0f2fe", "#4ade80", "#16a34a", "#facc15"),
        "studio": ("#eef2ff", "#e0e7ff", "#cbd5e1", "#94a3b8", "#f59e0b"),
        "office": ("#f1f5f9", "#e2e8f0", "#cbd5e1", "#64748b", "#38bdf8"),
        "night": ("#0f172a", "#1e293b", "#1e3a5f", "#0b192c", "#fde68a"),
    }
    sky_top, sky_bot, hill_fg, hill_bg, sun_col = palettes.get(setting, palettes["park"])
    is_dark = setting == "night"
    txt_col = "#f8fafc" if is_dark else "#0f172b"

    char_cfg = vis.get("character") if isinstance(vis.get("character"), dict) else {}
    shirt = str(char_cfg.get("shirt_color") or brand.accent_color)
    skin = str(char_cfg.get("skin_color") or "#fde2c4")
    hair = str(char_cfg.get("hair_color") or "#1e293b")
    side = str(char_cfg.get("side") or "left").lower()
    pose = str(char_cfg.get("pose") or "wave").lower()
    speaker = str(vis.get("speaker") or char_cfg.get("name") or brand.name)
    bubble = str(vis.get("bubble") or scene.subtitle or scene.title)
    speaker_fg = _contrast_text_on_hex(shirt)

    char_scale = 1.38 if is_vertical else 1.35
    if side == "right":
        char_x, facing = width * 0.68, -1
        bubble_style = f"left:{70 if is_vertical else 120}px;right:{width * 0.42:.0f}px;"
    elif side == "center":
        char_x, facing = width * 0.50, 1
        bubble_style = f"left:{90 if is_vertical else 280}px;right:{90 if is_vertical else 280}px;"
    else:
        char_x, facing = (width * 0.30 if not is_vertical else width * 0.38), 1
        bubble_style = f"left:{width * 0.45:.0f}px;right:{70 if is_vertical else 120}px;"
    char_y = height * 0.69 if not is_vertical else height * 0.72

    main_char_svg = _build_character_svg(
        f"{comp_id}-ch1",
        shirt_color=shirt,
        skin_color=skin,
        hair_color=hair,
        scale=char_scale,
        x=char_x,
        y=char_y,
        facing=facing,
        active_talker=True,
    )

    partner_svg = ""
    partner_cfg = vis.get("partner")
    if isinstance(partner_cfg, dict):
        p_side = "right" if side != "right" else "left"
        px = width * (0.76 if p_side == "right" else 0.24)
        pfacing = -1 if p_side == "right" else 1
        partner_svg = _build_character_svg(
            f"{comp_id}-ch2",
            shirt_color=str(partner_cfg.get("shirt_color") or "#f59e0b"),
            skin_color=str(partner_cfg.get("skin_color") or "#f1c27d"),
            hair_color=str(partner_cfg.get("hair_color") or "#451a03"),
            scale=char_scale * 0.92,
            x=px,
            y=char_y + 16,
            facing=pfacing,
            active_talker=False,
        )
        bubble_style = f"left:{110 if is_vertical else 220}px;right:{110 if is_vertical else 220}px;"

    tweens: list[str] = []
    # Parallax clouds + idle sun
    tweens.append(
        f'.fromTo("#{comp_id}-clouds", {{ x: -40 }}, {{ x: 90, duration: {duration:.2f}, ease: "none" }}, 0)'
    )
    # Character entrance & pose
    if pose == "jump":
        tweens.append(
            f'.fromTo("#{comp_id}-ch1-body", {{ y: 0 }}, {{ y: -42, duration: 0.34, yoyo: true, repeat: 3, ease: "power2.out" }}, 0.2)'
        )
    else:
        reps = max(1, int(duration / 0.9))
        tweens.append(
            f'.fromTo("#{comp_id}-ch1-body", {{ y: 0 }}, {{ y: -12, duration: 0.45, yoyo: true, repeat: {reps}, ease: "sine.inOut" }}, 0)'
        )
    if pose in ("wave", "celebrate"):
        w_reps = max(2, int(duration / 0.55))
        tweens.append(
            f'.fromTo("#{comp_id}-ch1-arm-r", {{ rotation: -12, transformOrigin: "52px 14px" }}, {{ rotation: 24, transformOrigin: "52px 14px", duration: 0.28, yoyo: true, repeat: {w_reps}, ease: "sine.inOut" }}, 0.1)'
        )
    # Natural periodic blinking
    blink_t = 1.15
    blink_idx = 0
    while blink_t < duration - 0.35:
        imm = ", immediateRender: false" if blink_idx > 0 else ""
        tweens.append(
            f'.fromTo("#{comp_id}-ch1-eyes", {{ scaleY: 1, transformOrigin: "0px -6px" }}, {{ scaleY: 0.1, transformOrigin: "0px -6px", duration: 0.08, yoyo: true, repeat: 1, ease: "power1.inOut"{imm} }}, {blink_t:.2f})'
        )
        blink_t += 2.65
        blink_idx += 1

    # Deterministic lip-sync mouth switching from viseme_cues
    cues = scene.viseme_cues or []
    codes = ("X", "A", "B", "C", "D", "E", "F")
    cur_code = "X"
    for cue in cues[:90]:
        nxt = str(cue.get("value", "X")).upper()[:1]
        if nxt not in codes:
            nxt = "B"
        t_at = max(0.0, float(cue.get("start", 0.0)))
        if nxt != cur_code and t_at < duration - 0.05:
            tweens.append(
                f'.fromTo("#{comp_id}-ch1-m-{cur_code}", {{ opacity: 1 }}, {{ opacity: 0, duration: 0.01, immediateRender: false }}, {t_at:.3f})'
                f'.fromTo("#{comp_id}-ch1-m-{nxt}", {{ opacity: 0 }}, {{ opacity: 1, duration: 0.01, immediateRender: false }}, {t_at:.3f})'
            )
            cur_code = nxt

    trans_tweens = build_transition_tweens(
        f"#{comp_id}-stage", duration, trans_in=trans_in, trans_out=trans_out, width=width, height=height
    )
    all_tweens = "\n      ".join(trans_tweens + tweens)
    bubble_top = 170 if (is_vertical or partner_svg) else 190
    hill_y = int(height * 0.72)

    return f"""<template>
  <style>
    #root {{
      position: absolute; inset: 0; overflow: hidden; background: {sky_top};
      font-family: Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
    }}
    #{comp_id}-stage {{
      position: absolute; inset: 0;
      background: linear-gradient(180deg, {sky_top} 0%, {sky_bot} 72%);
    }}
    .ct-svg {{ position: absolute; inset: 0; width: 100%; height: 100%; }}
    .ct-bubble {{
      position: absolute; top: {bubble_top}px; {bubble_style}
      background: #ffffff; color: #0f172b; border: 5px solid #1e293b;
      border-radius: 32px; padding: 30px 38px;
      box-shadow: 0 18px 0 rgba(15, 23, 42, 0.14);
    }}
    .ct-speaker {{
      display: inline-block; padding: 6px 16px; border-radius: 999px;
      background: {shirt}; color: {speaker_fg}; font-size: 19px; font-weight: 800;
      letter-spacing: 0.05em; text-transform: uppercase; margin-bottom: 12px;
    }}
    .ct-text {{
      font-size: {38 if is_vertical else 42}px; font-weight: 800; line-height: 1.24; color: #0f172b;
    }}
    .ct-caption-tag {{
      position: absolute; top: 44px; left: 56px; font-size: 20px; font-weight: 800;
      color: {txt_col}; opacity: 0.72; letter-spacing: 0.06em; text-transform: uppercase;
    }}
  </style>
  <div id="root" data-composition-id="{comp_id}" data-width="{width}" data-height="{height}">
    <div id="{comp_id}-stage">
      <svg class="ct-svg" viewBox="0 0 {width} {height}">
        <circle cx="{width * 0.84:.0f}" cy="{height * 0.16:.0f}" r="{86 if is_vertical else 96}" fill="{sun_col}" />
        <g id="{comp_id}-clouds" opacity="0.88">
          <path d="M 120 180 Q 150 130 210 145 Q 250 110 300 145 Q 345 140 355 180 Z" fill="#ffffff" />
          <path d="M {width * 0.56:.0f} 230 Q {width * 0.59:.0f} 190 {width * 0.64:.0f} 205 Q {width * 0.68:.0f} 175 {width * 0.73:.0f} 210 Q {width * 0.77:.0f} 205 {width * 0.78:.0f} 230 Z" fill="#ffffff" />
        </g>
        <path d="M 0 {hill_y} Q {width * 0.25:.0f} {hill_y - 95} {width * 0.55:.0f} {hill_y + 10} T {width} {hill_y - 25} L {width} {height} L 0 {height} Z" fill="{hill_bg}" />
        <path d="M 0 {hill_y + 65} Q {width * 0.4:.0f} {hill_y + 20} {width} {hill_y + 85} L {width} {height} L 0 {height} Z" fill="{hill_fg}" />
        {partner_svg}
        {main_char_svg}
      </svg>
      <div class="ct-caption-tag">{esc(scene.chapter_num)} · {esc(scene.title)}</div>
      <div id="{comp_id}-bubble" class="ct-bubble">
        <div class="ct-speaker">{esc(speaker)}</div>
        <div class="ct-text">{esc(bubble)}</div>
      </div>
    </div>
  </div>
  <script>
    const tl = gsap.timeline({{ paused: true }});
    tl.fromTo("#{comp_id}-bubble", {{ opacity: 0, scale: 0.9, y: 18 }}, {{ opacity: 1, scale: 1, y: 0, duration: 0.48, ease: "back.out(1.6)" }}, 0.14)
      {all_tweens};
    window.__timelines = window.__timelines || {{}};
    window.__timelines["{comp_id}"] = tl;
  </script>
</template>
"""
