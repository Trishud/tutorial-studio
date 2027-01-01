"""TTS command: synthesize standalone voiceover clip."""

from __future__ import annotations

import argparse
import time
from pathlib import Path

from tutorial_studio.tts import (
    DEFAULT_EDGE_EN_VOICE,
    DEFAULT_KOKORO_VOICE,
    synthesize_single_clip,
)


def synthesize_clip(args: argparse.Namespace) -> None:
    """Synthesize a single narration clip to MP3."""
    out = Path(args.output).expanduser().resolve()
    t0 = time.monotonic()
    dur = synthesize_single_clip(
        args.text,
        out,
        provider_name=args.provider,
        voice=args.voice or (DEFAULT_KOKORO_VOICE if args.provider == "kokoro" else DEFAULT_EDGE_EN_VOICE),
        speed=args.speed,
        master=args.master,
    )
    dt = time.monotonic() - t0
    print(f"✅ Generated {out} ({dur:.2f}s audio in {dt:.2f}s · provider={args.provider}, master={args.master})")


def add_tts_parser(subparsers: argparse._SubParsersAction) -> None:
    p = subparsers.add_parser("tts", help="Synthesize standalone voiceover MP3")
    p.add_argument("text", help="Narration text to synthesize")
    p.add_argument("-o", "--output", required=True, help="Output MP3 path")
    p.add_argument("--provider", choices=["kokoro", "qwen3", "edge"], default="kokoro", help="TTS provider")
    p.add_argument("--voice", help="Voice ID (default: af_heart for kokoro, en-IN-NeerjaExpressiveNeural for edge)")
    p.add_argument("--speed", type=float, default=1.0, help="Speech speed multiplier")
    p.add_argument("--master", action="store_true", help="Apply studio mastering (EQ, compression, -14 LUFS)")
    p.set_defaults(func=synthesize_clip)