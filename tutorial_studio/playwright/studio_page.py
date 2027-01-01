"""StudioPage wrapper over Playwright Page with smooth cursor, highlights, chapter badges & API gate."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Callable

if TYPE_CHECKING:
    from playwright.sync_api import Browser, Locator, Page

from tutorial_studio.config import BrandTheme
from tutorial_studio.overlay.init_script import build_overlay_init_script


class StudioPage:
    """Wrapper over Playwright Page with smooth cursor, highlights, chapter badges & API gate."""

    def __init__(
        self,
        page: "Page",
        brand: BrandTheme,
        api_error_pattern: str = "/api/",
        *,
        fail_on_api_error: bool = True,
        wait_until: str = "load",
        timeout_ms: int = 15000,
    ):
        self.page = page
        self.brand = brand
        self._chapter: tuple[str, str, str] | None = None
        self.api_errors: list[str] = []
        self._api_error_pattern = api_error_pattern
        self._fail_on_api_error = fail_on_api_error
        self._wait_until = wait_until
        self._timeout_ms = timeout_ms

        if fail_on_api_error:
            def _on_response(res) -> None:
                if res.status >= 400 and (not self._api_error_pattern or self._api_error_pattern in res.url):
                    try:
                        body = res.text()[:240]
                    except Exception:
                        body = "<unreadable>"
                    self.api_errors.append(f"HTTP {res.status} {res.request.method} {res.url} :: {body}")

            page.on("response", _on_response)

    def assert_no_api_errors(self, context_label: str) -> None:
        if self._fail_on_api_error and self.api_errors:
            details = "\n  - ".join(self.api_errors)
            raise RuntimeError(f"API error(s) during {context_label}:\n  - {details}")

    def wait(self, seconds: float) -> None:
        if seconds > 0:
            self.page.wait_for_timeout(int(round(seconds * 1000)))

    def ensure_overlay(self) -> None:
        try:
            self.page.evaluate("window.__tsEnsureOverlay && window.__tsEnsureOverlay()")
        except Exception:
            pass

    def goto(self, url: str, wait_until: str | None = None, timeout_ms: int | None = None) -> None:
        self.page.goto(
            url,
            wait_until=wait_until or self._wait_until,
            timeout=timeout_ms or self._timeout_ms,
        )
        self.ensure_overlay()
        if self._chapter:
            n, t, s = self._chapter
            self.set_chapter(n, t, s)
        self.wait(0.35)

    def set_chapter(self, num: str, title: str, subtitle: str = "") -> None:
        self._chapter = (num, title, subtitle)
        self.ensure_overlay()
        self.page.evaluate(
            "([n, t, s]) => window.__tsSetChapter && window.__tsSetChapter(n, t, s)",
            [num, title, subtitle or f"{self.brand.name} · {self.brand.tagline}"],
        )

    def clear_chapter(self) -> None:
        self._chapter = None
        try:
            self.page.evaluate("window.__tsSetChapter && window.__tsSetChapter('', '', '')")
        except Exception:
            pass

    def highlight(self, locator: "Locator", hold_sec: float = 0.0, timeout_ms: int | None = None) -> None:
        self.ensure_overlay()
        locator.wait_for(state="visible", timeout=timeout_ms or self._timeout_ms)
        box = locator.evaluate(
            """el => {
                el.scrollIntoView({ behavior: 'instant', block: 'center', inline: 'nearest' });
                return new Promise(resolve => {
                    requestAnimationFrame(() => requestAnimationFrame(() => {
                        const r = el.getBoundingClientRect();
                        resolve({ x: r.x, y: r.y, width: r.width, height: r.height });
                    }));
                });
            }"""
        )
        if box and box.get("width", 0) > 0 and box.get("height", 0) > 0:
            self.page.evaluate("rect => window.__tsHighlightRect && window.__tsHighlightRect(rect)", box)
            self.page.evaluate(
                "([x, y]) => window.__tsMoveCursor && window.__tsMoveCursor(x, y)",
                [box["x"] + box["width"] * 0.5, box["y"] + box["height"] * 0.5],
            )
        if hold_sec > 0:
            self.wait(hold_sec)

    def clear_highlight(self) -> None:
        try:
            self.page.evaluate("window.__tsHighlightRect && window.__tsHighlightRect(null)")
        except Exception:
            pass

    def smooth_click(
        self,
        locator: "Locator",
        pause_before: float = 0.4,
        pause_after: float = 0.35,
        timeout_ms: int | None = None,
    ) -> None:
        self.ensure_overlay()
        locator.wait_for(state="visible", timeout=timeout_ms or self._timeout_ms)
        box = locator.evaluate(
            """el => {
                el.scrollIntoView({ behavior: 'instant', block: 'center', inline: 'nearest' });
                return new Promise(resolve => {
                    requestAnimationFrame(() => requestAnimationFrame(() => {
                        const r = el.getBoundingClientRect();
                        resolve({ x: r.x, y: r.y, width: r.width, height: r.height });
                    }));
                });
            }"""
        )
        if box and box.get("width", 0) > 0 and box.get("height", 0) > 0:
            self.page.evaluate("rect => window.__tsHighlightRect && window.__tsHighlightRect(rect)", box)
            self.page.evaluate(
                "([x, y]) => window.__tsMoveCursor && window.__tsMoveCursor(x, y)",
                [box["x"] + box["width"] * 0.5, box["y"] + box["height"] * 0.5],
            )
            self.wait(pause_before)
            self.page.evaluate("([x, y]) => window.__tsClickRipple && window.__tsClickRipple(x, y)", [box["x"] + box["width"] * 0.5, box["y"] + box["height"] * 0.5])
            locator.click()
            self.wait(pause_after)

    def smooth_type(
        self,
        locator: "Locator",
        text: str,
        delay_ms: int = 26,
        timeout_ms: int | None = None,
    ) -> None:
        self.ensure_overlay()
        locator.wait_for(state="visible", timeout=timeout_ms or self._timeout_ms)
        box = locator.evaluate(
            """el => {
                el.scrollIntoView({ behavior: 'instant', block: 'center', inline: 'nearest' });
                return new Promise(resolve => {
                    requestAnimationFrame(() => requestAnimationFrame(() => {
                        const r = el.getBoundingClientRect();
                        resolve({ x: r.x, y: r.y, width: r.width, height: r.height });
                    }));
                });
            }"""
        )
        if box and box.get("width", 0) > 0 and box.get("height", 0) > 0:
            self.page.evaluate("rect => window.__tsHighlightRect && window.__tsHighlightRect(rect)", box)
            self.page.evaluate(
                "([x, y]) => window.__tsMoveCursor && window.__tsMoveCursor(x, y)",
                [box["x"] + box["width"] * 0.5, box["y"] + box["height"] * 0.5],
            )
        locator.click()
        locator.fill("")
        for ch in text:
            locator.type(ch, delay=delay_ms)
        self.wait(0.15)

    def smooth_fill(self, locator: "Locator", value: str, timeout_ms: int | None = None) -> None:
        self.ensure_overlay()
        locator.wait_for(state="visible", timeout=timeout_ms or self._timeout_ms)
        box = locator.evaluate(
            """el => {
                el.scrollIntoView({ behavior: 'instant', block: 'center', inline: 'nearest' });
                return new Promise(resolve => {
                    requestAnimationFrame(() => requestAnimationFrame(() => {
                        const r = el.getBoundingClientRect();
                        resolve({ x: r.x, y: r.y, width: r.width, height: r.height });
                    }));
                });
            }"""
        )
        if box and box.get("width", 0) > 0 and box.get("height", 0) > 0:
            self.page.evaluate("rect => window.__tsHighlightRect && window.__tsHighlightRect(rect)", box)
            self.page.evaluate(
                "([x, y]) => window.__tsMoveCursor && window.__tsMoveCursor(x, y)",
                [box["x"] + box["width"] * 0.5, box["y"] + box["height"] * 0.5],
            )
        locator.fill(value)
        self.wait(0.15)

    def smooth_scroll(self, delta_y: int, timeout_ms: int | None = None) -> None:
        self.page.mouse.wheel(0, delta_y)
        self.wait(0.35)

    def set_progress(self, pct: float) -> None:
        try:
            self.page.evaluate("p => window.__tsSetProgress && window.__tsSetProgress(p)", pct)
        except Exception:
            pass


def build_overlay_init_script(brand: BrandTheme) -> str:
    """Re-export for backward compatibility."""
    from tutorial_studio.overlay.init_script import build_overlay_init_script as _build
    return _build(brand)