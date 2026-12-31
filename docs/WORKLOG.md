# Tutorial Studio Worklog

## 2026-12-31 — SEO, AI-Agent Readiness & Custom 404 for `tutorialstudio.trishud.com`
- **Static SEO & AI Discovery (`docs/`):** Added `robots.txt` (allowing AI search/citation crawlers), `sitemap.xml`, `llms.txt`, `llms-full.txt`, branded `1200×630` `og.png`, and custom `404.html` (`noindex, nofollow`).
- **Head Metadata (`docs/index.html`):** Tightened meta description (`153 ch`), added canonical URL, `rel="alternate"` `llms.txt`, OpenGraph/Twitter `summary_large_image` tags, and `SoftwareApplication` JSON-LD attributed to Trishud Enterprises (`admin@trishud.com`).
- **Verification:** Pushed to `Trishud/tutorial-studio` (GitHub Pages from `docs/`) and verified live HTTP responses on `tutorialstudio.trishud.com`.

## 2026-12-29 (Part 2) — Modular HyperFrames Kinetic Motion & Launch-Film Templates
- **Selectively adapted MIT-licensed motion-design patterns from `Leonxlnx/cinetic` (v3.1) into pure HTML/CSS/GSAP modules (no `cinetic` install, no `skia-python`/`opencv` deps, all ≤400 LOC):**
  - `hf_motion.py` (`393` LOC): Whisper-backed spoken-group/word timing alignment (`align_groups_to_words()` with proportional fallback), masked baseline word rises (`rise_line`), spoken-group drops (`weight_phrase`), `clip-path` highlight/underline sweeps with stacking-context isolation (`isolation: isolate`), high-contrast flat surface tokens, and subtle continuous idle drift.
  - `hf_transitions.py` (`215` LOC): Sharp scene transitions (`carried_left`, `carried_right`, `carried_up`, `iris`, `wipe_inset`, `hard_cut`, `fade`) using `gsap.fromTo` with `immediateRender: false` on exits, plus shared `wrap_hf_template()`.
  - `hf_launch_templates.py` (`343` LOC): `kinetic_hook` and `stat_beat` (3-arg GSAP counter object tween, tabular numerals, accent bar).
  - `hf_showcase_templates.py` (`236` LOC): `feature_spotlight` (auto `contain` fit on 9:16 vertical, `clip-path` window reveal, pan/zoom, callout badge) and `brand_lockup`.
- **Wired Renderer, CLI, Packaging & Docs (`hyperframes_renderer.py`, `cli.py`, `pyproject.toml`, `docs/STORYBOARD_SCHEMA.md`):** Added `word_timestamps` extraction via existing `extract_word_timestamps_whisper()`, dispatched new templates while keeping legacy walkthrough templates backward-compatible, added `storyboards/launch_short_demo.yaml`, and added 3 new unit tests in `tests/test_studio.py`.
- **Verification:** `unittest` (`11/11` passing); rendered `storyboards/launch_short_demo.yaml` (`1080x1920`, `30fps`, `h264`/`aac 48000Hz`, `15.3s`, `2.3 MB`, measured `-14.04 LUFS` / `-1.41 dBTP`, QA black/freeze passed); `hyperframes check --json --no-craft --no-cache` reported `LINT: 0 err / 0 warn` and `LAYOUT: 0 err / 3 warn` (TikTok right-edge chrome only; 0 YouTube Shorts/Reels warnings); visually inspected extracted PNG frames.
- **Showcase Pack & Transition Fix (`hf_transitions.py`, `hyperframes_renderer.py`, `README.md`, `docs/ARCHITECTURE.md`, `docs/index.html`):** Fixed `gsap_repeated_fromto_without_baseline` / `gsap_fullscreen_overlay_starts_visible` on legacy templates with explicit transitions by switching `carried_*` to pure transform cuts (removing `opacity: 0.92`) and stripping hardcoded `#root` fade-out tweens when `transition_out` is set. Added `storyboards/feature_launch_16x9.yaml` and `storyboards/product_walkthrough_karaoke.yaml`; rendered all 3 showcase videos into `tutorial_output/showcase_pack/` at `--hf-quality looks` (all `h264`/`aac 48000Hz` 30fps, `-14.04` to `-14.31 LUFS`, QA passed, frames visually verified).
- **Website Update (`docs/index.html`, `docs/images/`):** Added 4 real showcase preview PNGs (`kinetic_hook_preview.png`, `stat_beat_preview.png`, `spotlight_karaoke_preview.png`, `short_hook_preview.png`), upgraded `#showcase` to a 2×2 landscape gallery + 9:16 vertical Shorts spotlight card (`min-width: 0` fix for zero mobile overflow), and updated hero/install snippets. Verified `0px` horizontal overflow at both `1366×768` and `390×844` via Playwright.

## 2026-12-29 — Org Migration & Fix Broken HyperFrames Credit Link
- **Repository Migration:** Aligned local remote and git author to `Trishud/tutorial-studio` (`Trishud Engineering <admin@trishud.com>`).
- **Fixed Broken Credit Link (`docs/index.html`, `README.md`):** Replaced dead `https://github.com/hyperframes` (`HTTP 404`) with `https://github.com/heygen-com/hyperframes` (`HTTP 200`).
- **Verification:** `unittest` (`8/8` passing), offline Kokoro TTS smoke check, and full live link audit on `https://tutorialstudio.trishud.com/`.

## 2026-12-20 (Part 2) — Premium White-Theme Studio UI & Standalone macOS App
- **Redesigned `studio_ui/` (`index.html`, `styles.css`, `app.js`):** Rebuilt the local workbench in a crisp, layered white light theme with segmented `Visual Scenes` / `YAML Source` tabs, pill-shaped URL auto-draft omnibar, tactile toggle switches, `Pill` / `Karaoke (mlx-whisper)` caption style selector, `Auto QA` toggle, URL-driven state (`?tab=...&sb=...`), XSS-safe `textContent` rendering, and dynamic custom-voice `<option>` fallback in the Voice selector.
- **Updated `studio_server.py`:** Wired `--caption-style` (`pill`|`karaoke`) and `--skip-qa` flags from `/api/render` into `cli.py build`.
- **Standalone macOS Launcher:** Created `~/Applications/Tutorial Studio.app` (`Info.plist` + `TutorialStudio` launcher) to auto-start the local server on `127.0.0.1:4190` and open Chrome in standalone `--app=` window mode.
- **Verification:** `unittest` (`8/8` passing), live `/api/health` check, visual Playwright screenshot inspection at `1440×900`.

## 2026-12-20 — VideoToolbox HW Encoding, `mlx-whisper` Karaoke Captions & FFmpeg QA Gate
- **Hardware H.264 Encoding (`engine.py`, `hyperframes_renderer.py`):** Added `get_h264_encoder_args()` preferring Apple Silicon `h264_videotoolbox` (overridable via `TUTORIAL_STUDIO_HWACCEL=0`) with automatic `libx264` fallback; replaced all 8 hardcoded `libx264` invocations across `engine.py` and `hyperframes_renderer.py`.
- **`mlx-whisper` Word-Level Karaoke Captions (`engine.py`, `cli.py`):** Installed `mlx-whisper` (`0.4.3`) in `venv-tts` reusing the cached `mlx-community/whisper-large-v3-turbo` model. Added `extract_word_timestamps_whisper()` (SHA-256 JSON sidecar cache), `build_karaoke_cues_from_words()`, `build_karaoke_timeline()`, and `--caption-style pill|karaoke` (gracefully falls back to `pill`). Fixed boundary overlap in FFmpeg overlay using `gte(t,start)*lt(t,end)`.
- **Automated Video QA (`engine.py`, `cli.py`):** Added `run_video_qa_checks()` running FFmpeg `blackdetect`/`freezedetect` after every build (`--skip-qa` to opt out).
- **Tests & Sample Render:** Added unit tests in `tests/test_studio.py` (`8/8` passing) and added `storyboards/upgrade_showcase.yaml`. Verified `tutorial_output/upgrade_showcase/upgrade_showcase_1080p.mp4` (`1920x1080` 30fps `h264`/`aac 48000Hz`, `21.35s`, `3.5 MB`, QA passed).

## 2026-12-15 (Part 3) — Local Web Studio GUI (`tutorial-studio ui`)
- **Added `studio_server.py`:** Localhost-only `ThreadingHTTPServer` (`127.0.0.1:4190`) with storyboard library/save endpoints, live URL auto-draft (`/api/draft`), Kokoro/Edge/Qwen3 TTS voice audition (`/api/tts/preview`), background `cli.py build` job runner with real-time SSE log streaming (`/api/jobs/:id/events`), cancellation, and HTTP `Range`-capable media serving (`/api/media`) guarded by workspace path confinement.
- **Added `studio_ui/` (`index.html`, `styles.css`, `app.js`):** Zero-build dark-mode workbench featuring 1-click URL drafter, Visual Scenes + YAML Source tabs, voice previewer, `16:9` / `9:16` / `both` + `--burn-captions` toggles, live SSE console, inline HTML5 MP4 player, and downloadable `.mp4` / `.srt` / `_youtube.txt` / thumbnail artifacts.
- **Wired CLI & Packaging (`cli.py`, `pyproject.toml`):** Added `tutorial-studio ui [--host] [--port] [--no-browser]` (launches Chrome `--app=` desktop window on macOS when available) and registered `studio_server` in `py-modules`.
- **Verification:** `unittest` (`tests/test_studio.py`, 6/6 tests passing including live `studio_server` HTTP/path-guard checks) and `tutorial-studio ui --help`.

## 2026-12-15 (Part 2) — Dual-Orientation, Burned Captions, `draft <url>`, Brand Overrides & Tests
- **Dual-Orientation & White-Label Overrides (`cli.py`):** Refactored `cmd_build` into `_build_for_orientation()` supporting `--orientation horizontal|vertical|both` (synthesizes TTS once and renders both `1920x1080` + `1080x1920`), `--slug`, and `--brand-file` YAML/JSON overrides (`_load_brand_override()`). Upgraded vertical Playwright capture to `540x960 @ 2x` (`1080x1920` native).
- **Styled Caption Burn-In (`engine.py`):** Extracted `build_srt_cues()` and added `burn_captions_on_video()` (`--burn-captions` / `burn_captions: true`), rendering transparent Playwright pill PNGs and compositing via FFmpeg `overlay` (no `libass` dependency required).
- **URL Auto-Draft (`cli.py`):** Added `tutorial-studio draft <url>` (`_scrape_url_for_draft()`, `cmd_draft()`) to inspect a live web page and scaffold a ready-to-build storyboard YAML.
- **HyperFrames Speedup (`hyperframes_renderer.py`):** Added `include_audio` flag (defaults to `False` during normal `cli.py` builds when `master_audio_timeline()` handles final audio, kept `True` for `--export-hf-project`).
- **Tests & Verification (`tests/test_studio.py`):** Added 5 unit tests (`unittest` pass), verified `draft <url>` against a live site, and verified an end-to-end Kokoro `--orientation both --burn-captions --brand-file` build (`1920x1080` + `1080x1920` `h264`/`aac 48000Hz` via `ffprobe`).

## 2026-12-15 — HyperFrames Renderer Integration & Packaging
- **Added `hyperframes_renderer.py`:** Integrated `hyperframes` (`0.10.45`) as a deterministic HTML/CSS/GSAP → headless Chrome BeginFrame → FFmpeg rendering backend (`--renderer hyperframes`).
  - Supports pure motion-graphics `visual` templates (`hero_kpi`, `ui_focus`, `split_cards`, `cta`, `card`), custom `<template>` `composition` mounts, and hybrid Playwright-captured `steps` sliced per scene (`slice_playwright_recording`).
  - Enforces `HYPERFRAMES_NO_TELEMETRY=1`, resolves cached `hyperframes` binaries without interactive prompts, vendors `gsap.min.js` for offline renders, and runs `hyperframes check --json` preflight validation.
- **Refactored `engine.py` & `cli.py`:** Extracted `master_audio_timeline()` and `mux_video_and_audio()` so both `playwright` and `hyperframes` backends share the exact `STUDIO_VOX_FILTERS` + two-pass `-14 LUFS` `loudnorm` + `sidechaincompress` BGM mastering pipeline, `.srt` captions, and YouTube chapters. Added `--renderer`, `--hf-quality`, `--hf-fps`, `--export-hf-project`, and `--skip-hf-check` CLI flags; updated `pyproject.toml` (`py-modules`).
- **Updated Docs:** `README.md`, `docs/ARCHITECTURE.md`, and `docs/STORYBOARD_SCHEMA.md`.
- **Verification:**
  - Pure motion-graphics HyperFrames build (`hf_motion_smoke`, Kokoro `af_heart` + BGM): `hyperframes check` passed, `1920x1080` 30fps MP4 (`26.55s`, `4.4 MB`), measured `-13.78 LUFS` / `-1.03 dBTP`, synced `.srt`, `_youtube.txt`, and `1280x720` thumbnail.
  - Hybrid Playwright + HyperFrames build (live deck storyboard, Kokoro `af_heart`): `1920x1080` 30fps MP4 (`45.78s`, `9.6 MB`), `hyperframes check` passed.
