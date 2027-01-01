"""TTS caching utilities."""

from __future__ import annotations

import asyncio
import concurrent.futures
from pathlib import Path
from typing import Any

from tutorial_studio.config import AudioConfig, RecordedScene, SceneSpec
from tutorial_studio.tts.base import TTSProviderFactory
from tutorial_studio.utils.ffmpeg import probe_duration
from tutorial_studio.utils.fs import _generate_cache_key, _is_valid_cached_audio


def apply_pronunciation(text: str, pronunciation: dict[str, str] | None) -> str:
    if not pronunciation:
        return text
    import re
    keys = sorted((k for k in pronunciation if k), key=len, reverse=True)
    if not keys:
        return text
    parts: list[str] = []
    for k in keys:
        escaped = re.escape(k)
        prefix = r"(?<!\w)" if k[0].isalnum() or k[0] == "_" else ""
        suffix = r"(?!\w)" if k[-1].isalnum() or k[-1] == "_" else ""
        parts.append(f"{prefix}{escaped}{suffix}")
    pattern = re.compile("|".join(parts))
    return pattern.sub(lambda m: pronunciation[m.group(0)], text)


def _run_coro(coro: Any) -> Any:
    """Run an async coroutine safely whether or not an event loop is already running."""
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)
    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
        return pool.submit(asyncio.run, coro).result()


def synthesize_all_narration(
    *,
    intro_narration: str | None,
    outro_narration: str | None,
    scenes: list[SceneSpec],
    cache_dir: Path,
    audio_config: AudioConfig | None = None,
    provider: str | None = None,
    voice: str | None = None,
    speed: float | None = None,
    pronunciation: dict[str, str] | None = None,
    instruct: str | None = None,
) -> tuple[tuple[Path, float] | None, tuple[Path, float] | None, list[RecordedScene]]:
    """Batch-generate cached voiceovers, supporting per-scene voice/provider overrides."""
    cache_dir.mkdir(parents=True, exist_ok=True)

    base_provider = provider or (audio_config.provider if audio_config else "kokoro")
    base_voice = voice or (audio_config.voice if audio_config else "af_heart")
    base_speed = float(speed if speed is not None else (audio_config.speed if audio_config else 1.0))
    eff_pron = pronunciation if pronunciation is not None else (audio_config.pronunciation if audio_config else {})
    base_instruct = instruct if instruct is not None else (audio_config.instruct if audio_config else None)

    from tutorial_studio.utils.fs import sanitize_filename_token

    # (tag, spoken, mp3_path, p_name, p_voice, p_speed, p_instruct, edge_rate)
    items: list[tuple[str, str, Path, str, str, float, str | None, str]] = []
    item_map: dict[str, Path] = {}

    entries: list[tuple[str, str | None, str, str, float, str | None]] = [
        ("intro", intro_narration, base_provider, base_voice, base_speed, base_instruct),
        ("outro", outro_narration, base_provider, base_voice, base_speed, base_instruct),
    ]
    for s in scenes:
        sc_prov = getattr(s, "provider", None) or base_provider
        sc_voice = getattr(s, "voice", None) or base_voice
        sc_speed = float(getattr(s, "speed", None) if getattr(s, "speed", None) is not None else base_speed)
        sc_instruct = getattr(s, "instruct", None) if getattr(s, "instruct", None) is not None else base_instruct
        entries.append((s.id, s.narration, sc_prov, sc_voice, sc_speed, sc_instruct))

    for tag, raw_text, p_name, p_voice, p_speed, p_instruct in entries:
        if raw_text is None:
            continue
        spoken = apply_pronunciation(raw_text, eff_pron)
        if not spoken.strip():
            raise ValueError(f"Narration text for {tag!r} cannot be empty.")
        safe_tag = sanitize_filename_token(tag, "scene")
        edge_rate = _speed_to_edge_rate(p_speed) if p_name == "edge" else "+0%"
        key = _generate_cache_key(p_name, p_name, p_voice, edge_rate, p_speed, f"{p_instruct or ''}|{spoken}" if p_name == "qwen3" else spoken)
        mp3_path = cache_dir / f"{safe_tag}_{p_name}_{key}.mp3"
        items.append((tag, spoken, mp3_path, p_name, p_voice, p_speed, p_instruct, edge_rate))
        item_map[tag] = mp3_path

    missing = [it for it in items if not _is_valid_cached_audio(it[2])]

    if missing:
        providers_cache: dict[str, Any] = {}
        for p_name in sorted({it[3] for it in missing}):
            providers_cache[p_name] = TTSProviderFactory.create(p_name)

        non_edge = [it for it in missing if it[3] != "edge"]
        edge_items = [it for it in missing if it[3] == "edge"]

        for tag, spoken, out_mp3, p_name, p_voice, p_speed, p_instruct, _ in non_edge:
            prov = providers_cache[p_name]
            if p_name == "kokoro":
                print(f"🎙️  Generating [{tag}] locally with Kokoro-82M ({p_voice})...", flush=True)
                prov.synthesize(spoken, out_mp3, voice=p_voice, speed=p_speed, master=False)
            elif p_name == "qwen3":
                print(f"🎙️  Generating [{tag}] locally with Qwen3-TTS VoiceDesign...", flush=True)
                prov.synthesize(spoken, out_mp3, speed=p_speed, master=False, instruct=p_instruct or "")
            else:
                raise ValueError(f"Unsupported provider: {p_name!r}")
            print(f"   ✅ [{tag}] synthesized", flush=True)

        if edge_items:
            async def _run_edge() -> None:
                prov = providers_cache["edge"]
                for tag, spoken, out_mp3, _, p_voice, _, _, edge_rate in edge_items:
                    print(f"🎙️  [edge:{p_voice}] Generating {tag}...", flush=True)
                    await prov._synthesize_one(spoken, p_voice, out_mp3, rate=edge_rate)

            _run_coro(_run_edge())
    else:
        print(f"🎙️  Using {len(items)} cached voiceover(s) ({base_provider}:{base_voice})", flush=True)

    intro_res = (
        (item_map["intro"], probe_duration(item_map["intro"])) if "intro" in item_map else None
    )
    outro_res = (
        (item_map["outro"], probe_duration(item_map["outro"])) if "outro" in item_map else None
    )
    recorded: list[RecordedScene] = []
    for sc in scenes:
        mp3_path = item_map[sc.id]
        recorded.append(RecordedScene(spec=sc, audio_path=mp3_path, audio_duration=probe_duration(mp3_path)))

    return intro_res, outro_res, recorded


def synthesize_single_clip(
    text: str,
    out_mp3: Path,
    *,
    provider_name: str = "kokoro",
    voice: str = "af_heart",
    speed: float = 1.0,
    rate: str | None = None,
    master: bool = False,
    pronunciation: dict[str, str] | None = None,
    instruct: str | None = None,
) -> float:
    """Standalone helper to synthesize one narration clip (optionally studio-mastered)."""
    spoken_text = apply_pronunciation(text, pronunciation)
    if not spoken_text.strip():
        raise ValueError("Narration text cannot be empty.")

    out_mp3.parent.mkdir(parents=True, exist_ok=True)

    provider = TTSProviderFactory.create(provider_name)

    if provider_name == "edge":
        edge_rate = _speed_to_edge_rate(speed, rate)
        if master:
            raw_mp3 = out_mp3.with_name(f".{out_mp3.stem}.raw.mp3")
            try:
                _run_coro(provider._synthesize_one(spoken_text, voice, raw_mp3, rate=edge_rate))
                _master_mp3_in_place(raw_mp3, out_mp3)
            finally:
                raw_mp3.unlink(missing_ok=True)
        else:
            _run_coro(provider._synthesize_one(spoken_text, voice, out_mp3, rate=edge_rate))
    else:
        provider.synthesize(
            spoken_text,
            out_mp3,
            voice=voice,
            speed=speed,
            master=master,
            instruct=instruct,
        )

    return probe_duration(out_mp3)


def _master_mp3_in_place(src_mp3: Path, dst_mp3: Path, label: str = "master_single") -> None:
    from tutorial_studio.utils.ffmpeg import run_cmd, probe_duration
    from tutorial_studio.tts.kokoro import _measure_two_pass_loudnorm, STUDIO_VOX_FILTERS, LOUDNORM_FILTER

    tmp_mp3 = dst_mp3.with_name(f".{dst_mp3.stem}.master.tmp.mp3")
    try:
        loudnorm = _measure_two_pass_loudnorm(src_mp3, STUDIO_VOX_FILTERS)
        run_cmd(
            [
                "ffmpeg", "-y", "-v", "error",
                "-i", str(src_mp3),
                "-af", loudnorm,
                "-c:a", "libmp3lame", "-b:a", "192k", "-ar", "48000",
                str(tmp_mp3),
            ],
            f"ffmpeg:{label}",
        )
        probe_duration(tmp_mp3)
        tmp_mp3.replace(dst_mp3)
    finally:
        tmp_mp3.unlink(missing_ok=True)


def _speed_to_edge_rate(speed: float, rate: str | None = None) -> str:
    if rate is not None:
        return rate
    pct = int(round((speed - 1.0) * 100))
    return f"{pct:+d}%"