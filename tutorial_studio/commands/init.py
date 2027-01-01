"""Init command: create starter storyboard."""

from __future__ import annotations

import argparse
from pathlib import Path

from tutorial_studio.storyboard.loader import create_starter_storyboard


def init_storyboard(args: argparse.Namespace) -> None:
    """Create a starter storyboard YAML file."""
    target = Path(args.path)
    create_starter_storyboard(target, force=args.force)
    print(f"✅ Created starter storyboard: {target}")
    print(f"   Build it with: tutorial-studio build {target}")


def add_init_parser(subparsers: argparse._SubParsersAction) -> None:
    p = subparsers.add_parser("init", help="Create a starter storyboard YAML")
    p.add_argument("path", help="Output storyboard file path (e.g., walkthrough.yaml)")
    p.add_argument("--force", action="store_true", help="Overwrite existing file")
    p.set_defaults(func=init_storyboard)