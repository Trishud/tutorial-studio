"""Build command: render tutorial from storyboard."""

from __future__ import annotations

import argparse
import time
from pathlib import Path
from typing import Any

from tutorial_studio.config import (
    AssemblyResult,
    BrandTheme,
    RecordedScene,
    SceneSpec,
)
from tutorial_studio.hyperframes import HyperFramesSceneInput
from tutorial_studio.storyboard.loader import load_storyboard
from tutorial_studio.tts import (
    DEFAULT_EDGE_EN_VOICE,
    DEFAULT_KOKORO_VOICE,
    synthesize_all_narration,
    synthesize_single_clip,
)
from tutorial_studio.audio import (
    master_audio_timeline,
    mux_video_and_audio,
    write_srt_and_chapters,
    burn_captions_on_video,
    build_karaoke_timeline,
    ensure_procedural_bgm,
    extract_mouth_cues,
    resolve_scene_sfx,
)
from tutorial_studio.cards import render_animated_card, render_branded_card
from tutorial_studio.playwright import StudioPage, _execute_declarative_steps
from tutorial_studio.hyperframes import (
    HyperFramesSceneInput as HFSceneInput,
    compile_and_render_hyperframes,
    render_thumbnail_with_hyperframes,
    slice_playwright_recording,
)
from tutorial_studio.utils.ffmpeg import get_h264_encoder_args, probe_duration, run_video_qa_checks
from tutorial_studio.utils.fs import (
    _resolve_card_image,
    _resolve_storyboard_path,
    _resolve_visual_paths,
    sanitize_filename_token,
)


def _resolve_url(base_url: str, target: str) -> str:
    if target.startswith(("http://", "https://", "file://")):
        return target
    return f"{base_url.rstrip('/')}/{target.lstrip('/')}"


def _capture_auth_state(
    browser: Any,
    auth_cfg: dict[str, Any],
    *,
    base_url: str,
    api_error_pattern: str,
    wait_until: str,
    timeout_ms: int,
) -> dict[str, Any]:
    for req in ("login_url", "email_selector", "password_selector", "submit_selector"):
        if not auth_cfg.get(req):
            raise SystemExit(f"Storyboard 'auth.{req}' is required when auth is configured.")
    import os
    email = os.environ.get("TUTORIAL_EMAIL") or auth_cfg.get("email", "")
    password = os.environ.get("TUTORIAL_PASSWORD") or auth_cfg.get("password", "")
    if not email or not password:
        raise SystemExit(
            "Auth requires credentials via TUTORIAL_EMAIL / TUTORIAL_PASSWORD env vars "
            "or auth.email / auth.password in the storyboard."
        )

    print("🔐 Capturing authenticated session (in-memory)...", flush=True)
    auth_ctx = browser.new_context(viewport={"width": 1920, "height": 1080})
    try:
        ap = auth_ctx.new_page()
        auth_errors: list[str] = []

        def _on_auth_res(res) -> None:
            if res.status >= 400 and (not api_error_pattern or api_error_pattern in res.url):
                auth_errors.append(f"HTTP {res.status} {res.request.method} {res.url}")

        ap.on("response", _on_auth_res)
        ap.goto(_resolve_url(base_url, auth_cfg["login_url"]), wait_until=wait_until, timeout=timeout_ms)
        ap.wait_for_selector(auth_cfg["email_selector"], timeout=timeout_ms)
        ap.fill(auth_cfg["email_selector"], email)
        ap.fill(auth_cfg["password_selector"], password)
        ap.click(auth_cfg["submit_selector"])
        wait_not = auth_cfg.get("wait_url_not_contains")
        if wait_not:
            ap.wait_for_url(lambda u: wait_not not in u, timeout=timeout_ms)
        ap.wait_for_load_state(wait_until, timeout=timeout_ms)
        if auth_errors:
            raise RuntimeError("Authentication failed with HTTP error(s): " + "; ".join(auth_errors))
        return auth_ctx.storage_state()
    finally:
        auth_ctx.close()


def build_storyboard(args: argparse.Namespace) -> None:
    """Main build command handler."""
    sb_path = Path(args.storyboard).expanduser().resolve()
    if not sb_path.exists():
        raise SystemExit(f"Storyboard not found: {sb_path}")

    storyboard = load_storyboard(sb_path)

    slug = sanitize_filename_token(str(args.slug or storyboard.slug or sb_path.stem), "tutorial")
    renderer = str(args.renderer or storyboard.renderer).lower()
    if renderer not in ("playwright", "hyperframes"):
        raise SystemExit(f"Unsupported renderer: {renderer!r} (expected 'playwright' or 'hyperframes')")

    # Brand override
    brand_override: dict[str, Any] = {}
    brand_base_url: str | None = None
    if args.brand_file:
        brand_override, brand_base_url = _load_brand_override(args.brand_file)

    needs_browser_steps = any(bool(sc.steps) for sc in storyboard.scenes) or storyboard.auth is not None
    base_url = (args.base_url or brand_base_url or storyboard.base_url or "").rstrip("/")
    if not base_url:
        if renderer == "hyperframes" and not needs_browser_steps:
            from tutorial_studio.config import BrandTheme
            brand = BrandTheme(**{**storyboard.brand.model_dump(), **brand_override})
            base_url = str(brand.website).rstrip("/")
        else:
            raise SystemExit("Storyboard must define base_url (or pass --base-url)")

    out_dir = (
        Path(args.out_dir).expanduser().resolve()
        if args.out_dir
        else (sb_path.parent / storyboard.output_dir).resolve()
    )
    cache_dir = out_dir / ".cache"
    out_dir.mkdir(parents=True, exist_ok=True)
    cache_dir.mkdir(parents=True, exist_ok=True)

    # Merge brand
    b = {**storyboard.brand.model_dump(), **brand_override}
    brand = BrandTheme(
        name=b.get("name", "Product Studio"),
        tagline=b.get("tagline", "Product Walkthrough"),
        logo_letter=b.get("logo_letter", "P"),
        logo_path=b.get("logo_path", ""),
        accent_color=b.get("accent_color", "#2563eb"),
        accent_dark=b.get("accent_dark", "#1d4ed8"),
        website=b.get("website", base_url),
    )

    # Audio config
    audio_cfg = storyboard.audio
    provider = args.provider or audio_cfg.provider
    voice = args.voice or audio_cfg.voice or (
        DEFAULT_KOKORO_VOICE if provider == "kokoro" else DEFAULT_EDGE_EN_VOICE
    )
    speed = float(audio_cfg.speed)
    pronunciation = audio_cfg.pronunciation
    instruct = audio_cfg.instruct

    # BGM (supports external file path or procedural "auto:warm" / "auto:upbeat" / "auto:calm")
    bgm_path: Path | None = None
    raw_bgm_spec = args.bgm or audio_cfg.bgm
    if raw_bgm_spec:
        spec_str = str(raw_bgm_spec).strip()
        if spec_str.lower().startswith("auto:"):
            preset = spec_str.split(":", 1)[1].strip() or "warm"
            bgm_path = ensure_procedural_bgm(preset, cache_dir)
            print(f"🎵 Generated procedural BGM bed ({preset})", flush=True)
        else:
            raw_bgm = Path(spec_str).expanduser()
            bgm_path = raw_bgm.resolve() if raw_bgm.is_absolute() else (sb_path.parent / raw_bgm).resolve()
            if not bgm_path.exists():
                raise SystemExit(f"Background music file not found: {bgm_path}")

    intro_cfg = storyboard.intro
    outro_cfg = storyboard.outro
    yt_cfg = storyboard.youtube

    # Build SceneSpec objects
    scenes: list[SceneSpec] = []
    for idx, sc in enumerate(storyboard.scenes, start=1):
        steps = sc.steps or []
        sc_id = sc.id or sanitize_filename_token(f"{idx:02d}_scene", f"{idx:02d}_scene")
        ch_num = sc.chapter_num or f"{idx:02d}"
        scene_label = f"[{ch_num}] {sc.title}"
        scenes.append(
            SceneSpec(
                id=sc_id,
                chapter_num=ch_num,
                title=sc.title,
                subtitle=sc.subtitle,
                narration=sc.narration,
                post_pause_sec=float(sc.post_pause_sec),
                steps=steps,
                provider=sc.provider,
                voice=sc.voice,
                speed=sc.speed,
                instruct=sc.instruct,
                sfx=list(sc.sfx or []),
                action=(lambda st, _steps=steps, _lbl=scene_label: _execute_declarative_steps(st, base_url, _steps, _lbl)),
            )
        )

    print(f"🎬 tutorial-studio build [{slug}] (brand={brand.name}, provider={provider}, voice={voice})", flush=True)

    # Synthesize all narration
    intro_audio_res, outro_audio_res, recorded_scenes = synthesize_all_narration(
        intro_narration=intro_cfg.narration if intro_cfg else None,
        outro_narration=outro_cfg.narration if outro_cfg else None,
        scenes=scenes,
        cache_dir=cache_dir,
        provider=provider,
        voice=voice,
        speed=speed,
        pronunciation=pronunciation,
        instruct=instruct,
    )

    # Orientation handling
    orientation_raw = str(args.orientation or storyboard.orientation).lower()
    if orientation_raw not in ("horizontal", "vertical", "both"):
        raise SystemExit(
            f"Unsupported orientation: {orientation_raw!r} (expected 'horizontal', 'vertical', or 'both')"
        )
    orientations = ["horizontal", "vertical"] if orientation_raw == "both" else [orientation_raw]
    burn_captions = bool(args.burn_captions or storyboard.burn_captions)
    caption_style = str(args.caption_style or storyboard.caption_style).lower()
    if caption_style not in ("pill", "karaoke"):
        raise SystemExit(f"Unsupported caption style: {caption_style!r} (expected 'pill' or 'karaoke')")
    skip_qa = bool(args.skip_qa)

    for ori in orientations:
        _build_for_orientation(
            orientation=ori,
            args=args,
            storyboard=storyboard,
            sb_path=sb_path,
            slug=slug,
            renderer=renderer,
            base_url=base_url,
            out_dir=out_dir,
            cache_dir=cache_dir,
            brand=brand,
            bgm_path=bgm_path,
            intro_cfg=intro_cfg,
            outro_cfg=outro_cfg,
            yt_cfg=yt_cfg,
            scenes=scenes,
            intro_audio_res=intro_audio_res,
            outro_audio_res=outro_audio_res,
            recorded_scenes=recorded_scenes,
            burn_captions=burn_captions,
            caption_style=caption_style,
            skip_qa=skip_qa,
        )


def _build_for_orientation(
    *,
    orientation: str,
    args: argparse.Namespace,
    storyboard: Any,
    sb_path: Path,
    slug: str,
    renderer: str,
    base_url: str,
    out_dir: Path,
    cache_dir: Path,
    brand: BrandTheme,
    bgm_path: Path | None,
    intro_cfg: Any,
    outro_cfg: Any,
    yt_cfg: Any,
    scenes: list[SceneSpec],
    intro_audio_res: tuple[Path, float] | None,
    outro_audio_res: tuple[Path, float] | None,
    recorded_scenes: list[RecordedScene],
    burn_captions: bool,
    caption_style: str = "pill",
    skip_qa: bool = False,
) -> None:
    work_dir = cache_dir / f"{slug}_{orientation}_work"
    raw_video_dir = work_dir / "raw_video"
    work_dir.mkdir(parents=True, exist_ok=True)
    raw_video_dir.mkdir(parents=True, exist_ok=True)

    intro_audio = intro_audio_res[0] if intro_audio_res else None
    intro_audio_dur = intro_audio_res[1] if intro_audio_res else 0.0
    intro_card_dur = (intro_audio_dur + 1.0) if intro_audio_res else 0.0

    outro_audio = outro_audio_res[0] if outro_audio_res else None
    outro_audio_dur = outro_audio_res[1] if outro_audio_res else 0.0
    outro_card_dur = (outro_audio_dur + 1.1) if outro_audio_res else 0.0

    intro_png = (work_dir / "intro_card.png") if intro_cfg else None
    outro_png = (work_dir / "outro_card.png") if outro_cfg else None

    is_vertical = orientation == "vertical"
    vid_w, vid_h = (1080, 1920) if is_vertical else (1920, 1080)
    vp_w, vp_h, vp_scale = (1080, 1920, 1) if is_vertical else (1920, 1080, 1)
    rec_w, rec_h = (1080, 1920) if is_vertical else (1920, 1080)
    thumb_w, thumb_h = (1080, 1920) if is_vertical else (1280, 720)
    thumb_png = out_dir / (f"{slug}_thumbnail_1080x1920.png" if is_vertical else f"{slug}_thumbnail_1280x720.png")

    fail_on_api_error = storyboard.fail_on_api_error
    api_error_pattern = storyboard.api_error_pattern
    wait_until = storyboard.wait_until
    timeout_ms = storyboard.timeout_ms
    transition = storyboard.transition
    transition_dur = storyboard.transition_dur
    animated_cards = storyboard.animated_cards

    out_mp4 = out_dir / (f"{slug}_vertical_1080x1920.mp4" if is_vertical else f"{slug}_1080p.mp4")
    out_srt = out_dir / f"{slug}.srt"
    out_desc = out_dir / f"{slug}_youtube.txt"

    if renderer == "hyperframes":
        _build_hyperframes(
            orientation=orientation,
            is_vertical=is_vertical,
            vid_w=vid_w,
            vid_h=vid_h,
            vp_w=vp_w,
            vp_h=vp_h,
            vp_scale=vp_scale,
            rec_w=rec_w,
            rec_h=rec_h,
            thumb_w=thumb_w,
            thumb_h=thumb_h,
            thumb_png=thumb_png,
            args=args,
            storyboard=storyboard,
            sb_path=sb_path,
            slug=slug,
            base_url=base_url,
            out_dir=out_dir,
            out_mp4=out_mp4,
            out_srt=out_srt,
            out_desc=out_desc,
            work_dir=work_dir,
            raw_video_dir=raw_video_dir,
            cache_dir=cache_dir,
            brand=brand,
            bgm_path=bgm_path,
            intro_cfg=intro_cfg,
            outro_cfg=outro_cfg,
            yt_cfg=yt_cfg,
            scenes=scenes,
            recorded_scenes=recorded_scenes,
            intro_audio=intro_audio,
            intro_audio_dur=intro_audio_dur,
            intro_card_dur=intro_card_dur,
            outro_audio=outro_audio,
            outro_audio_dur=outro_audio_dur,
            outro_card_dur=outro_card_dur,
            burn_captions=burn_captions,
            caption_style=caption_style,
            skip_qa=skip_qa,
            animated_cards=animated_cards,
            fail_on_api_error=fail_on_api_error,
            api_error_pattern=api_error_pattern,
            wait_until=wait_until,
            timeout_ms=timeout_ms,
        )
        return

    # Playwright renderer path
    intro_anim_webm: Path | None = None
    outro_anim_webm: Path | None = None

    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        try:
            print(f"🎨 Rendering branded cards & thumbnail ({vid_w}x{vid_h}, animated={animated_cards})...", flush=True)
            if intro_cfg and intro_png is not None:
                if animated_cards:
                    intro_anim_webm = render_animated_card(
                        browser, raw_video_dir, brand=brand, width=vid_w, height=vid_h,
                        duration_sec=intro_card_dur,
                        eyebrow=intro_cfg.eyebrow or f"{brand.name} · Walkthrough",
                        title=intro_cfg.title,
                        subtitle=intro_cfg.subtitle,
                        pills=intro_cfg.pills,
                        footer=intro_cfg.footer,
                        background_image=_resolve_card_image(intro_cfg, orientation, sb_path.parent),
                    )
                else:
                    render_branded_card(
                        browser, intro_png, brand=brand, width=vid_w, height=vid_h,
                        eyebrow=intro_cfg.eyebrow or f"{brand.name} · Walkthrough",
                        title=intro_cfg.title,
                        subtitle=intro_cfg.subtitle,
                        pills=intro_cfg.pills,
                        footer=intro_cfg.footer,
                        background_image=_resolve_card_image(intro_cfg, orientation, sb_path.parent),
                    )
            if outro_cfg and outro_png is not None:
                if animated_cards:
                    outro_anim_webm = render_animated_card(
                        browser, raw_video_dir, brand=brand, width=vid_w, height=vid_h,
                        duration_sec=outro_card_dur,
                        eyebrow=outro_cfg.eyebrow or "Get Started",
                        title=outro_cfg.title,
                        subtitle=outro_cfg.subtitle,
                        pills=outro_cfg.pills,
                        footer=outro_cfg.footer,
                        background_image=_resolve_card_image(outro_cfg, orientation, sb_path.parent),
                    )
                else:
                    render_branded_card(
                        browser, outro_png, brand=brand, width=vid_w, height=vid_h,
                        eyebrow=outro_cfg.eyebrow or "Get Started",
                        title=outro_cfg.title,
                        subtitle=outro_cfg.subtitle,
                        pills=outro_cfg.pills,
                        footer=outro_cfg.footer,
                        background_image=_resolve_card_image(outro_cfg, orientation, sb_path.parent),
                    )
            default_thumb = intro_cfg or {
                "title": yt_cfg.title or f"{brand.name} — {scenes[0].title}",
                "subtitle": yt_cfg.description or brand.tagline,
            }
            thumb_cfg = storyboard.thumbnail or default_thumb
            render_branded_card(
                browser, thumb_png, brand=brand, width=thumb_w, height=thumb_h,
                eyebrow=thumb_cfg.eyebrow or f"{brand.name} Tutorial",
                title=thumb_cfg.title,
                subtitle=thumb_cfg.subtitle,
                pills=thumb_cfg.pills,
                footer=thumb_cfg.footer,
                background_image=_resolve_card_image(thumb_cfg, orientation, sb_path.parent),
            )

            storage_state: dict[str, Any] | None = None
            auth_cfg = storyboard.auth
            if auth_cfg:
                storage_state = _capture_auth_state(
                    browser,
                    auth_cfg.model_dump() if hasattr(auth_cfg, 'model_dump') else auth_cfg,
                    base_url=base_url,
                    api_error_pattern=api_error_pattern,
                    wait_until=wait_until,
                    timeout_ms=timeout_ms,
                )

            print(f"🎥 Recording {vid_w}x{vid_h} ({orientation}) walkthrough...", flush=True)
            ctx_kwargs: dict[str, Any] = {
                "viewport": {"width": vp_w, "height": vp_h},
                "device_scale_factor": vp_scale,
                "bypass_csp": True,
                "record_video_dir": str(raw_video_dir),
                "record_video_size": {"width": rec_w, "height": rec_h},
            }
            if storage_state is not None:
                ctx_kwargs["storage_state"] = storage_state

            rec_ctx = browser.new_context(**ctx_kwargs)
            try:
                from tutorial_studio.overlay import build_overlay_init_script
                rec_ctx.add_init_script(build_overlay_init_script(brand))
                page = rec_ctx.new_page()
                studio = StudioPage(
                    page,
                    brand=brand,
                    api_error_pattern=api_error_pattern,
                    fail_on_api_error=fail_on_api_error,
                    wait_until=wait_until,
                    timeout_ms=timeout_ms,
                )
                recording_t0 = time.monotonic()

                for sc_idx, sc in enumerate(recorded_scenes, start=1):
                    sc.start_sec = time.monotonic() - recording_t0
                    label = f"[{sc.spec.chapter_num}] {sc.spec.title}"
                    print(f"   ▶️  {label} (at {sc.start_sec:.2f}s)...", flush=True)
                    studio.set_chapter(sc.spec.chapter_num, sc.spec.title, sc.spec.subtitle)
                    studio.set_progress((sc_idx / len(recorded_scenes)) * 100.0)
                    sc.spec.action(studio)
                    studio.assert_no_api_errors(label)
                    studio.set_chapter(sc.spec.chapter_num, sc.spec.title, sc.spec.subtitle)
                    studio.set_progress((sc_idx / len(recorded_scenes)) * 100.0)

                    elapsed = (time.monotonic() - recording_t0) - sc.start_sec
                    target = sc.audio_duration + sc.spec.post_pause_sec
                    studio.wait(max(0.45, target - elapsed))
                    studio.assert_no_api_errors(f"{label} (post-hold)")
                    sc.end_sec = time.monotonic() - recording_t0
                    print(
                        f"   ✅ {label} {sc.end_sec - sc.start_sec:.2f}s visual vs {sc.audio_duration:.2f}s audio",
                        flush=True,
                    )

                studio.clear_chapter()
                studio.clear_highlight()
                studio.wait(0.45)
                studio.assert_no_api_errors("final teardown")

                raw_video_path = Path(page.video.path())
            finally:
                rec_ctx.close()
        finally:
            browser.close()

    print(f"🎞️  Mastering {vid_w}x{vid_h} MP4 with studio audio EQ & -14 LUFS loudness...", flush=True)

    # Assemble video
    from tutorial_studio.video.assembly import assemble_youtube_video
    assembly = assemble_youtube_video(
        intro_png=intro_png if not animated_cards else None,
        intro_video=intro_anim_webm,
        intro_audio=intro_audio,
        intro_duration=intro_card_dur,
        outro_png=outro_png if not animated_cards else None,
        outro_video=outro_anim_webm,
        outro_audio=outro_audio,
        outro_duration=outro_card_dur,
        raw_screen_video=raw_video_path,
        scenes=recorded_scenes,
        out_mp4=out_mp4,
        work_dir=work_dir,
        bgm_path=bgm_path,
        video_width=vid_w,
        video_height=vid_h,
        transition=transition,
        transition_dur=transition_dur,
    )

    # Prune raw WebM recordings
    for stale_webm in raw_video_dir.glob("*.webm"):
        stale_webm.unlink(missing_ok=True)

    # Write SRT and chapters
    fallback_title = intro_cfg.title if intro_cfg else scenes[0].title
    fallback_desc = intro_cfg.subtitle if intro_cfg else brand.tagline
    cues = write_srt_and_chapters(
        out_srt,
        out_desc,
        brand=brand,
        video_title=yt_cfg.title or f"{brand.name} — {fallback_title}",
        description_body=yt_cfg.description or fallback_desc,
        tags=yt_cfg.tags or f"{brand.name}, Tutorial, Walkthrough",
        intro_narration=intro_cfg.narration if intro_cfg else None,
        intro_duration=assembly.intro_duration,
        intro_audio_duration=intro_audio_dur if intro_cfg else None,
        outro_narration=outro_cfg.narration if outro_cfg else None,
        outro_start=assembly.outro_start,
        outro_duration=outro_card_dur,
        outro_audio_duration=outro_audio_dur if outro_cfg else None,
        scenes=recorded_scenes,
        intro_label=yt_cfg.intro_label,
        outro_label=yt_cfg.outro_label,
    )

    # Burn captions
    if burn_captions:
        karaoke_cues = None
        eff_style = caption_style
        if caption_style == "karaoke":
            print("🎙️  Aligning word-level timestamps with mlx-whisper...", flush=True)
            karaoke_cues = build_karaoke_timeline(
                intro_audio=intro_audio,
                intro_duration=assembly.intro_duration,
                outro_audio=outro_audio,
                outro_start=assembly.outro_start,
                outro_duration=outro_card_dur,
                scenes=recorded_scenes,
                cache_dir=cache_dir,
            )
            if not karaoke_cues:
                print("ℹ️  mlx-whisper unavailable or returned no words; falling back to pill captions.", flush=True)
                eff_style = "pill"
        print(f"💬 Burning {eff_style} captions onto {out_mp4.name}...", flush=True)
        burn_captions_on_video(
            out_mp4,
            cues,
            out_mp4,
            width=vid_w,
            height=vid_h,
            work_dir=work_dir,
            brand=brand,
            caption_style=eff_style,
            karaoke_cues=karaoke_cues,
        )

    # QA checks
    if not skip_qa:
        qa = run_video_qa_checks(out_mp4)
        if qa.get("black_segments"):
            print(f"⚠️  QA black frames detected: {qa['black_segments']}", flush=True)
        elif qa.get("freeze_segments"):
            print(f"ℹ️  QA static segments (>=4s): {len(qa['freeze_segments'])} found", flush=True)
        else:
            print("✅ QA check passed (no black or stuck frames).", flush=True)

    final_dur = probe_duration(out_mp4)
    size_mb = out_mp4.stat().st_size / (1024 * 1024)
    print(f"\n🎉 DONE! YouTube ({orientation}) tutorial package ready:", flush=True)
    print(f"   📹 Video:       {out_mp4} ({final_dur:.1f}s, {size_mb:.1f} MB)", flush=True)
    print(f"   💬 Subtitles:   {out_srt}", flush=True)
    print(f"   📝 YT Chapters: {out_desc}", flush=True)
    print(f"   🖼️  Thumbnail:   {thumb_png}", flush=True)


def _build_hyperframes(
    *,
    orientation: str,
    is_vertical: bool,
    vid_w: int,
    vid_h: int,
    vp_w: int,
    vp_h: int,
    vp_scale: int,
    rec_w: int,
    rec_h: int,
    thumb_w: int,
    thumb_h: int,
    thumb_png: Path,
    args: argparse.Namespace,
    storyboard: Any,
    sb_path: Path,
    slug: str,
    base_url: str,
    out_dir: Path,
    out_mp4: Path,
    out_srt: Path,
    out_desc: Path,
    work_dir: Path,
    raw_video_dir: Path,
    cache_dir: Path,
    brand: BrandTheme,
    bgm_path: Path | None,
    intro_cfg: Any,
    outro_cfg: Any,
    yt_cfg: Any,
    scenes: list[SceneSpec],
    recorded_scenes: list[RecordedScene],
    intro_audio: Path | None,
    intro_audio_dur: float,
    intro_card_dur: float,
    outro_audio: Path | None,
    outro_audio_dur: float,
    outro_card_dur: float,
    burn_captions: bool,
    caption_style: str,
    skip_qa: bool,
    animated_cards: bool,
    fail_on_api_error: bool,
    api_error_pattern: str,
    wait_until: str,
    timeout_ms: int,
) -> None:
    hf_cfg = storyboard.hyperframes.model_dump() if hasattr(storyboard.hyperframes, 'model_dump') else {}
    hf_fps = int(args.hf_fps or storyboard.fps or hf_cfg.get("fps") or 30)
    hf_quality = str(args.hf_quality or hf_cfg.get("quality") or "looks")
    if args.export_hf_project:
        base_export = Path(args.export_hf_project).expanduser().resolve()
        hf_project_dir = (base_export / orientation) if str(args.orientation or "").lower() == "both" else base_export
    else:
        hf_project_dir = work_dir / "hf_project"

    captured_clips_by_id: dict[str, Path] = {}
    live_scenes = [sc for sc in recorded_scenes if sc.spec.steps]
    if live_scenes:
        from playwright.sync_api import sync_playwright

        print(f"🎥 Capturing {len(live_scenes)} live browser scene(s) for HyperFrames ({vid_w}x{vid_h})...", flush=True)
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            try:
                storage_state: dict[str, Any] | None = None
                if storyboard.auth:
                    storage_state = _capture_auth_state(
                        browser,
                        storyboard.auth.model_dump() if hasattr(storyboard.auth, 'model_dump') else storyboard.auth,
                        base_url=base_url,
                        api_error_pattern=api_error_pattern,
                        wait_until=wait_until,
                        timeout_ms=timeout_ms,
                    )

                ctx_kwargs: dict[str, Any] = {
                    "viewport": {"width": vp_w, "height": vp_h},
                    "device_scale_factor": vp_scale,
                    "bypass_csp": True,
                    "record_video_dir": str(raw_video_dir),
                    "record_video_size": {"width": rec_w, "height": rec_h},
                }
                if storage_state is not None:
                    ctx_kwargs["storage_state"] = storage_state

                rec_ctx = browser.new_context(**ctx_kwargs)
                try:
                    from tutorial_studio.overlay import build_overlay_init_script
                    rec_ctx.add_init_script(build_overlay_init_script(brand))
                    page = rec_ctx.new_page()
                    studio = StudioPage(
                        page,
                        brand=brand,
                        api_error_pattern=api_error_pattern,
                        fail_on_api_error=fail_on_api_error,
                        wait_until=wait_until,
                        timeout_ms=timeout_ms,
                    )
                    recording_t0 = time.monotonic()
                    for sc in live_scenes:
                        sc.start_sec = time.monotonic() - recording_t0
                        label = f"[{sc.spec.chapter_num}] {sc.spec.title}"
                        print(f"   ▶️  {label} (at {sc.start_sec:.2f}s)...", flush=True)
                        sc.spec.action(studio)
                        studio.assert_no_api_errors(label)
                        elapsed = (time.monotonic() - recording_t0) - sc.start_sec
                        target = sc.audio_duration + sc.spec.post_pause_sec
                        studio.wait(max(0.45, target - elapsed))
                        studio.assert_no_api_errors(f"{label} (post-hold)")
                        sc.end_sec = time.monotonic() - recording_t0
                    studio.clear_highlight()
                    studio.wait(0.3)
                    raw_video_path = Path(page.video.path())
                finally:
                    rec_ctx.close()
            finally:
                browser.close()

        sliced = slice_playwright_recording(
            raw_video_path,
            live_scenes,
            work_dir / "hf_clips",
            width=vid_w,
            height=vid_h,
            fps=hf_fps,
        )
        for sc, clip_path in zip(live_scenes, sliced):
            captured_clips_by_id[sc.spec.id] = clip_path
        for stale_webm in raw_video_dir.glob("*.webm"):
            stale_webm.unlink(missing_ok=True)

    # Build HyperFrames scene inputs
    hf_inputs: list[HyperFramesSceneInput] = []
    if intro_cfg:
        intro_comp = (
            _resolve_storyboard_path(intro_cfg.composition, sb_path.parent, "Intro composition")
            if intro_cfg.composition
            else None
        )
        intro_vis_raw = intro_cfg.visual.model_dump() if hasattr(intro_cfg.visual, "model_dump") else intro_cfg.visual
        intro_vis = _resolve_visual_paths(intro_vis_raw, sb_path.parent) if intro_vis_raw else {}
        intro_dict = intro_cfg.model_dump() if hasattr(intro_cfg, "model_dump") else intro_cfg
        hf_inputs.append(
            HyperFramesSceneInput(
                id="intro",
                chapter_num="00",
                title=intro_cfg.title,
                subtitle=intro_cfg.subtitle,
                duration=intro_card_dur,
                audio_path=intro_audio,
                audio_duration=intro_audio_dur,
                audio_offset=0.30,
                visual=intro_vis,
                composition_src=intro_comp,
                background_image=_resolve_card_image(intro_dict, orientation, sb_path.parent),
                eyebrow=intro_cfg.eyebrow or f"{brand.name} · Walkthrough",
                pills=intro_cfg.pills,
                footer=intro_cfg.footer,
                kind="intro",
                word_timestamps=_maybe_extract_word_ts(intro_audio, intro_vis, cache_dir),
            )
        )

    for sc, raw_sc in zip(recorded_scenes, storyboard.scenes):
        comp_src = (
            _resolve_storyboard_path(raw_sc.composition, sb_path.parent, f"Scene {sc.spec.id} composition")
            if raw_sc.composition
            else None
        )
        cap_vid = captured_clips_by_id.get(sc.spec.id)
        if cap_vid is not None:
            scene_dur = max(probe_duration(cap_vid), sc.audio_duration + sc.spec.post_pause_sec)
        else:
            scene_dur = max(1.0, sc.audio_duration + sc.spec.post_pause_sec)
        sc_vis_raw = raw_sc.visual.model_dump() if hasattr(raw_sc.visual, "model_dump") else raw_sc.visual
        sc_vis = _resolve_visual_paths(sc_vis_raw, sb_path.parent) if sc_vis_raw else {}
        sc_words = _maybe_extract_word_ts(sc.audio_path, sc_vis, cache_dir)
        sc_visemes = None
        if str(sc_vis.get("type", "")).lower() == "cartoon_scene":
            sc_visemes = extract_mouth_cues(
                sc.audio_path,
                audio_duration=sc.audio_duration,
                word_timestamps=sc_words,
                cache_dir=cache_dir,
            )
        sc_dict = raw_sc.model_dump() if hasattr(raw_sc, "model_dump") else raw_sc
        hf_inputs.append(
            HyperFramesSceneInput(
                id=sc.spec.id,
                chapter_num=sc.spec.chapter_num,
                title=sc.spec.title,
                subtitle=sc.spec.subtitle,
                duration=scene_dur,
                audio_path=sc.audio_path,
                audio_duration=sc.audio_duration,
                audio_offset=0.0,
                visual=sc_vis,
                composition_src=comp_src,
                captured_video=cap_vid,
                background_image=_resolve_card_image(sc_dict, orientation, sb_path.parent),
                eyebrow=raw_sc.eyebrow or "",
                pills=raw_sc.pills,
                footer=raw_sc.footer,
                kind="scene",
                word_timestamps=sc_words,
                viseme_cues=sc_visemes,
            )
        )

    if outro_cfg:
        outro_comp = (
            _resolve_storyboard_path(outro_cfg.composition, sb_path.parent, "Outro composition")
            if outro_cfg.composition
            else None
        )
        outro_vis_raw = outro_cfg.visual.model_dump() if hasattr(outro_cfg.visual, "model_dump") else outro_cfg.visual
        outro_vis = _resolve_visual_paths(outro_vis_raw, sb_path.parent) if outro_vis_raw else {"type": "cta"}
        outro_dict = outro_cfg.model_dump() if hasattr(outro_cfg, "model_dump") else outro_cfg
        hf_inputs.append(
            HyperFramesSceneInput(
                id="outro",
                chapter_num="99",
                title=outro_cfg.title,
                subtitle=outro_cfg.subtitle,
                duration=outro_card_dur,
                audio_path=outro_audio,
                audio_duration=outro_audio_dur,
                audio_offset=0.30,
                visual=outro_vis,
                composition_src=outro_comp,
                background_image=_resolve_card_image(outro_dict, orientation, sb_path.parent),
                eyebrow=outro_cfg.eyebrow or "Get Started",
                pills=outro_cfg.pills,
                footer=outro_cfg.footer,
                kind="outro",
                word_timestamps=_maybe_extract_word_ts(outro_audio, outro_vis, cache_dir),
            )
        )

    hf_video_only = work_dir / "hf_video_only.mp4"
    hf_res = compile_and_render_hyperframes(
        slug=slug,
        brand=brand,
        scenes=hf_inputs,
        project_dir=hf_project_dir,
        out_video_only=hf_video_only,
        width=vid_w,
        height=vid_h,
        fps=hf_fps,
        quality=hf_quality,
        bgm_path=bgm_path,
        hf_cfg=hf_cfg,
        run_check=not args.skip_hf_check,
        include_audio=bool(args.export_hf_project),
    )

    for sc, (s_start, s_end) in zip(recorded_scenes, hf_res.scene_timings):
        sc.start_sec = s_start
        sc.end_sec = s_end

    # Resolve per-scene SFX cues relative to each scene's global start time
    sfx_events: list[tuple[Path, float, float]] = []
    for sc in recorded_scenes:
        if sc.spec.sfx:
            sfx_events.extend(
                resolve_scene_sfx(
                    sc.spec.sfx,
                    scene_start_sec=sc.start_sec + hf_res.intro_duration,
                    scene_duration=max(sc.end_sec - sc.start_sec, sc.audio_duration),
                    base_dir=sb_path.parent,
                    cache_dir=cache_dir,
                )
            )
    if sfx_events:
        print(f"🔊 Mixing {len(sfx_events)} timed SFX cue(s)...", flush=True)

    print(f"🎚️  Mastering studio audio (-14 LUFS) & muxing {vid_w}x{vid_h} MP4...", flush=True)
    mixed_audio = master_audio_timeline(
        total_video_dur=hf_res.total_duration,
        intro_audio=intro_audio,
        intro_duration=hf_res.intro_duration,
        outro_audio=outro_audio,
        outro_start=hf_res.outro_start,
        outro_duration=outro_card_dur if outro_cfg else 0.0,
        scenes=recorded_scenes,
        work_dir=work_dir,
        bgm_path=bgm_path,
        effective_intro_offset=hf_res.intro_duration,
        sfx_events=sfx_events,
    )
    mux_video_and_audio(hf_res.video_path, mixed_audio, out_mp4)

    # Thumbnail
    thumb_raw = work_dir / "thumb_raw.png"
    render_thumbnail_with_hyperframes(
        project_dir=hf_project_dir,
        out_png=thumb_raw,
        at_sec=min(1.5, max(0.4, hf_res.total_duration * 0.15)),
        explicit_bin=hf_cfg.get("bin"),
    )
    if thumb_w == vid_w and thumb_h == vid_h:
        thumb_raw.replace(thumb_png)
    else:
        from tutorial_studio.utils.ffmpeg import run_cmd
        run_cmd(
            [
                "ffmpeg", "-y", "-v", "error",
                "-i", str(thumb_raw),
                "-vf", f"scale={thumb_w}:{thumb_h}:flags=lanczos",
                str(thumb_png),
            ],
            "ffmpeg:hf_thumbnail",
        )
        thumb_raw.unlink(missing_ok=True)

    fallback_title = intro_cfg.title if intro_cfg else scenes[0].title
    fallback_desc = intro_cfg.subtitle if intro_cfg else brand.tagline
    cues = write_srt_and_chapters(
        out_srt,
        out_desc,
        brand=brand,
        video_title=yt_cfg.title or f"{brand.name} — {fallback_title}",
        description_body=yt_cfg.description or fallback_desc,
        tags=yt_cfg.tags or f"{brand.name}, Tutorial, Walkthrough",
        intro_narration=intro_cfg.narration if intro_cfg else None,
        intro_duration=hf_res.intro_duration,
        intro_audio_duration=intro_audio_dur if intro_cfg else None,
        outro_narration=outro_cfg.narration if outro_cfg else None,
        outro_start=hf_res.outro_start,
        outro_duration=outro_card_dur,
        outro_audio_duration=outro_audio_dur if outro_cfg else None,
        scenes=recorded_scenes,
        intro_label=yt_cfg.intro_label,
        outro_label=yt_cfg.outro_label,
    )

    if burn_captions:
        karaoke_cues = None
        eff_style = caption_style
        if caption_style == "karaoke":
            print("🎙️  Aligning word-level timestamps with mlx-whisper...", flush=True)
            karaoke_cues = build_karaoke_timeline(
                intro_audio=intro_audio,
                intro_duration=hf_res.intro_duration,
                outro_audio=outro_audio,
                outro_start=hf_res.outro_start,
                outro_duration=outro_card_dur,
                scenes=recorded_scenes,
                cache_dir=cache_dir,
            )
            if not karaoke_cues:
                print("ℹ️  mlx-whisper unavailable or returned no words; falling back to pill captions.", flush=True)
                eff_style = "pill"
        print(f"💬 Burning {eff_style} captions onto {out_mp4.name}...", flush=True)
        burn_captions_on_video(
            out_mp4,
            cues,
            out_mp4,
            width=vid_w,
            height=vid_h,
            work_dir=work_dir,
            brand=brand,
            caption_style=eff_style,
            karaoke_cues=karaoke_cues,
        )

    if not skip_qa:
        qa = run_video_qa_checks(out_mp4)
        if qa.get("black_segments"):
            print(f"⚠️  QA black frames detected: {qa['black_segments']}", flush=True)
        elif qa.get("freeze_segments"):
            print(f"ℹ️  QA static segments (>=4s): {len(qa['freeze_segments'])} found", flush=True)
        else:
            print("✅ QA check passed (no black or stuck frames).", flush=True)

    final_dur = probe_duration(out_mp4)
    size_mb = out_mp4.stat().st_size / (1024 * 1024)
    print(f"\n🎉 DONE! HyperFrames ({orientation}) tutorial package ready:", flush=True)
    print(f"   📹 Video:       {out_mp4} ({final_dur:.1f}s, {size_mb:.1f} MB)", flush=True)
    print(f"   💬 Subtitles:   {out_srt}", flush=True)
    print(f"   📝 YT Chapters: {out_desc}", flush=True)
    print(f"   🖼️  Thumbnail:   {thumb_png}", flush=True)
    if args.export_hf_project:
        print(f"   🧩 HF Project:  {hf_project_dir}", flush=True)


def _maybe_extract_word_ts(audio_path: Path | None, vis: dict[str, Any], cache_dir: Path) -> list[dict[str, Any]] | None:
    if audio_path is None or not vis:
        return None
    vtype = str(vis.get("type", "")).lower()
    want_sync = bool(vis.get("voice_sync", vtype in ("kinetic_hook", "cartoon_scene")))
    if not want_sync:
        return None
    from tutorial_studio.audio.captions import extract_word_timestamps_whisper
    words = extract_word_timestamps_whisper(audio_path, cache_dir=cache_dir)
    return words or None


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