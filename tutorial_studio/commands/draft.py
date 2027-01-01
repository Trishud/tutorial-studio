"""Draft command: auto-generate storyboard from live URL."""

from __future__ import annotations

import argparse
from pathlib import Path

from tutorial_studio.storyboard.loader import draft_storyboard_from_url


def draft_storyboard(args: argparse.Namespace) -> None:
    """Auto-draft a storyboard from a live URL."""
    output = Path(args.output).expanduser().resolve()
    draft_storyboard_from_url(
        args.url,
        output,
        brand_name=args.brand_name,
        force=args.force,
    )
    print(f"✅ Drafted storyboard: {output}")
    print(f"   Edit and build with: tutorial-studio build {output}")


def add_draft_parser(subparsers: argparse._SubParsersAction) -> None:
    p = subparsers.add_parser("draft", help="Auto-draft storyboard from live URL")
    p.add_argument("url", help="URL of the web app to analyze")
    p.add_argument("-o", "--output", required=True, help="Output storyboard YAML path")
    p.add_argument("--brand-name", help="Brand name (inferred from page if omitted)")
    p.add_argument("--force", action="store_true", help="Overwrite existing file")
    p.set_defaults(func=draft_storyboard)