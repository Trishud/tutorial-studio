"""Storyboard loading and validation."""

from __future__ import annotations

import json
import os
import yaml
from pathlib import Path
from typing import Any

from tutorial_studio.config import Storyboard
from tutorial_studio.utils.fs import sanitize_filename_token


STARTER_YAML = """# Generic Tutorial Studio Storyboard
# Build with: tutorial-studio build storyboard.yaml
slug: product_walkthrough
base_url: "https://example.com"
output_dir: "./tutorial_output"
fail_on_api_error: true
api_error_pattern: "/api/"
wait_until: "load"
timeout_ms: 15000

brand:
  name: "MyProduct"
  tagline: "Product Walkthrough"
  logo_letter: "M"
  accent_color: "#2563eb"
  accent_dark: "#1d4ed8"
  website: "https://example.com"

audio:
  # provider: kokoro (100% local Apple Silicon MLX) | edge (free Microsoft Neural, great for Hindi)
  provider: "kokoro"
  voice: "af_heart"   # kokoro: af_heart, am_michael, bf_emma, bm_george | edge: en-IN-NeerjaExpressiveNeural, hi-IN-SwaraNeural
  speed: 1.0
  # bgm: "~/Music/soft-background.mp3"
  pronunciation:
    API: "A P I"
    GSTIN: "G S T I N"
    GPS: "G P S"

youtube:
  title: "MyProduct — Complete Walkthrough Tutorial"
  description: "Step-by-step product walkthrough showing key features in action."
  tags: "Product Demo, Tutorial, Walkthrough"
  intro_label: "Introduction"
  outro_label: "Summary"

# Optional login flow (credentials can also come from TUTORIAL_EMAIL / TUTORIAL_PASSWORD env vars)
# auth:
#   login_url: "/login"
#   email_selector: "input[type='email']"
#   password_selector: "input[type='password']"
#   submit_selector: "button[type='submit']"
#   email: "demo@example.com"
#   password: "password123"
#   wait_url_not_contains: "login"

# Optional intro card (omit for direct-to-screen recordings)
intro:
  eyebrow: "Product Walkthrough"
  title: "Getting Started Guide"
  subtitle: "A fast, clear overview of the core workflow in under two minutes."
  pills: ["Live 1080p Demo", "Step-by-Step"]
  narration: "Welcome to MyProduct. In this quick walkthrough, we will explore the main interface and core workflow."

# Optional outro card
outro:
  eyebrow: "Ready to Try It?"
  title: "Get Started Today"
  subtitle: "Visit our website to explore the live platform."
  pills: ["Fast Setup", "Built for Teams"]
  narration: "Thanks for watching. Visit our website to get started today."

scenes:
  - id: "01_overview"
    title: "Home Overview"
    subtitle: "Landing Page & Key Actions"
    narration: "Start on the main page where key navigation and documentation are immediately accessible."
    steps:
      - goto: "/"
      - wait: 0.6
      - highlight: { selector: "h1", hold: 1.2 }
      - scroll: 240
"""


def load_storyboard(path: Path) -> Storyboard:
    """Load and validate a storyboard from YAML or JSON file."""
    if not path.exists():
        raise SystemExit(f"Storyboard not found: {path}")

    raw_text = path.read_text(encoding="utf-8")
    loaded = json.loads(raw_text) if path.suffix.lower() == ".json" else yaml.safe_load(raw_text)

    return validate_storyboard(loaded, path)


def validate_storyboard(cfg: Any, sb_path: Path) -> Storyboard:
    """Validate raw config dict into a Storyboard model."""
    if not isinstance(cfg, dict):
        raise SystemExit(f"Storyboard must be a YAML/JSON object: {sb_path}")

    # Apply defaults and validation via Pydantic
    try:
        storyboard = Storyboard(**cfg)
    except Exception as e:
        raise SystemExit(f"Storyboard validation failed: {e}")

    # Additional validation for steps (declarative actions)
    for idx, scene in enumerate(storyboard.scenes, start=1):
        if scene.steps:
            for step_idx, step in enumerate(scene.steps, start=1):
                if not isinstance(step, dict) or len(step) != 1:
                    raise SystemExit(
                        f"Scene #{idx} step #{step_idx} must be a single-key mapping: {step!r}"
                    )
                action = list(step.keys())[0]
                valid_actions = {
                    "goto", "wait", "click", "type", "fill", "select",
                    "highlight", "clear_highlight", "scroll", "wait_visible"
                }
                if action not in valid_actions:
                    raise SystemExit(
                        f"Scene #{idx} step #{step_idx} unknown action '{action}'. "
                        f"Valid: {', '.join(sorted(valid_actions))}"
                    )

    return storyboard


def create_starter_storyboard(target: Path, force: bool = False) -> Path:
    """Create a starter storyboard file."""
    if target.exists() and not force:
        raise SystemExit(f"File already exists: {target} (use --force to overwrite)")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(STARTER_YAML, encoding="utf-8")
    return target


def _scrape_url_for_draft(url: str) -> dict[str, Any]:
    """Scrape a URL to auto-draft a storyboard (requires Playwright)."""
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        try:
            ctx = browser.new_context(viewport={"width": 1440, "height": 900})
            page = ctx.new_page()
            page.goto(url, wait_until="domcontentloaded", timeout=20000)
            page.wait_for_timeout(1200)
            info = page.evaluate(
                """() => {
      const title = (document.title || '').trim();
      const metaDesc = (document.querySelector('meta[name="description"]')?.content || '').trim();
      const themeColor = (document.querySelector('meta[name="theme-color"]')?.content || '').trim();
      const h1El = document.querySelector('h1');
      const h1 = h1El ? h1El.innerText.trim().replace(/\\s+/g, ' ') : '';

      const rgbToHex = (rgb) => {
        const m = rgb && rgb.match(/rgba?\\((\\d+),\\s*(\\d+),\\s*(\\d+)/);
        if (!m) return null;
        const [r, g, b] = [Number(m[1]), Number(m[2]), Number(m[3])];
        const spread = Math.max(r, g, b) - Math.min(r, g, b);
        const luma = 0.299 * r + 0.587 * g + 0.114 * b;
        if (spread < 36 || luma > 210 || luma < 25) return null;
        return '#' + [r, g, b].map(x => x.toString(16).padStart(2, '0')).join('');
      };

      let accent = /^#[0-9a-fA-F]{6}$/.test(themeColor) ? themeColor : null;
      if (!accent) {
        for (const el of document.querySelectorAll('a, button')) {
          const bg = rgbToHex(getComputedStyle(el).backgroundColor);
          if (bg) { accent = bg; break; }
        }
      }

      const sections = [];
      const seen = new Set();
      for (const el of document.querySelectorAll('h2, [role="tab"], section h3')) {
        const txt = (el.innerText || '').trim().replace(/\\s+/g, ' ');
        const rect = el.getBoundingClientRect();
        if (!txt || txt.length < 3 || txt.length > 64 || rect.width === 0 || rect.height === 0) continue;
        if (seen.has(txt)) continue;
        seen.add(txt);
        sections.push(txt);
      }

      return { title, metaDesc, themeColor, h1, accent, sections: sections.slice(0, 8) };
    }"""
            )
        finally:
            browser.close()

    return info


def draft_storyboard_from_url(
    url: str,
    output: Path,
    brand_name: str | None = None,
    force: bool = False,
) -> Path:
    """Auto-draft a storyboard from a live URL."""
    if output.exists() and not force:
        raise SystemExit(f"File already exists: {output} (use --force to overwrite)")

    info = _scrape_url_for_draft(url)

    # Build a basic storyboard from scraped info
    title = info.get("title") or "Product Walkthrough"
    desc = info.get("metaDesc") or info.get("h1") or "A guided tour of the product."
    accent = info.get("accent") or "#2563eb"
    sections = info.get("sections", [])

    # Derive brand name
    if not brand_name:
        brand_name = title.split("—")[0].split("-")[0].split("|")[0].strip()
        if not brand_name:
            brand_name = "MyProduct"

    # Generate scene steps from sections
    scenes = []
    for idx, section in enumerate(sections[:6], start=1):
        scenes.append({
            "id": f"{idx:02d}_{sanitize_filename_token(section.lower())}",
            "chapter_num": f"{idx:02d}",
            "title": section,
            "subtitle": "",
            "narration": f"Next, let's look at {section.lower()} where key functionality is available.",
            "steps": [
                {"goto": "/"},
                {"wait": 0.6},
                {"highlight": {"selector": f"text={section}", "hold": 1.0}},
            ],
        })

    if not scenes:
        scenes.append({
            "id": "01_overview",
            "chapter_num": "01",
            "title": "Overview",
            "subtitle": "Main Interface",
            "narration": "Let's explore the main interface and key features.",
            "steps": [
                {"goto": "/"},
                {"wait": 0.6},
                {"highlight": {"selector": "h1", "hold": 1.2}},
            ],
        })

    storyboard = {
        "slug": sanitize_filename_token(brand_name.lower()),
        "base_url": url,
        "output_dir": "./tutorial_output",
        "brand": {
            "name": brand_name,
            "tagline": "Product Walkthrough",
            "logo_letter": brand_name[0].upper(),
            "accent_color": accent,
            "accent_dark": _darken_color(accent),
            "website": url,
        },
        "audio": {
            "provider": "kokoro",
            "voice": "af_heart",
            "speed": 1.0,
        },
        "youtube": {
            "title": f"{brand_name} — Complete Walkthrough Tutorial",
            "description": desc,
            "tags": "Product Demo, Tutorial, Walkthrough",
        },
        "intro": {
            "eyebrow": "Product Walkthrough",
            "title": f"Getting Started with {brand_name}",
            "subtitle": desc,
            "pills": ["Live Demo", "Step-by-Step"],
            "narration": f"Welcome to {brand_name}. In this walkthrough, we'll explore the main features.",
        },
        "outro": {
            "eyebrow": "Ready to Try It?",
            "title": "Get Started Today",
            "subtitle": f"Visit {url} to explore the live platform.",
            "pills": ["Fast Setup", "Built for Teams"],
            "narration": f"Thanks for watching. Visit {url} to get started today.",
        },
        "scenes": scenes,
    }

    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(yaml.dump(storyboard, sort_keys=False, allow_unicode=True), encoding="utf-8")
    return output


def _darken_color(hex_color: str) -> str:
    """Darken a hex color by ~20%."""
    hex_color = hex_color.lstrip("#")
    if len(hex_color) != 6:
        return "#1d4ed8"
    try:
        r = int(hex_color[0:2], 16)
        g = int(hex_color[2:4], 16)
        b = int(hex_color[4:6], 16)
        r = max(0, int(r * 0.8))
        g = max(0, int(g * 0.8))
        b = max(0, int(b * 0.8))
        return f"#{r:02x}{g:02x}{b:02x}"
    except Exception:
        return "#1d4ed8"