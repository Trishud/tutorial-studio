"""Voices command: list available TTS voices."""

from __future__ import annotations

import argparse

from tutorial_studio.tts import KOKORO_VOICES, EDGE_VOICES


def list_voices(_args: argparse.Namespace) -> None:
    """List all available TTS voices."""
    print("🎙️  Local Apple Silicon MLX Voices (--provider kokoro · 100% offline, ~25x realtime):")
    for voice_id, desc in KOKORO_VOICES:
        print(f"   {voice_id:<12} — {desc}")
    print("")
    print("🌐 Free Neural Voices (--provider edge · zero API key, requires internet, best for Hindi & Indian English):")
    for voice_id, desc in EDGE_VOICES:
        print(f"   {voice_id:<30} — {desc}")


def add_voices_parser(subparsers: argparse._SubParsersAction) -> None:
    p = subparsers.add_parser("voices", help="List available TTS voices")
    p.set_defaults(func=list_voices)