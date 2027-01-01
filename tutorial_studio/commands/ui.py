"""UI command: launch local web workbench."""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path


def run_ui(args: argparse.Namespace) -> None:
    """Launch the local web workbench."""
    ui_dir = Path(__file__).parent.parent.parent / "studio_ui"
    if not ui_dir.exists():
        raise SystemExit(f"Studio UI not found at {ui_dir}")

    # Start the server
    server_script = Path(__file__).parent.parent / "ui" / "server.py"
    if not server_script.exists():
        raise SystemExit(f"Server script not found at {server_script}")

    cmd = [sys.executable, str(server_script)]
    if args.port:
        cmd.extend(["--port", str(args.port)])
    if args.no_browser:
        cmd.append("--no-browser")

    print(f"🌐 Starting Tutorial Studio workbench on http://127.0.0.1:{args.port or 4190} ...", flush=True)
    try:
        subprocess.run(cmd, check=True)
    except KeyboardInterrupt:
        print("\n👋 Workbench stopped.")


def add_ui_parser(subparsers: argparse._SubParsersAction) -> None:
    p = subparsers.add_parser("ui", help="Launch local web workbench")
    p.add_argument("--port", type=int, default=4190, help="Port to serve on (default: 4190)")
    p.add_argument("--no-browser", action="store_true", help="Don't open browser automatically")
    p.set_defaults(func=run_ui)