"""Playwright overlay initialization script (cursor, ripples, highlights, chapter badge, progress bar)."""

from __future__ import annotations

import html as html_lib
import json
from pathlib import Path

from tutorial_studio.config import BrandTheme
from tutorial_studio.utils.color import validate_css_color


def build_overlay_init_script(brand: BrandTheme) -> str:
    """Generate the JavaScript overlay initialization script injected into every Playwright page."""
    accent = validate_css_color(brand.accent_color, "#2563eb")
    accent_dark = validate_css_color(brand.accent_dark, "#1d4ed8")
    default_sub_js = json.dumps(f"{brand.name} · {brand.tagline}")

    return f"""
(() => {{
  if (window.__tutorialStudioInstalled) return;
  window.__tutorialStudioInstalled = true;
  const DEFAULT_SUB = {default_sub_js};

  function ensureOverlay() {{
    if (!document.body) return false;
    if (document.getElementById('ts-studio-cursor')) return true;

    const style = document.createElement('style');
    style.id = 'ts-studio-style';
    style.textContent = `
      #ts-studio-cursor {{
        position: fixed;
        top: 0;
        left: 0;
        width: 24px;
        height: 24px;
        pointer-events: none;
        z-index: 2147483647;
        transform: translate3d(960px, 540px, 0);
        transition: transform 0.45s cubic-bezier(0.22, 1, 0.36, 1);
        filter: drop-shadow(0 3px 6px rgba(15, 23, 42, 0.35));
      }}
      #ts-studio-cursor svg {{
        width: 24px;
        height: 24px;
        display: block;
      }}
      .ts-studio-ripple {{
        position: fixed;
        width: 44px;
        height: 44px;
        margin-left: -22px;
        margin-top: -22px;
        border-radius: 9999px;
        border: 3px solid {accent};
        background: color-mix(in srgb, {accent} 20%, transparent);
        pointer-events: none;
        z-index: 2147483646;
        animation: tsRipple 0.55s ease-out forwards;
      }}
      @keyframes tsRipple {{
        0% {{ transform: scale(0.3); opacity: 0.95; }}
        100% {{ transform: scale(2.1); opacity: 0; }}
      }}
      @keyframes tsPulse {{
        0%, 100% {{ box-shadow: 0 0 0 6px color-mix(in srgb, {accent} 22%, transparent), 0 12px 32px rgba(15, 23, 42, 0.2); }}
        50% {{ box-shadow: 0 0 0 12px color-mix(in srgb, {accent} 34%, transparent), 0 16px 40px rgba(15, 23, 42, 0.25); }}
      }}
      #ts-studio-highlight {{
        position: fixed;
        pointer-events: none;
        z-index: 2147483645;
        border: 3px solid {accent};
        border-radius: 14px;
        animation: tsPulse 1.8s ease-in-out infinite;
        transition: all 0.42s cubic-bezier(0.22, 1, 0.36, 1);
        opacity: 0;
      }}
      #ts-studio-progress {{
        position: fixed;
        top: 0;
        left: 0;
        height: 4px;
        width: 0%;
        z-index: 2147483647;
        pointer-events: none;
        background: linear-gradient(90deg, {accent}, {accent_dark});
        box-shadow: 0 0 12px color-mix(in srgb, {accent} 65%, transparent);
        transition: width 0.55s cubic-bezier(0.22, 1, 0.36, 1);
      }}
      #ts-studio-chapter {{
        position: fixed;
        left: 28px;
        bottom: 28px;
        z-index: 2147483646;
        pointer-events: none;
        display: flex;
        align-items: center;
        gap: 12px;
        padding: 12px 18px;
        border-radius: 14px;
        background: rgba(15, 23, 42, 0.92);
        color: #ffffff;
        font-family: -apple-system, BlinkMacSystemFont, "Inter", "Segoe UI", sans-serif;
        box-shadow: 0 16px 36px rgba(15, 23, 42, 0.28);
        border: 1px solid color-mix(in srgb, {accent} 45%, transparent);
        backdrop-filter: blur(10px);
        transform: translateY(18px);
        opacity: 0;
        transition: all 0.38s cubic-bezier(0.22, 1, 0.36, 1);
      }}
      #ts-studio-chapter.visible {{
        transform: translateY(0);
        opacity: 1;
      }}
      #ts-studio-chapter .ts-badge-num {{
        display: inline-flex;
        align-items: center;
        justify-content: center;
        min-width: 30px;
        height: 30px;
        padding: 0 8px;
        border-radius: 9px;
        background: linear-gradient(135deg, {accent}, {accent_dark});
        color: #ffffff;
        font-weight: 700;
        font-size: 13px;
        letter-spacing: 0.02em;
      }}
      #ts-studio-chapter .ts-badge-text {{
        display: flex;
        flex-direction: column;
        gap: 2px;
      }}
      #ts-studio-chapter .ts-badge-title {{
        font-size: 15px;
        font-weight: 600;
        line-height: 1.2;
        color: #f8fafc;
      }}
      #ts-studio-chapter .ts-badge-sub {{
        font-size: 12px;
        color: #cbd5e1;
        line-height: 1.2;
      }}
      @media (max-width: 720px) {{
        #ts-studio-chapter {{
          left: 14px;
          right: 14px;
          bottom: 16px;
          padding: 10px 14px;
          gap: 10px;
        }}
        #ts-studio-chapter .ts-badge-title {{
          font-size: 13px;
        }}
        #ts-studio-chapter .ts-badge-sub {{
          font-size: 11px;
        }}
      }}
    `;
    document.head.appendChild(style);

    const cursor = document.createElement('div');
    cursor.id = 'ts-studio-cursor';
    cursor.innerHTML = `
      <svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <path d="M4.5 2.5L19.5 11.2L12.6 13.1L9.8 20.5L4.5 2.5Z" fill="{accent}" stroke="#FFFFFF" stroke-width="1.8" stroke-linejoin="round"/>
      </svg>
    `;
    document.body.appendChild(cursor);

    const hl = document.createElement('div');
    hl.id = 'ts-studio-highlight';
    document.body.appendChild(hl);

    const prog = document.createElement('div');
    prog.id = 'ts-studio-progress';
    document.body.appendChild(prog);

    const ch = document.createElement('div');
    ch.id = 'ts-studio-chapter';
    ch.innerHTML = `
      <span class="ts-badge-num">01</span>
      <div class="ts-badge-text">
        <span class="ts-badge-title">Chapter</span>
        <span class="ts-badge-sub"></span>
      </div>
    `;
    ch.querySelector('.ts-badge-sub').textContent = DEFAULT_SUB;
    document.body.appendChild(ch);
    return true;
  }}

  window.__tsEnsureOverlay = ensureOverlay;
  window.__tsMoveCursor = (x, y) => {{
    if (!ensureOverlay()) return;
    const c = document.getElementById('ts-studio-cursor');
    if (c) c.style.transform = `translate3d(${{Math.round(x)}}px, ${{Math.round(y)}}px, 0)`;
  }};
  window.__tsClickRipple = (x, y) => {{
    if (!ensureOverlay()) return;
    for (let i = 0; i < 2; i++) {{
      setTimeout(() => {{
        const r = document.createElement('div');
        r.className = 'ts-studio-ripple';
        r.style.left = `${{Math.round(x)}}px`;
        r.style.top = `${{Math.round(y)}}px`;
        document.body.appendChild(r);
        setTimeout(() => r.remove(), 650);
      }}, i * 110);
    }}
  }};
  window.__tsSetProgress = (pct) => {{
    if (!ensureOverlay()) return;
    const p = document.getElementById('ts-studio-progress');
    if (p) p.style.width = `${{Math.max(0, Math.min(100, pct))}}%`;
  }};
  window.__tsHighlightRect = (rect) => {{
    if (!ensureOverlay()) return;
    const hl = document.getElementById('ts-studio-highlight');
    if (!hl) return;
    if (!rect) {{
      hl.style.opacity = '0';
      return;
    }}
    const pad = 6;
    hl.style.left = `${{Math.max(4, Math.round(rect.x - pad))}}px`;
    hl.style.top = `${{Math.max(4, Math.round(rect.y - pad))}}px`;
    hl.style.width = `${{Math.round(rect.width + pad * 2)}}px`;
    hl.style.height = `${{Math.round(rect.height + pad * 2)}}px`;
    hl.style.opacity = '1';
  }};
  window.__tsSetChapter = (num, title, subtitle) => {{
    if (!ensureOverlay()) return;
    const ch = document.getElementById('ts-studio-chapter');
    if (!ch) return;
    if (!title) {{
      ch.classList.remove('visible');
      return;
    }}
    ch.querySelector('.ts-badge-num').textContent = num;
    ch.querySelector('.ts-badge-title').textContent = title;
    ch.querySelector('.ts-badge-sub').textContent = subtitle || DEFAULT_SUB;
    ch.classList.add('visible');
  }};

  document.addEventListener('DOMContentLoaded', () => ensureOverlay());
}})();
"""