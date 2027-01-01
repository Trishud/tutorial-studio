"""Filesystem utilities: path resolution, sanitization, etc."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Any


def _resolve_url(base_url: str, target: str) -> str:
    if target.startswith(("http://", "https://", "file://")):
        return target
    return f"{base_url.rstrip('/')}/{target.lstrip('/')}"


def sanitize_filename_token(value: str, fallback: str = "item") -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9_-]+", "_", value.strip()).strip("_")
    return cleaned or fallback


def _resolve_storyboard_path(raw: Any, sb_dir: Path, label: str = "Asset") -> Path:
    p = Path(str(raw)).expanduser()
    resolved = p.resolve() if p.is_absolute() else (sb_dir / p).resolve()
    if not resolved.exists():
        raise SystemExit(f"{label} file not found: {resolved}")
    return resolved


def _resolve_visual_paths(raw_visual: Any, sb_dir: Path) -> dict[str, Any]:
    if not isinstance(raw_visual, dict):
        return {}
    vis = dict(raw_visual)
    for key, label in (
        ("image", "Scene visual image"),
        ("background_image", "Scene background image"),
        ("logo_image", "Brand lockup logo image"),
    ):
        if vis.get(key):
            vis[key] = str(_resolve_storyboard_path(vis[key], sb_dir, label))
    if isinstance(vis.get("cards"), list):
        resolved_cards = []
        for card in vis["cards"]:
            if isinstance(card, dict):
                c = dict(card)
                if c.get("image"):
                    c["image"] = str(_resolve_storyboard_path(c["image"], sb_dir, "Card image"))
                resolved_cards.append(c)
            else:
                resolved_cards.append(card)
        vis["cards"] = resolved_cards
    return vis


def _resolve_card_image(section: dict[str, Any] | None, orientation: str, sb_dir: Path) -> Path | None:
    if not section:
        return None
    raw = section.get("poster") or section.get("image")
    if not raw:
        return None
    if isinstance(raw, dict):
        raw = raw.get(orientation) or raw.get("horizontal") or raw.get("vertical")
    if not raw:
        return None
    p = Path(str(raw)).expanduser()
    resolved = p.resolve() if p.is_absolute() else (sb_dir / p).resolve()
    if not resolved.exists():
        raise SystemExit(f"Poster/image file not found: {resolved}")
    return resolved


def _load_brand_override(brand_file_arg: str) -> tuple[dict[str, Any], str | None]:
    import json
    import yaml
    p = Path(brand_file_arg).expanduser().resolve()
    if not p.exists():
        raise SystemExit(f"Brand override file not found: {p}")
    raw = p.read_text(encoding="utf-8")
    data = json.loads(raw) if p.suffix.lower() == ".json" else yaml.safe_load(raw)
    if not isinstance(data, dict):
        raise SystemExit(f"Brand override file must be a YAML/JSON object: {p}")
    brand_map = dict(data["brand"]) if isinstance(data.get("brand"), dict) else dict(data)
    base_url_override = data.get("base_url") or brand_map.pop("base_url", None)
    return brand_map, (str(base_url_override).rstrip("/") if base_url_override else None)


def _maybe_extract_word_ts(audio_path: Path | None, vis: dict[str, Any], cache_dir: Path) -> list[dict[str, Any]] | None:
    """Extract cached Whisper word timestamps for kinetic voice-synced scenes."""
    if audio_path is None or not vis:
        return None
    vtype = str(vis.get("type") or "").lower()
    want_sync = bool(vis.get("voice_sync", vtype == "kinetic_hook"))
    if not want_sync:
        return None
    from tutorial_studio.audio.captions import extract_word_timestamps_whisper

    words = extract_word_timestamps_whisper(audio_path, cache_dir=cache_dir)
    return words or None


def _generate_cache_key(provider: str, model_sig: str, voice: str, edge_rate: str, speed: float, spoken: str) -> str:
    return hashlib.sha256(
        f"{provider}|{model_sig}|{voice}|{edge_rate}|{speed}|{spoken}".encode()
    ).hexdigest()[:12]


def _is_valid_cached_audio(path: Path) -> bool:
    if not path.exists() or path.stat().st_size == 0:
        return False
    try:
        from tutorial_studio.utils.ffmpeg import probe_duration
        return probe_duration(path) > 0
    except Exception:
        return False