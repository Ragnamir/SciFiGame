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

import contextlib
import io
import json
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
        self._saved_env = {k: os.environ.get(k) for k in
                           ("LLM_API_KEY", "VISION_MODEL", "SPRITE_NO_CACHE")}
        flow._VISION_GATE.clear()
        # A persisted positive probe would short-circuit the blind-model test,
        # so the on-disk cache is off for the duration of this case.
        os.environ["SPRITE_NO_CACHE"] = "1"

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


class GatewayCapsCase(unittest.TestCase):
    def _gw(self, calls):
        from nb_gateway import Gateway

        gw = Gateway(api_key="k", base_url="http://gateway.test", model="m1")

        def fake_caps(model=None):
            calls.append(model)
            return {"supported": True, "opts": {"batch": 2}, "raw": {}}

        gw.capabilities = fake_caps
        return gw

    def test_caps_probed_once_per_model(self) -> None:
        import tempfile

        cfg = {"base_url": "http://gateway.test", "model": "m1"}
        calls: list = []
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            gw = self._gw(calls)
            first = flow._gateway_caps(gw, cfg, root)
            second = flow._gateway_caps(gw, cfg, root)
            self.assertEqual(len(calls), 1)
            self.assertEqual(first, second)
            self.assertEqual(second["opts"], {"batch": 2})
            self.assertTrue((root / ".cache" / "gateway_caps.json").is_file())
            flow._gateway_caps(gw, dict(cfg, model="m2"), root)
            self.assertEqual(len(calls), 2)

    def test_unknown_caps_do_not_raise(self) -> None:
        import contextlib
        import io

        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            flow._report_caps({"supported": None, "reason": "404"}, {})
            flow._report_caps({"supported": True, "opts": ["batch"]}, {})
        self.assertIn("unknown", buf.getvalue())


class UploadRetryCase(unittest.TestCase):
    def test_failed_upload_is_retried_serially_in_order(self) -> None:
        import tempfile

        from nb_gateway import Gateway, GatewayError

        with tempfile.TemporaryDirectory() as td:
            names = ("a.png", "b.png", "c.png")
            paths = []
            for name in names:
                p = Path(td) / name
                p.write_bytes(name.encode())
                paths.append(p)
            gw = Gateway(api_key="k", base_url="http://gateway.test",
                         model="m1", upload_workers=3)
            tried: list = []

            def flaky(path, purpose="vision"):
                tried.append(path.name)
                if path.name == "b.png" and tried.count("b.png") == 1:
                    raise GatewayError("transient 503")
                return f"file-{path.stem}"

            gw.upload = flaky
            ids = gw.upload_many(paths, workers=3, log=lambda *_: None)
            self.assertEqual(ids, ["file-a", "file-b", "file-c"])
            self.assertEqual(tried.count("b.png"), 2)


class BackoffCase(unittest.TestCase):
    def test_wait_collects_a_fast_job_before_the_full_interval(self) -> None:
        import time as _time

        from nb_gateway import Gateway

        gw = Gateway(api_key="k", base_url="http://gateway.test", model="m1",
                     poll_interval=4.0)
        polls: list = []

        def fake_json(path, body=None, method="GET"):
            polls.append(path)
            return {"status": "queued" if len(polls) < 3 else "success"}, {}

        gw._json = fake_json
        sleeps: list = []
        real_sleep = _time.sleep
        _time.sleep = sleeps.append
        try:
            out = gw.wait("job-1")
        finally:
            _time.sleep = real_sleep
        self.assertEqual(out["status"], "success")
        self.assertEqual(sleeps, [0.5, 1.0])


class VisionCacheKeyCase(unittest.TestCase):
    def test_same_inputs_share_a_key_and_brief_changes_it(self) -> None:
        import tempfile

        from PIL import Image

        run = sp.load_run(ROOT, "rebels", "shooter")
        cfg = {"api_key": "k", "model": "vision-a", "max_side": 1024,
               "image_quality": 0}
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            sheet = tmp / "sheet.png"
            style = tmp / "style.jpg"
            layout = tmp / "layout.png"
            for p, colour in ((sheet, "red"), (style, "blue"),
                              (layout, "white")):
                Image.new("RGB", (32, 32), colour).save(p)
            a = flow._vision_cache_key(run, sheet, style, layout, "brief", cfg)
            b = flow._vision_cache_key(run, sheet, style, layout, "brief", cfg)
            c = flow._vision_cache_key(run, sheet, style, layout, "other",
                                       cfg)
            d = flow._vision_cache_key(run, sheet, style, layout, "brief",
                                       dict(cfg, model="vision-b"))
            self.assertEqual(a, b)
            self.assertNotEqual(a, c)
            self.assertNotEqual(a, d)

class VisionLadderCase(unittest.TestCase):
    """The vision ladder must be bounded and must not pay for the full prompt
    when a compact answer was merely truncated.

    Measured on one gold sheet with one identical request: 4.4s / 74.8s /
    206.6s (completion tokens 248 / 1247 / 1959).  That spread is the model's
    own variance, so the ladder has to (a) retry the cheap compact rung instead
    of escalating to the long full prompt and (b) stop at a deadline.
    """

    def setUp(self) -> None:
        self._saved_env = {k: os.environ.get(k) for k in ("SPRITE_NO_CACHE",)}
        os.environ["SPRITE_NO_CACHE"] = "1"
        self.spec = sp.load_run(ROOT, "rebels", "shooter")
        self.sheet = ROOT / "refs" / "rebels" / "shooter_sheet.jpg"
        self.style = ROOT / "refs" / "style origins" / "rebel.jpg"
        self.cfg = dict(flow.VISION_DEFAULTS, api_key="test-key")

    def tearDown(self) -> None:
        for k, v in self._saved_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v

    GOOD = {"choices": [{"finish_reason": "stop", "message": {
        "content": json.dumps({"verdict": "WARN", "style_match": 0.6,
                               "is_grid": True, "missing": [],
                               "problems": ["soft edges"], "fix": []})}}]}
    TRUNCATED = {"choices": [{"finish_reason": "length", "message": {
        "content": '{"verdict": "WA'}}]}
    PROSE = {"choices": [{"finish_reason": "stop", "message": {
        "content": "It looks broadly fine to me."}}]}

    def _review(self, responder, **over):
        calls = []
        orig = flow._post_chat

        def fake(cfg_, payload):
            calls.append((cfg_, payload))
            res = responder(len(calls))
            if isinstance(res, Exception):
                raise res
            return res

        flow._post_chat = fake
        try:
            out, _ = flow.vision_review(
                ROOT, self.spec, self.sheet, self.style, None,
                cfg=dict(self.cfg, **over), use_cache=False)
        finally:
            flow._post_chat = orig
        return out, calls

    def test_truncated_compact_retries_compact(self) -> None:
        out, calls = self._review(
            lambda n: self.TRUNCATED if n == 1 else self.GOOD)
        self.assertEqual(out["status"], "ok")
        self.assertEqual(out["verdict"], "WARN")
        self.assertEqual([c[1]["max_tokens"] for c in calls], [2048, 4096],
                         "a truncated compact reply must be retried compact")
        self.assertEqual([r["compact"] for r in out["rungs"]], [True, True])

    def test_prose_falls_back_to_the_full_prompt(self) -> None:
        out, calls = self._review(lambda n: self.PROSE if n < 3 else self.GOOD)
        self.assertEqual(out["status"], "ok")
        self.assertEqual([c[1]["max_tokens"] for c in calls],
                         [2048, 4096, int(self.cfg["max_tokens"])])
        self.assertFalse(out["rungs"][-1]["compact"])

    def test_deadline_stops_before_a_call(self) -> None:
        out, calls = self._review(lambda n: self.GOOD, deadline=5)
        self.assertEqual(out["status"], "timeout")
        self.assertEqual(calls, [], "no rung may start inside the deadline tail")

    def test_rung_timeout_is_bounded_by_the_deadline(self) -> None:
        _out, calls = self._review(
            lambda n: TimeoutError("The read operation timed out"),
            deadline=40)
        self.assertLessEqual(calls[0][0]["timeout"], 40)

    def test_read_timeout_is_not_an_error(self) -> None:
        out, _calls = self._review(
            lambda n: TimeoutError("The read operation timed out"))
        self.assertEqual(out["status"], "timeout")
        self.assertIn("timed out", out["reason"])

    def _inspect_with(self, vis, bound=None):
        orig_gate = flow._require_vision
        orig_vis = flow.vision_review
        orig_bound = flow.structural_bound
        flow._require_vision = lambda root, cfg=None: self.cfg
        flow.vision_review = lambda *a, **k: (vis, self.cfg)
        if bound is not None:
            flow.structural_bound = lambda *a, **k: ([], set(bound), None, True)
        buf = io.StringIO()
        try:
            with contextlib.redirect_stdout(buf):
                rc = flow.cmd_inspect(ROOT, "rebels", "shooter",
                                      str(self.sheet))
        finally:
            flow._require_vision = orig_gate
            flow.vision_review = orig_vis
            flow.structural_bound = orig_bound
        return rc, buf.getvalue()

    def test_inspect_degrades_loudly_on_timeout(self) -> None:
        rc, text = self._inspect_with(
            {"status": "timeout", "reason": "deadline", "elapsed_s": 150.0})
        self.assertEqual(rc, 0, text)
        self.assertIn("TIMEOUT", text)
        self.assertIn("degraded", text)

    def test_vision_fail_without_missing_parts_is_a_warn(self) -> None:
        # The model's verdict alone must not reject a sheet whose every
        # required part the binder found: 4 of 5 gold sheets drew a vision
        # FAIL at style_match 0.55, so a hard FAIL on the verdict alone would
        # block every accepted sheet.
        rc, text = self._inspect_with(
            {"status": "ok", "verdict": "FAIL", "style_match": 0.55,
             "is_grid": True, "slots": {}, "problems": ["style drift"],
             "fix": []})
        self.assertEqual(rc, 0, text)
        self.assertIn("gate        : WARN", text)

    def test_absent_required_part_fails_the_gate(self) -> None:
        # A slot the model calls missing AND the binder cannot find is a real
        # absence: the gate must reject the sheet, not WARN it.
        absent = set(flow._absent_by_design(self.spec))
        expected = [s for s, _ in flow._slot_descriptions(self.spec)
                    if s not in absent]
        slots = {s: True for s in expected}
        slots[expected[-1]] = False
        rc, text = self._inspect_with(
            {"status": "ok", "verdict": "WARN", "style_match": 0.6,
             "is_grid": True, "slots": slots, "problems": [], "fix": []},
            bound=expected[:-1])
        self.assertIn("gate        : FAIL", text)
        self.assertEqual(rc, 1)

    def test_vision_false_negative_on_a_bound_part_is_a_warn(self) -> None:
        absent = set(flow._absent_by_design(self.spec))
        expected = [s for s, _ in flow._slot_descriptions(self.spec)
                    if s not in absent]
        slots = {s: True for s in expected}
        slots[expected[-1]] = False
        rc, text = self._inspect_with(
            {"status": "ok", "verdict": "FAIL", "style_match": 0.55,
             "is_grid": True, "slots": slots, "problems": [], "fix": []},
            bound=expected)
        self.assertEqual(rc, 0, text)
        self.assertIn("pixels present", text)

    def test_inspect_record_carries_tokens(self) -> None:
        vis = {"status": "ok", "verdict": "FAIL", "style_match": 0.55,
               "is_grid": True, "slots": {}, "problems": [], "fix": [],
               "usage": {"prompt_tokens": 10, "completion_tokens": 5,
                         "total_tokens": 15}}
        self._inspect_with(vis)
        rec = json.loads(
            (ROOT / "refs" / "incoming" / "rebels" / "shooter" / "inspect"
             / "inspect.json").read_text())
        self.assertEqual(rec["tokens"]["total_tokens"], 15)



class GuideFrameRuleCase(unittest.TestCase):
    def test_requirements_forbid_guide_frames(self) -> None:
        run = sp.load_run(ROOT, "undying", "runner")
        reqs = " ".join(flow._requirements(run)).lower()
        self.assertIn("no cell borders", reqs)
        self.assertIn("frames", reqs)
        self.assertIn("labels", reqs)

    def test_gold_sheet_has_no_frame_rules(self) -> None:
        gold = ROOT / "refs" / "rebels" / "melee_sheet.jpg"
        self.assertEqual(flow._guide_frame_rows(gold), [])

    def test_copied_layout_frames_are_detected(self) -> None:
        failed = (ROOT / "refs" / "incoming" / "undying" / "runner"
                  / "attempts" / "attempt_03.png")
        if not failed.is_file():
            self.skipTest("no failed attempt on disk")
        self.assertGreaterEqual(len(flow._guide_frame_rows(failed)), 3)


class BatchCliCase(unittest.TestCase):
    def test_bad_pair_is_rejected(self) -> None:
        with self.assertRaises(SystemExit):
            flow.main(["batch", "shooter", "--dry-run"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
