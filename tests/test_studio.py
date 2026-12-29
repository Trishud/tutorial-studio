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

from cli import _load_brand_override, _validate_storyboard  # noqa: E402
from studio_server import start_server  # noqa: E402
from engine import (  # noqa: E402
    BrandTheme,
    RecordedScene,
    SceneSpec,
    apply_pronunciation,
    build_karaoke_cues_from_words,
    build_srt_cues,
    get_h264_encoder_args,
    sanitize_filename_token,
)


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
        sc = RecordedScene(
            spec=SceneSpec(
                id="01_main",
                chapter_num="01",
                title="Main",
                subtitle="Sub",
                narration="Hello world from tutorial studio.",
                action=lambda _st: None,
            ),
            audio_path=Path("/tmp/a.mp3"),
            audio_duration=4.0,
            start_sec=0.0,
            end_sec=4.5,
        )
        cues = build_srt_cues(
            intro_narration="Intro clip.",
            intro_duration=3.0,
            intro_audio_duration=2.0,
            outro_narration="Bye.",
            outro_start=7.5,
            outro_duration=2.5,
            outro_audio_duration=1.5,
            scenes=[sc],
        )
        self.assertEqual(len(cues), 3)
        self.assertAlmostEqual(cues[0][0], 0.30, places=2)
        self.assertAlmostEqual(cues[0][1], 2.30, places=2)
        self.assertAlmostEqual(cues[1][0], 3.0, places=2)
        self.assertAlmostEqual(cues[1][1], 7.0, places=2)
        self.assertAlmostEqual(cues[2][0], 7.8, places=2)
        self.assertAlmostEqual(cues[2][1], 9.3, places=2)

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
            _validate_storyboard(bad, Path("dummy.yaml"))

    def test_studio_server_endpoints_and_path_guard(self) -> None:
        server = start_server(host="127.0.0.1", port=0)
        port = server.server_address[1]
        t = threading.Thread(target=server.serve_forever, daemon=True)
        t.start()
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health") as resp:
                self.assertEqual(resp.status, 200)
                self.assertTrue(json.loads(resp.read().decode("utf-8"))["ok"])

            with urllib.request.urlopen(f"http://127.0.0.1:{port}/") as resp:
                self.assertEqual(resp.status, 200)
                html = resp.read().decode("utf-8")
                self.assertIn("Tutorial Studio", html)

            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/voices") as resp:
                voices = json.loads(resp.read().decode("utf-8"))
                self.assertTrue(any(v["id"] == "af_heart" for v in voices["kokoro"]))

            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/storyboards") as resp:
                lib = json.loads(resp.read().decode("utf-8"))
                self.assertIn("storyboards", lib)
                self.assertIn("renders", lib)

            with self.assertRaises(urllib.error.HTTPError) as ctx:
                urllib.request.urlopen(f"http://127.0.0.1:{port}/api/media?path=/etc/passwd")
            self.assertEqual(ctx.exception.code, 404)
        finally:
            server.shutdown()
            server.server_close()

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
        from hf_motion import align_groups_to_words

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
        from hf_transitions import build_transition_tweens, normalize_transition, resolve_scene_transitions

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
        from hf_launch_templates import (
            render_brand_lockup_template,
            render_feature_spotlight_template,
            render_kinetic_hook_template,
            render_stat_beat_template,
        )
        from hyperframes_renderer import HyperFramesSceneInput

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


if __name__ == "__main__":
    unittest.main()
