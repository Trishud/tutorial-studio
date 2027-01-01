"""Branded card rendering (intro/outro/thumbnail) via Playwright."""

from __future__ import annotations

import base64
import html as html_lib
import mimetypes
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from playwright.sync_api import Browser

from tutorial_studio.config import BrandTheme
from tutorial_studio.utils.color import validate_css_color


def _build_card_html(
    *,
    brand: BrandTheme,
    width: int,
    height: int,
    eyebrow: str,
    title: str,
    subtitle: str,
    pills: list[str],
    footer: str | None = None,
    background_image: Path | None = None,
    animated: bool = False,
) -> str:
    accent = validate_css_color(brand.accent_color, "#2563eb")
    accent_dark = validate_css_color(brand.accent_dark, "#1d4ed8")
    is_vertical = height > width
    card_w = "88%" if is_vertical else "84%"
    card_pad = "72px 56px" if is_vertical else "76px 88px"
    h1_size = 64 if is_vertical else (74 if width >= 1920 else 56)
    sub_size = 28 if is_vertical else (30 if width >= 1920 else 24)
    pill_size = 20 if is_vertical else (20 if width >= 1920 else 17)
    foot_size = 20 if is_vertical else (22 if width >= 1920 else 18)
    foot_dir = "column" if is_vertical else "row"
    foot_align = "flex-start" if is_vertical else "center"
    foot_gap = "10px" if is_vertical else "0px"
    esc = html_lib.escape
    footer_right = esc(footer or brand.website)
    pills_html = "".join(f'<span class="pill">{esc(str(p))}</span>' for p in pills)

    poster_html = ""
    poster_css = ""
    if background_image is not None:
        if not background_image.exists():
            raise FileNotFoundError(f"Card poster image not found: {background_image}")
        ext = background_image.suffix.lower().lstrip(".")
        mime = "image/jpeg" if ext in ("jpg", "jpeg") else ("image/webp" if ext == "webp" else "image/png")
        b64 = base64.b64encode(background_image.read_bytes()).decode("ascii")
        poster_html = f'<img class="poster-bg" src="data:{mime};base64,{b64}" /><div class="poster-scrim"></div>'
        poster_css = """
  body { background: #020617; color: #f8fafc; }
  .blob1, .blob2 { display: none; }
  .poster-bg {
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
    object-fit: cover;
    z-index: 0;
  }
  .poster-scrim {
    position: absolute;
    inset: 0;
    background: linear-gradient(160deg, rgba(2, 6, 23, 0.35) 0%, rgba(0, 20, 64, 0.72) 55%, rgba(2, 6, 23, 0.88) 100%);
    z-index: 1;
  }
  .card {
    background: rgba(15, 23, 42, 0.56);
    border: 1.5px solid rgba(148, 163, 184, 0.28);
    backdrop-filter: blur(18px);
    box-shadow: 0 32px 80px rgba(0, 0, 0, 0.45);
  }
  .eyebrow { color: #38bdf8; }
  h1 { color: #ffffff; text-shadow: 0 4px 24px rgba(0, 0, 0, 0.35); }
  .subtitle { color: #e2e8f0; }
  .pill {
    background: rgba(2, 132, 199, 0.22);
    border: 1.5px solid rgba(56, 189, 248, 0.45);
    color: #e0f2fe;
  }
  .footer {
    border-top: 1.5px solid rgba(148, 163, 184, 0.25);
    color: #cbd5e1;
  }
  .footer strong { color: #38bdf8; }
"""

    anim_css = ""
    if animated:
        anim_css = """
  @keyframes tsRise {
    0% { opacity: 0; transform: translateY(28px) scale(0.985); }
    100% { opacity: 1; transform: translateY(0) scale(1); }
  }
  @keyframes tsDriftA {
    0% { transform: translate3d(0, 0, 0) scale(1); }
    100% { transform: translate3d(-44px, 36px, 0) scale(1.12); }
  }
  @keyframes tsDriftB {
    0% { transform: translate3d(0, 0, 0) scale(1); }
    100% { transform: translate3d(42px, -32px, 0) scale(1.1); }
  }
  @keyframes tsKenBurns {
    0% { transform: scale(1.0); }
    100% { transform: scale(1.08); }
  }
  .blob1 { animation: tsDriftA 7s ease-in-out infinite alternate; }
  .blob2 { animation: tsDriftB 8s ease-in-out infinite alternate; }
  .poster-bg { animation: tsKenBurns 8s ease-out forwards; }
  .card { animation: tsRise 0.55s cubic-bezier(0.22, 1, 0.36, 1) both; }
  .brand-row { animation: tsRise 0.55s cubic-bezier(0.22, 1, 0.36, 1) 0.12s both; }
  h1 { animation: tsRise 0.6s cubic-bezier(0.22, 1, 0.36, 1) 0.24s both; }
  .subtitle { animation: tsRise 0.6s cubic-bezier(0.22, 1, 0.36, 1) 0.38s both; }
  .pills { animation: tsRise 0.6s cubic-bezier(0.22, 1, 0.36, 1) 0.52s both; }
  .footer { animation: tsRise 0.6s cubic-bezier(0.22, 1, 0.36, 1) 0.66s both; }
"""

    logo_html = f'<div class="logo">{esc(brand.logo_letter)}</div>'
    logo_css_override = ""
    if brand.logo_path:
        lp = Path(brand.logo_path).expanduser()
        if lp.is_file():
            mime = mimetypes.guess_type(str(lp))[0] or "image/png"
            if lp.suffix.lower() == ".svg":
                mime = "image/svg+xml"
            b64 = base64.b64encode(lp.read_bytes()).decode("ascii")
            logo_html = (
                f'<div class="logo logo-img">'
                f'<img src="data:{mime};base64,{b64}" alt="{esc(brand.name)}" />'
                f'</div>'
            )
            logo_css_override = """
  .logo.logo-img {
    width: 68px;
    height: 68px;
    padding: 6px;
    background: #ffffff;
    border: 1.5px solid #e2e8f0;
    box-shadow: 0 10px 24px rgba(15, 23, 42, 0.08);
    overflow: hidden;
  }
  .logo.logo-img img {
    width: 100%;
    height: 100%;
    object-fit: contain;
    display: block;
    border-radius: 10px;
  }"""

    return f"""<!doctype html>
<html>
<head>
<meta charset="utf-8" />
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    width: {width}px;
    height: {height}px;
    font-family: -apple-system, BlinkMacSystemFont, "Inter", "Segoe UI", sans-serif;
    background: radial-gradient(circle at 18% 20%, color-mix(in srgb, {accent} 10%, #ffffff) 0%, #ffffff 50%, color-mix(in srgb, {accent} 14%, #ffffff) 100%);
    color: #0f172a;
    display: flex;
    align-items: center;
    justify-content: center;
    position: relative;
    overflow: hidden;
  }}
  .blob1 {{
    position: absolute;
    width: 640px;
    height: 640px;
    border-radius: 9999px;
    background: radial-gradient(circle, color-mix(in srgb, {accent} 24%, transparent), transparent 70%);
    top: -180px;
    right: -120px;
  }}
  .blob2 {{
    position: absolute;
    width: 520px;
    height: 520px;
    border-radius: 9999px;
    background: radial-gradient(circle, rgba(14,165,233,0.18), rgba(14,165,233,0));
    bottom: -160px;
    left: -100px;
  }}
  .card {{
    position: relative;
    z-index: 2;
    width: {card_w};
    max-width: 1480px;
    background: rgba(255, 255, 255, 0.92);
    border: 1.5px solid #e2e8f0;
    border-radius: 36px;
    padding: {card_pad};
    box-shadow: 0 32px 80px rgba(15, 23, 42, 0.08);
  }}
  .brand-row {{
    display: flex;
    align-items: center;
    gap: 16px;
    margin-bottom: 34px;
  }}
  .logo {{
    width: 56px;
    height: 56px;
    border-radius: 16px;
    background: linear-gradient(135deg, {accent}, {accent_dark});
    display: flex;
    align-items: center;
    justify-content: center;
    color: #fff;
    font-weight: 800;
    font-size: 28px;
    box-shadow: 0 12px 24px color-mix(in srgb, {accent} 32%, transparent);
  }}
  .eyebrow {{
    font-size: 20px;
    font-weight: 700;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: {accent};
  }}
  h1 {{
    font-size: {h1_size}px;
    font-weight: 800;
    line-height: 1.08;
    letter-spacing: -0.03em;
    color: #0f172a;
    margin-bottom: 24px;
  }}
  .subtitle {{
    font-size: {sub_size}px;
    line-height: 1.45;
    color: #475569;
    max-width: 1120px;
    margin-bottom: 42px;
  }}
  .pills {{
    display: flex;
    flex-wrap: wrap;
    gap: 14px;
    margin-bottom: 48px;
  }}
  .pill {{
    padding: 12px 22px;
    border-radius: 9999px;
    background: color-mix(in srgb, {accent} 8%, #ffffff);
    border: 1.5px solid color-mix(in srgb, {accent} 25%, #ffffff);
    color: {accent_dark};
    font-size: {pill_size}px;
    font-weight: 600;
  }}
  .footer {{
    display: flex;
    flex-direction: {foot_dir};
    align-items: {foot_align};
    justify-content: space-between;
    gap: {foot_gap};
    padding-top: 28px;
    border-top: 1.5px solid #e2e8f0;
    font-size: {foot_size}px;
    color: #64748b;
    font-weight: 600;
  }}
  .footer strong {{
    color: {accent};
  }}
  {poster_css}
  {anim_css}
  {logo_css_override}
</style>
</head>
<body>
  {poster_html}
  <div class="blob1"></div>
  <div class="blob2"></div>
  <div class="card">
    <div class="brand-row">
      {logo_html}
      <div class="eyebrow">{esc(eyebrow)}</div>
    </div>
    <h1>{esc(title)}</h1>
    <p class="subtitle">{esc(subtitle)}</p>
    <div class="pills">{pills_html}</div>
    <div class="footer">
      <span>{esc(brand.name)} · {esc(brand.tagline)}</span>
      <strong>{footer_right}</strong>
    </div>
  </div>
</body>
</html>"""


def render_branded_card(
    browser: "Browser",
    out_png: Path,
    *,
    brand: BrandTheme,
    width: int = 1920,
    height: int = 1080,
    eyebrow: str,
    title: str,
    subtitle: str,
    pills: list[str],
    footer: str | None = None,
    background_image: Path | None = None,
) -> Path:
    """Render a crisp 1080p or vertical branded card (with optional AI poster backdrop) to PNG via Playwright."""
    card_html = _build_card_html(
        brand=brand,
        width=width,
        height=height,
        eyebrow=eyebrow,
        title=title,
        subtitle=subtitle,
        pills=pills,
        footer=footer,
        background_image=background_image,
        animated=False,
    )
    ctx = browser.new_context(viewport={"width": width, "height": height}, device_scale_factor=1)
    try:
        page = ctx.new_page()
        page.set_content(card_html, wait_until="load")
        out_png.parent.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(out_png), type="png")
    finally:
        ctx.close()
    return out_png


def render_animated_card(
    browser: "Browser",
    out_webm_dir: Path,
    *,
    brand: BrandTheme,
    width: int = 1920,
    height: int = 1080,
    duration_sec: float = 4.0,
    eyebrow: str,
    title: str,
    subtitle: str,
    pills: list[str],
    footer: str | None = None,
    background_image: Path | None = None,
) -> Path:
    """Record a motion-graphics intro/outro card with staggered entrance animations via Playwright."""
    card_html = _build_card_html(
        brand=brand,
        width=width,
        height=height,
        eyebrow=eyebrow,
        title=title,
        subtitle=subtitle,
        pills=pills,
        footer=footer,
        background_image=background_image,
        animated=True,
    )
    out_webm_dir.mkdir(parents=True, exist_ok=True)
    ctx = browser.new_context(
        viewport={"width": width, "height": height},
        device_scale_factor=1,
        record_video_dir=str(out_webm_dir),
        record_video_size={"width": width, "height": height},
    )
    try:
        page = ctx.new_page()
        page.set_content(card_html, wait_until="load")
        page.wait_for_timeout(int(round(max(1.0, duration_sec) * 1000)))
        video_path = Path(page.video.path())
    finally:
        ctx.close()
    return video_path