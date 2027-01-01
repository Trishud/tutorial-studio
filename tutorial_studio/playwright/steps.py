"""Declarative browser automation step execution."""

from __future__ import annotations

from typing import Any

from tutorial_studio.config import BrandTheme
from tutorial_studio.playwright.studio_page import StudioPage
from tutorial_studio.utils.fs import _resolve_url


def _execute_declarative_steps(
    studio: StudioPage,
    base_url: str,
    steps: list[dict[str, Any]],
    scene_label: str,
) -> None:
    """Execute a list of declarative steps on a StudioPage."""
    for step_idx, raw_step in enumerate(steps, start=1):
        if not isinstance(raw_step, dict) or len(raw_step) != 1:
            raise ValueError(f"[{scene_label}] Step #{step_idx} must be a single-key mapping: {raw_step!r}")

        if "goto" in raw_step:
            cfg = raw_step["goto"]
            if isinstance(cfg, dict):
                target = str(cfg["url"])
                wait_until = cfg.get("wait_until")
                timeout_ms = int(cfg["timeout_ms"]) if "timeout_ms" in cfg else None
                studio.goto(_resolve_url(base_url, target), wait_until=wait_until, timeout_ms=timeout_ms)
            else:
                studio.goto(_resolve_url(base_url, str(cfg)))

        elif "wait" in raw_step:
            studio.wait(float(raw_step["wait"]))

        elif "click" in raw_step:
            cfg = raw_step["click"]
            sel = cfg if isinstance(cfg, str) else cfg["selector"]
            studio.smooth_click(studio.page.locator(sel).first)

        elif "type" in raw_step:
            cfg = raw_step["type"]
            studio.smooth_type(
                studio.page.locator(cfg["selector"]).first,
                str(cfg["text"]),
                delay_ms=int(cfg.get("delay_ms", 26)),
            )

        elif "fill" in raw_step:
            cfg = raw_step["fill"]
            studio.smooth_fill(studio.page.locator(cfg["selector"]).first, str(cfg["value"]))

        elif "select" in raw_step:
            cfg = raw_step["select"]
            if not any(k in cfg for k in ("label", "value", "index")):
                raise ValueError(
                    f"[{scene_label}] 'select' step must specify one of 'label', 'value', or 'index': {cfg!r}"
                )
            loc = studio.page.locator(cfg["selector"]).first
            studio.smooth_click(loc, pause_before=0.25, pause_after=0.15)
            if "label" in cfg:
                loc.select_option(label=str(cfg["label"]))
            elif "value" in cfg:
                loc.select_option(value=str(cfg["value"]))
            elif "index" in cfg:
                loc.select_option(index=int(cfg["index"]))
            studio.wait(0.25)

        elif "highlight" in raw_step:
            cfg = raw_step["highlight"]
            sel = cfg if isinstance(cfg, str) else cfg["selector"]
            hold = 1.0 if isinstance(cfg, str) else float(cfg.get("hold", 1.0))
            clear = True if isinstance(cfg, str) else bool(cfg.get("clear", True))
            studio.highlight(studio.page.locator(sel).first, hold_sec=hold)
            if clear:
                studio.clear_highlight()

        elif "clear_highlight" in raw_step:
            studio.clear_highlight()

        elif "scroll" in raw_step:
            studio.smooth_scroll(int(raw_step["scroll"]))

        elif "wait_visible" in raw_step:
            cfg = raw_step["wait_visible"]
            if isinstance(cfg, dict):
                sel = str(cfg["selector"])
                timeout_ms = int(cfg.get("timeout_ms", studio._timeout_ms))
            else:
                sel = str(cfg)
                timeout_ms = studio._timeout_ms
            studio.page.locator(sel).first.wait_for(state="visible", timeout=timeout_ms)

        else:
            raise ValueError(f"[{scene_label}] Unknown declarative step: {raw_step!r}")

        studio.assert_no_api_errors(f"{scene_label} (step #{step_idx})")