#!/usr/bin/env python3
"""Regression tests for the equipment gate in ai_sprite_flow.py.

The text-to-image brief/prompt must only demand equipment (weapon/helmet
separation, empty hands, compositing anchors) for roles that actually carry
separate item/helmet cells.  The quadruped ``rebels/runner`` has
``equipment: none`` and no hands, so the separation clause must never reach its
brief or prompt — it would fight the pose contract.  An equipped role such as
``rebels/shooter`` must keep the clause.

    python3 test_ai_sprite_flow.py
"""
from __future__ import annotations

import os
import unittest
from pathlib import Path

import ai_sprite_flow as flow
import sprite_pipeline as sp

ROOT = Path(__file__).resolve().parent


class EquipmentGateCase(unittest.TestCase):
    def test_runner_has_no_equipment(self) -> None:
        run = sp.load_run(ROOT, "rebels", "runner")
        self.assertFalse(flow._has_equipment(run))

    def test_shooter_has_equipment(self) -> None:
        run = sp.load_run(ROOT, "rebels", "shooter")
        self.assertTrue(flow._has_equipment(run))

    def test_requirements_gate_separation(self) -> None:
        runner = sp.load_run(ROOT, "rebels", "runner")
        shooter = sp.load_run(ROOT, "rebels", "shooter")
        runner_reqs = " ".join(flow._requirements(runner)).lower()
        shooter_reqs = " ".join(flow._requirements(shooter)).lower()
        self.assertNotIn("empty hand", runner_reqs)
        self.assertNotIn("bare-head", runner_reqs)
        self.assertIn("empty hand", shooter_reqs)
        self.assertIn("bare-head", shooter_reqs)

    def test_prompt_gates_equipment_language(self) -> None:
        runner = sp.load_run(ROOT, "rebels", "runner")
        shooter = sp.load_run(ROOT, "rebels", "shooter")
        runner_prompt = flow.build_prompt(runner, "rebel", None, runner["rows"]).lower()
        shooter_prompt = flow.build_prompt(shooter, "rebel", None, shooter["rows"]).lower()

        for phrase in ("separation rule", "empty hand", "bare-head", "compositing anchor"):
            self.assertNotIn(phrase, runner_prompt, f"runner prompt leaked: {phrase}")
        self.assertIn("pose contract", runner_prompt)

        for phrase in ("separation rule", "empty hand", "compositing anchor"):
            self.assertIn(phrase, shooter_prompt, f"shooter prompt missing: {phrase}")

    def test_brief_fallback_gates_equipment_language(self) -> None:
        runner = sp.load_run(ROOT, "rebels", "runner")
        shooter = sp.load_run(ROOT, "rebels", "shooter")
        runner_brief = flow._brief_fallback(runner, "rebel").lower()
        shooter_brief = flow._brief_fallback(shooter, "rebel").lower()
        self.assertNotIn("bare-head", runner_brief)
        self.assertNotIn("empty hand", runner_brief)
        self.assertIn("bare-head", shooter_brief)
        self.assertIn("empty hand", shooter_brief)

    def test_equipment_flag_matches_all_roles(self) -> None:
        expected = {
            "runner": False,
            "melee": True,
            "shooter": True,
            "flyer": True,
            "shield": True,
            "heavy": True,
        }
        for role, want in expected.items():
            run = sp.load_run(ROOT, "rebels", role)
            self.assertEqual(flow._has_equipment(run), want, role)


class VisionGateCase(unittest.TestCase):
    """If the reviewer LLM cannot actually see images, the flow must stop."""

    def setUp(self) -> None:
        self._saved_gate = dict(flow._VISION_GATE)
        self._saved_env = {k: os.environ.get(k)
                           for k in ("LLM_API_KEY", "VISION_MODEL")}
        flow._VISION_GATE.clear()

    def tearDown(self) -> None:
        flow._VISION_GATE.clear()
        flow._VISION_GATE.update(self._saved_gate)
        for k, v in self._saved_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v

    def test_missing_key_stops_hard(self) -> None:
        os.environ.pop("LLM_API_KEY", None)
        cfg = flow._llm_cfg(ROOT)
        self.assertFalse(cfg["api_key"])
        with self.assertRaises(SystemExit) as cm:
            flow._require_vision(ROOT)
        msg = str(cm.exception)
        self.assertIn("STOP", msg)
        self.assertIn("vision", msg.lower())
        self.assertIn("LLM_API_KEY", msg)

    def test_blind_model_stops_hard(self) -> None:
        # A model that answers without reading the probe code is treated as
        # blind: the gate must refuse to continue.
        os.environ["LLM_API_KEY"] = "test-key"
        cfg = flow._llm_cfg(ROOT)
        orig = flow._post_chat
        flow._post_chat = lambda cfg_, payload: {
            "choices": [{"message": {"content": "I cannot see images."}}]}
        try:
            with self.assertRaises(SystemExit) as cm:
                flow._require_vision(ROOT)
        finally:
            flow._post_chat = orig
        msg = str(cm.exception)
        self.assertIn("STOP", msg)
        self.assertIn("cannot see images", msg)

    def test_vision_model_sighted_passes(self) -> None:
        os.environ["LLM_API_KEY"] = "test-key"
        cfg = flow._llm_cfg(ROOT)
        orig_probe_img = flow._vision_probe_image
        orig = flow._post_chat
        flow._vision_probe_image = lambda: ("ABCD", "data:image/png;base64,AA==")
        flow._post_chat = lambda cfg_, payload: {
            "choices": [{"message": {"content": "ABCD"}}]}
        try:
            flow._require_vision(ROOT)
        finally:
            flow._vision_probe_image = orig_probe_img
            flow._post_chat = orig
        self.assertTrue(flow._VISION_GATE.get("ok"))

    def test_cached_gate_skips_reprobe(self) -> None:
        os.environ["LLM_API_KEY"] = "test-key"
        flow._VISION_GATE.update(ok=True, reason="ok")
        calls = {"n": 0}
        orig = flow._post_chat
        flow._post_chat = lambda cfg_, payload: calls.__setitem__("n", calls["n"] + 1)
        try:
            flow._require_vision(ROOT)
        finally:
            flow._post_chat = orig
        self.assertEqual(calls["n"], 0)

    def test_inspect_stops_when_vision_missing(self) -> None:
        os.environ.pop("LLM_API_KEY", None)
        # A sheet path that exists is irrelevant: the gate fires first.
        sheet = ROOT / "refs" / "incoming" / "test_photo.png"
        with self.assertRaises(SystemExit) as cm:
            flow.cmd_inspect(ROOT, "rebels", "shooter", str(sheet))
        self.assertIn("STOP", str(cm.exception))

    def test_generate_stops_before_spend_when_blind(self) -> None:
        os.environ.pop("LLM_API_KEY", None)
        with self.assertRaises(SystemExit) as cm:
            flow.cmd_generate(ROOT, "rebels", "shooter", review=True,
                              vision=True)
        self.assertIn("STOP", str(cm.exception))

    def test_no_vision_optout_bypasses_gate(self) -> None:
        saved = {k: os.environ.get(k) for k in
                 ("LLM_API_KEY", "NanoBanana_API_KEY", "IMAGE_MODEL_API_KEY")}
        for k in saved:
            os.environ.pop(k, None)
        calls = {"n": 0}
        orig_gate = flow._require_vision

        def _spy(root, cfg=None):
            calls["n"] += 1
            raise SystemExit("gate should not run with vision=False")

        flow._require_vision = _spy
        try:
            # review=True but vision=False: the gate is skipped; with no gateway
            # key the flow stops on the key check (before any disk/network work).
            with self.assertRaises(SystemExit) as cm:
                flow.cmd_generate(ROOT, "rebels", "shooter", review=True,
                                  vision=False, dry_run=False)
        finally:
            flow._require_vision = orig_gate
            for k, v in saved.items():
                if v is not None:
                    os.environ[k] = v
        self.assertEqual(calls["n"], 0)
        self.assertIn("no gateway api key", str(cm.exception))


class PresenceGateCase(unittest.TestCase):
    """Presence is a pixel fact: the structural binder is the arbiter.

    A vision model that reports a part missing must not reject a sheet whose
    pixels the binder actually segmented -- that is a false negative, a WARN.
    Only a slot the binder also could not find is a hard FAIL.
    """

    def test_vision_false_negative_is_soft(self) -> None:
        run = sp.load_run(ROOT, "rebels", "heavy")
        vis = {"slots": {"run_1": False, "run_2": False, "idle": True,
                         "attack": False, "dead": False}}
        # The binder found run_1/run_2/attack; it did not find dead.
        bound = {"run_1", "run_2", "idle", "attack"}
        missing, soft, unexpected, _ok = flow._presence_gate(
            run, vis, bound=bound)
        self.assertEqual(missing, ["dead"])
        self.assertEqual(sorted(soft), ["attack", "run_1", "run_2"])
        self.assertEqual(unexpected, [])

    def test_no_binder_means_vision_is_authoritative(self) -> None:
        run = sp.load_run(ROOT, "rebels", "heavy")
        vis = {"slots": {"run_1": False}}
        missing, soft, _u, _ok = flow._presence_gate(run, vis, bound=None)
        self.assertEqual(missing, ["run_1"])
        self.assertEqual(soft, [])

    def test_unmentioned_slot_counts_as_present(self) -> None:
        run = sp.load_run(ROOT, "rebels", "heavy")
        vis = {"slots": {}}
        missing, soft, _u, _ok = flow._presence_gate(run, vis, bound=None)
        self.assertEqual(missing, [])
        self.assertEqual(soft, [])


class ResponseLookupCase(unittest.TestCase):
    """The candidate sheet lookup must never pick a request-bundle input."""

    def test_ignores_reference_and_style_images(self) -> None:
        import tempfile

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            d = root / "refs" / "incoming" / "rebels" / "shooter"
            d.mkdir(parents=True)
            resp = d / "response.png"
            resp.write_bytes(b"x")
            for name in ("reference.png", "style_reference.jpg",
                         "layout.png", "shooter_sheet.jpg"):
                p = d / name
                p.write_bytes(b"x")
                os.utime(p, (resp.stat().st_atime + 100,
                              resp.stat().st_mtime + 100))
            self.assertEqual(flow._newest_response(root, "rebels",
                                                   "shooter"), resp)

    def test_none_without_response(self) -> None:
        import tempfile

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            d = root / "refs" / "incoming" / "rebels" / "shooter"
            d.mkdir(parents=True)
            (d / "reference.png").write_bytes(b"x")
            self.assertIsNone(flow._newest_response(root, "rebels",
                                                    "shooter"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
