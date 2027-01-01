from __future__ import annotations

import json
import os
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tutorial_studio.config import BrandTheme, RecordedScene, SceneSpec
from tutorial_studio.utils.fs import _load_brand_override
from tutorial_studio.storyboard.loader import validate_storyboard
from tutorial_studio.ui.server import run_server as start_server
from tutorial_studio.audio.captions import build_karaoke_cues_from_words, write_srt_and_chapters
from tutorial_studio.audio.bgm import SUPPORTED_BGM_PRESETS, ensure_procedural_bgm
from tutorial_studio.utils.ffmpeg import get_h264_encoder_args
from tutorial_studio.utils.fs import sanitize_filename_token
from tutorial_studio.tts.cache import apply_pronunciation
from tutorial_studio.hyperframes.types import HyperFramesSceneInput
from tutorial_studio.hyperframes.templates import (
    render_brand_lockup_template,
    render_cartoon_scene_template,
    render_feature_spotlight_template,
    render_kinetic_hook_template,
    render_stat_beat_template,
    render_whiteboard_template,
)
from tutorial_studio.audio.sfx import SUPPORTED_SFX, ensure_procedural_sfx, resolve_scene_sfx
from tutorial_studio.audio.lipsync import extract_mouth_cues
from tutorial_studio.hyperframes.transitions import build_transition_tweens, normalize_transition, resolve_scene_transitions
from tutorial_studio.hyperframes.motion import align_groups_to_words


class TutorialStudioTests(unittest.TestCase):
    def test_apply_pronunciation_respects_boundaries_and_punctuation(self) -> None:
        text = "Our rapid API handles GSTIN and C++ payloads."
        out = apply_pronunciation(
            text,
            {
                "API": "A P I",
                "GSTIN": "G S T I N",
                "C++": "C plus plus",
            },
        )
        self.assertEqual(out, "Our rapid A P I handles G S T I N and C plus plus payloads.")

    def test_sanitize_filename_token(self) -> None:
        self.assertEqual(sanitize_filename_token("01 / Hero & CTA!"), "01_Hero_CTA")
        self.assertEqual(sanitize_filename_token("   ", "fallback"), "fallback")

    def test_build_srt_cues_timings(self) -> None:
        brand = BrandTheme(name="Demo", tagline="Test", logo_letter="D", accent_color="#2563eb", accent_dark="#1d4ed8", website="https://example.com")
        sc = RecordedScene(
            spec=SceneSpec(id="01_intro", title="Intro", narration="First scene line."),
            audio_path=Path("dummy.mp3"),
            audio_duration=2.5,
            start_sec=0.0,
            end_sec=3.0,
        )
        with tempfile.TemporaryDirectory() as tmp:
            out_srt = Path(tmp) / "demo.srt"
            out_desc = Path(tmp) / "demo_youtube.txt"
            cues = write_srt_and_chapters(
                out_srt,
                out_desc,
                brand=brand,
                video_title="Demo Title",
                description_body="Demo body",
                tags="Demo",
                intro_narration="Welcome aboard.",
                intro_duration=2.0,
                intro_audio_duration=1.5,
                outro_narration="Thanks for watching.",
                outro_start=5.0,
                outro_duration=2.2,
                outro_audio_duration=1.8,
                scenes=[sc],
            )
            self.assertEqual(len(cues), 3)
            self.assertTrue(out_srt.exists())
            self.assertTrue(out_desc.exists())
            self.assertLess(cues[0]["start"], cues[1]["start"])
            self.assertLess(cues[1]["start"], cues[2]["start"])

    def test_procedural_bgm_generation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cache_dir = Path(tmp)
            for preset in SUPPORTED_BGM_PRESETS:
                wav = ensure_procedural_bgm(preset, cache_dir, loop_seconds=4.0)
                self.assertTrue(wav.exists())
                self.assertGreater(wav.stat().st_size, 5000)
            with self.assertRaises(ValueError):
                ensure_procedural_bgm("death_metal_unknown", cache_dir)

    def test_load_brand_override_supports_nested_and_flat(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "brand.json"
            p.write_text(
                json.dumps(
                    {
                        "base_url": "https://trackline.example/",
                        "brand": {
                            "name": "Trackline",
                            "accent_color": "#0ea5e9",
                        },
                    }
                ),
                encoding="utf-8",
            )
            brand_map, base_url = _load_brand_override(str(p))
            self.assertEqual(base_url, "https://trackline.example")
            self.assertEqual(brand_map["name"], "Trackline")
            self.assertEqual(brand_map["accent_color"], "#0ea5e9")

    def test_validate_storyboard_rejects_duplicate_ids(self) -> None:
        bad = {
            "scenes": [
                {"id": "01 home", "title": "A", "narration": "Hello"},
                {"id": "01/home", "title": "B", "narration": "World"},
            ]
        }
        with self.assertRaises(SystemExit):
            validate_storyboard(bad, Path("dummy.yaml"))

    def test_get_h264_encoder_args_override(self) -> None:
        prev = os.environ.get("TUTORIAL_STUDIO_HWACCEL")
        try:
            os.environ["TUTORIAL_STUDIO_HWACCEL"] = "0"
            args = get_h264_encoder_args(quality="standard")
            self.assertIn("libx264", args)
            self.assertIn("yuv420p", args)
        finally:
            if prev is None:
                os.environ.pop("TUTORIAL_STUDIO_HWACCEL", None)
            else:
                os.environ["TUTORIAL_STUDIO_HWACCEL"] = prev

    def test_build_karaoke_cues_from_words(self) -> None:
        words = [
            {"word": "Welcome", "start": 0.0, "end": 0.4},
            {"word": "to", "start": 0.4, "end": 0.55},
            {"word": "Tutorial", "start": 0.55, "end": 0.95},
            {"word": "Studio.", "start": 0.95, "end": 1.35},
            {"word": "Fast", "start": 1.5, "end": 1.8},
            {"word": "renders.", "start": 1.8, "end": 2.2},
        ]
        frames = build_karaoke_cues_from_words(words, offset_sec=1.0, max_words_per_cue=4)
        self.assertEqual(len(frames), 6)
        self.assertAlmostEqual(frames[0]["start"], 1.0, places=2)
        self.assertEqual(frames[0]["active_idx"], 0)
        self.assertEqual(frames[0]["words"], ["Welcome", "to", "Tutorial", "Studio."])
        self.assertEqual(frames[4]["words"], ["Fast", "renders."])
        self.assertEqual(frames[4]["active_idx"], 0)
        for i in range(len(frames) - 1):
            self.assertLessEqual(frames[i]["end"], frames[i + 1]["start"])

    def test_align_groups_to_words_whisper_and_fallback(self) -> None:
        # Explicit '|' groups aligned to Whisper word timestamps
        ts = [
            {"word": "Stop", "start": 0.1, "end": 0.35},
            {"word": "guessing", "start": 0.4, "end": 0.85},
            {"word": "where", "start": 0.9, "end": 1.1},
            {"word": "fleets", "start": 1.15, "end": 1.5},
            {"word": "sit.", "start": 1.55, "end": 1.9},
        ]
        groups = align_groups_to_words(
            "Stop guessing | where fleets | sit.",
            audio_duration=2.4,
            word_timestamps=ts,
            mark_text="fleets",
        )
        self.assertEqual([g.text for g in groups], ["Stop guessing", "where fleets", "sit."])
        self.assertAlmostEqual(groups[0].start, 0.10, places=2)
        self.assertGreater(groups[1].start, groups[0].start)
        self.assertTrue(groups[1].is_marked)
        self.assertFalse(groups[0].is_marked)

        # Fallback without Whisper timestamps stays monotonic and bounded
        fb = align_groups_to_words("Real time telemetry", audio_duration=2.0, word_timestamps=None)
        self.assertEqual(len(fb), 3)
        for i in range(len(fb) - 1):
            self.assertLess(fb[i].start, fb[i + 1].start)
        self.assertLessEqual(fb[-1].start, 2.0)

    def test_hf_transitions_validation_and_immediate_render_safety(self) -> None:
        with self.assertRaises(ValueError):
            normalize_transition("spin_explode")

        t_in, t_out = resolve_scene_transitions({}, kind="scene", is_launch_template=True)
        self.assertEqual((t_in, t_out), ("carried_left", "carried_left"))

        leg_in, leg_out = resolve_scene_transitions({}, kind="scene", is_launch_template=False)
        self.assertEqual((leg_in, leg_out), ("none", "fade"))

        tweens = build_transition_tweens("#sc_01-stage", 3.0, trans_in="iris", trans_out="wipe_inset")
        self.assertEqual(len(tweens), 2)
        self.assertIn("circle(0%", tweens[0])
        self.assertIn("immediateRender: false", tweens[1])
        for tw in tweens:
            self.assertTrue(tw.startswith(".fromTo("))

    def test_launch_templates_respect_hyperframes_invariants(self) -> None:
        brand = BrandTheme(
            name="GridPulse",
            tagline="Telemetry",
            logo_letter="G",
            accent_color="#0284c7",
            accent_dark="#0369a1",
            website="https://example.com",
        )
        sc = HyperFramesSceneInput(
            id="sc_01_test",
            chapter_num="01",
            title="Live Telemetry",
            subtitle="Sub-second packets",
            duration=3.2,
            audio_path=None,
            audio_duration=2.8,
            visual={
                "type": "kinetic_hook",
                "headline": "Stop guessing | track live",
                "mark": "track live",
                "value": "<40",
                "unit": "ms",
                "label": "Latency",
                "callout": {"text": "Synced", "x": 40, "y": 40},
                "cta_label": "Book Demo",
            },
        )
        outputs = [
            render_kinetic_hook_template(
                "sc_01_hook", brand=brand, width=1080, height=1920, duration=3.2,
                scene=sc, trans_in="none", trans_out="carried_left",
            ),
            render_stat_beat_template(
                "sc_02_stat", brand=brand, width=1080, height=1920, duration=3.0,
                scene=sc, trans_in="carried_left", trans_out="wipe_inset",
            ),
            render_feature_spotlight_template(
                "sc_03_spot", brand=brand, width=1080, height=1920, duration=3.5,
                scene=sc, image_rel="assets/ui.png", trans_in="wipe_inset", trans_out="carried_up",
            ),
            render_brand_lockup_template(
                "sc_04_lock", brand=brand, width=1080, height=1920, duration=2.8,
                scene=sc, trans_in="carried_up", trans_out="hard_cut",
            ),
        ]
        for comp_id, html in zip(("sc_01_hook", "sc_02_stat", "sc_03_spot", "sc_04_lock"), outputs):
            self.assertIn("<template>", html)
            self.assertIn(f'data-composition-id="{comp_id}"', html)
            self.assertIn(f'window.__timelines["{comp_id}"]', html)
            self.assertIn("gsap.timeline(", html)
            self.assertNotIn("gsap.from(", html)
            self.assertIn(".fromTo(", html)
        # Ensure stat_beat counter target object uses 3-arg fromTo(target, from, to, pos)
        self.assertIn("const sc_02_stat_cnt = ", outputs[1])
        self.assertIn(".fromTo(sc_02_stat_cnt,", outputs[1])

    def test_procedural_sfx_synthesis_and_resolve(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            cache_dir = tmp_path / "cache"
            for name in ("pop", "whoosh", "boing", "chime"):
                self.assertIn(name, SUPPORTED_SFX)
                wav = ensure_procedural_sfx(name, cache_dir)
                self.assertTrue(wav.exists())
                self.assertGreater(wav.stat().st_size, 1000)

            events = resolve_scene_sfx(
                [{"name": "pop", "at": 0.25, "volume": 0.6}, {"name": "ding", "at": -0.5}],
                scene_start_sec=2.0,
                scene_duration=4.0,
                base_dir=tmp_path,
                cache_dir=cache_dir,
            )
            self.assertEqual(len(events), 2)
            self.assertAlmostEqual(events[0][1], 2.25, places=3)
            self.assertAlmostEqual(events[0][2], 0.6, places=3)
            self.assertAlmostEqual(events[1][1], 5.5, places=3)

            with self.assertRaises(ValueError):
                ensure_procedural_sfx("laser_explode_unknown", cache_dir)

    def test_lipsync_cues_from_words(self) -> None:
        words = [
            {"word": "Boom", "start": 0.1, "end": 0.5},
            {"word": "Hello", "start": 0.7, "end": 1.2},
        ]
        with tempfile.TemporaryDirectory() as tmp:
            dummy = Path(tmp) / "fake.mp3"
            dummy.write_bytes(b"")
            cues = extract_mouth_cues(dummy, audio_duration=2.0, word_timestamps=words, cache_dir=Path(tmp))
            self.assertGreaterEqual(len(cues), 3)
            for c in cues:
                self.assertIn(c["value"], {"X", "A", "B", "C", "D", "E", "F", "G", "H"})
                self.assertGreater(c["end"], c["start"])

    def test_creative_templates_respect_hyperframes_invariants(self) -> None:
        brand = BrandTheme(
            name="Studio", tagline="Demo", logo_letter="S",
            accent_color="#2563eb", accent_dark="#1d4ed8", website="https://example.com",
        )
        wb_scene = HyperFramesSceneInput(
            id="sc_wb", chapter_num="01", title="Pipeline", subtitle="Three steps",
            duration=4.0, audio_path=None, audio_duration=3.5,
            visual={
                "type": "whiteboard",
                "headline": "How It Works",
                "nodes": [{"label": "A", "detail": "One"}, {"label": "B", "detail": "Two"}],
            },
        )
        ct_scene = HyperFramesSceneInput(
            id="sc_ct", chapter_num="02", title="Maya", subtitle="Greeting",
            duration=4.0, audio_path=None, audio_duration=3.5,
            visual={"type": "cartoon_scene", "speaker": "Maya", "bubble": "Hi!", "pose": "wave"},
            viseme_cues=[
                {"start": 0.0, "end": 0.3, "value": "X"},
                {"start": 0.3, "end": 0.6, "value": "D"},
                {"start": 0.6, "end": 1.0, "value": "F"},
            ],
        )
        wb_html = render_whiteboard_template("sc_01_wb", brand=brand, width=1920, height=1080, duration=4.0, scene=wb_scene)
        ct_html = render_cartoon_scene_template("sc_02_ct", brand=brand, width=1920, height=1080, duration=4.0, scene=ct_scene)
        for cid, doc in (("sc_01_wb", wb_html), ("sc_02_ct", ct_html)):
            self.assertIn("<template>", doc)
            self.assertIn(f'data-composition-id="{cid}"', doc)
            self.assertIn(f'window.__timelines["{cid}"]', doc)
            self.assertNotIn("gsap.from(", doc)
            self.assertIn(".fromTo(", doc)
        self.assertIn("strokeDashoffset", wb_html)
        self.assertIn("sc_02_ct-ch1-m-D", ct_html)
        self.assertIn("sc_02_ct-ch1-m-F", ct_html)


if __name__ == "__main__":
    unittest.main()