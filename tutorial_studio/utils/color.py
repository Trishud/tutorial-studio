"""Color validation utilities."""

from __future__ import annotations

import re

_CSS_COLOR_RE = re.compile(
    r"^(#[0-9a-fA-F]{3,8}|(?:rgb|rgba|hsl|hsla)\([0-9.,%\s/]+\)|[a-zA-Z]{3,24})$"
)


def validate_css_color(value: str, fallback: str) -> str:
    candidate = value.strip()
    if _CSS_COLOR_RE.match(candidate):
        return candidate
    return fallback