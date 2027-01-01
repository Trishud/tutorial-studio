#!/usr/bin/env python3
"""tutorial-studio — Generic Declarative YouTube Tutorial & Local TTS CLI.

Commands:
    tutorial-studio init <storyboard.yaml> [--force]
    tutorial-studio build <storyboard.yaml> [--base-url ...] [--out-dir ...] [--provider kokoro|edge] [--voice ...] [--bgm ...]
    tutorial-studio tts "Narration text" -o out.mp3 [--provider kokoro|edge] [--voice af_heart] [--speed 1.0] [--master]
    tutorial-studio voices
    tutorial-studio draft <url> -o storyboard.yaml [--brand-name ...] [--force]
    tutorial-studio ui [--port 4190] [--no-browser]
"""

from __future__ import annotations

import argparse
import sys

from tutorial_studio.commands import (
    build_storyboard,
    synthesize_clip,
    init_storyboard,
    list_voices,
    draft_storyboard,
    run_ui,
)
from tutorial_studio.commands.build import add_build_parser
from tutorial_studio.commands.tts import add_tts_parser
from tutorial_studio.commands.init import add_init_parser
from tutorial_studio.commands.voices import add_voices_parser
from tutorial_studio.commands.draft import add_draft_parser
from tutorial_studio.commands.ui import add_ui_parser


def create_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="tutorial-studio",
        description="Declarative YouTube tutorial recorder and local Apple Silicon MLX voiceover studio",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--version", action="version", version="%(prog)s 0.2.0")

    subparsers = parser.add_subparsers(dest="command", required=True, metavar="COMMAND")

    # Build command (most complex, defined separately)
    add_build_parser(subparsers)

    # Other commands
    add_tts_parser(subparsers)
    add_init_parser(subparsers)
    add_voices_parser(subparsers)
    add_draft_parser(subparsers)
    add_ui_parser(subparsers)

    return parser


def add_build_parser(subparsers: argparse._SubParsersAction) -> None:
    p = subparsers.add_parser("build", help="Render tutorial from storyboard")
    p.add_argument("storyboard", help="Storyboard YAML/JSON file")
    p.add_argument("--slug", help="Output filename prefix (default: storyboard stem)")
    p.add_argument("--renderer", choices=["playwright", "hyperframes"], help="Rendering backend")
    p.add_argument("--base-url", help="Base URL of target web app (overrides storyboard)")
    p.add_argument("--brand-file", help="Brand override YAML/JSON file")
    p.add_argument("--out-dir", help="Output directory (default: storyboard's output_dir)")
    p.add_argument("--provider", choices=["kokoro", "qwen3", "edge"], help="TTS provider")
    p.add_argument("--voice", help="Voice ID")
    p.add_argument("--speed", type=float, help="Speech speed multiplier")
    p.add_argument("--bgm", help="Background music file path")
    p.add_argument("--orientation", choices=["horizontal", "vertical", "both"], help="Video orientation")
    p.add_argument("--burn-captions", action="store_true", help="Burn captions onto video")
    p.add_argument("--caption-style", choices=["pill", "karaoke"], help="Caption style")
    p.add_argument("--skip-qa", action="store_true", help="Skip post-render QA checks")
    p.add_argument("--skip-hf-check", action="store_true", help="Skip HyperFrames preflight check")
    p.add_argument("--hf-quality", choices=["draft", "looks", "delivery"], help="HyperFrames render quality")
    p.add_argument("--hf-fps", type=int, help="HyperFrames target FPS")
    p.add_argument("--export-hf-project", help="Export HyperFrames project directory")
    p.set_defaults(func=build_storyboard)


def main() -> None:
    parser = create_parser()
    args = parser.parse_args()

    if not hasattr(args, "func"):
        parser.print_help()
        sys.exit(1)

    try:
        args.func(args)
    except SystemExit as e:
        sys.exit(e.code)
    except KeyboardInterrupt:
        print("\n⚠️  Interrupted", file=sys.stderr)
        sys.exit(130)
    except Exception as e:
        print(f"❌ Error: {e}", file=sys.stderr)
        if "--debug" in sys.argv:
            import traceback
            traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()