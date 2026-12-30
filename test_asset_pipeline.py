#!/usr/bin/env python3
"""Regression tests for limb counts in the vision-first sprite pipeline.

Covers the editable ``refs/style origins/limb_counts.toml`` contract: separate
arm/leg resolution, the deterministic Anatomy lock in image prompts, the
limb-count constraint given to the text LLM, the reviewer instruction block,
and the verdict audit (living body frames only; mismatch is FAIL for every
race).

    python3 test_asset_pipeline.py
"""

from __future__ import annotations

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

from asset_pipeline import cut, limbs, prompt, review

ROOT = Path(__file__).resolve().parent


class LimbConfigCase(unittest.TestCase):
    def test_default_is_used_when_race_and_role_have_no_entry(self) -> None:
        counts = limbs.resolve_limbs("xenos", "runner", root=ROOT)
        self.assertEqual((counts.arms, counts.legs), (2, 2))

    def test_race_section_overrides_default(self) -> None:
        counts = limbs.resolve_limbs("hive", "shooter", root=ROOT)
        self.assertEqual((counts.arms, counts.legs), (2, 4))

    def test_role_section_overrides_race_field_by_field(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            cfg = Path(td) / "limb_counts.toml"
            cfg.write_text(
                "[default]\narms = 2\nlegs = 2\n\n"
                "[hive]\narms = 2\nlegs = 4\n\n"
                "[hive.runner]\narms = 0\n",
                encoding="utf-8",
            )
            counts = limbs.resolve_limbs(
                "hive", "runner", config_path=cfg, root=ROOT)
        self.assertEqual((counts.arms, counts.legs), (0, 4))

    def test_explicit_zero_overrides_parent(self) -> None:
        counts = limbs.resolve_limbs("hive", "runner", root=ROOT)
        self.assertEqual((counts.arms, counts.legs), (0, 6))

    def test_arms_and_legs_are_independent(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            cfg = Path(td) / "limb_counts.toml"
            cfg.write_text(
                "[default]\narms = 2\nlegs = 2\n\n"
                "[hive]\narms = 3\nlegs = 6\n",
                encoding="utf-8",
            )
            counts = limbs.resolve_limbs(
                "hive", "runner", config_path=cfg, root=ROOT)
        self.assertEqual((counts.arms, counts.legs), (3, 6))

    def test_unknown_race_is_rejected(self) -> None:
        with self.assertRaises(limbs.LimbConfigError):
            limbs.resolve_limbs("nope", "runner", root=ROOT)

    def test_unknown_role_is_rejected(self) -> None:
        with self.assertRaises(limbs.LimbConfigError):
            limbs.resolve_limbs("hive", "nope", root=ROOT)

    def test_unknown_section_and_keys_are_rejected(self) -> None:
        cases = {
            "unknown race": "[default]\narms=2\nlegs=2\n[ghost]\narms=1\n",
            "unknown role": "[default]\narms=2\nlegs=2\n[hive.nope]\narms=1\n",
            "unknown key": "[default]\narms=2\nlegs=2\n[hive]\nwings=2\n",
            "missing default": "[hive]\narms=2\nlegs=2\n",
            "missing field": "[default]\narms=2\n",
        }
        for name, text in cases.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as td:
                cfg = Path(td) / "limb_counts.toml"
                cfg.write_text(text, encoding="utf-8")
                with self.assertRaises(limbs.LimbConfigError):
                    limbs.load_config(cfg, root=ROOT)

    def test_invalid_types_and_negative_counts_are_rejected(self) -> None:
        cases = {
            "negative": "[default]\narms=-1\nlegs=2\n",
            "bool": "[default]\narms=true\nlegs=2\n",
            "float": "[default]\narms=2.0\nlegs=2\n",
            "string": "[default]\narms='2'\nlegs=2\n",
        }
        for name, text in cases.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as td:
                cfg = Path(td) / "limb_counts.toml"
                cfg.write_text(text, encoding="utf-8")
                with self.assertRaises(limbs.LimbConfigError):
                    limbs.load_config(cfg, root=ROOT)

    def test_invalid_toml_and_missing_file_are_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            cfg = Path(td) / "limb_counts.toml"
            cfg.write_text("[default\narms = 2\n", encoding="utf-8")
            with self.assertRaises(limbs.LimbConfigError):
                limbs.load_config(cfg, root=ROOT)
            with self.assertRaises(limbs.LimbConfigError):
                limbs.resolve_limbs(
                    "hive", "runner", config_path=Path(td) / "missing.toml",
                    root=ROOT)

    def test_default_repository_config_covers_every_race_role(self) -> None:
        races, roles = limbs._known_names(ROOT)
        for race in sorted(races):
            for role in sorted(roles):
                counts = limbs.resolve_limbs(race, role, root=ROOT)
                self.assertGreaterEqual(counts.arms, 0)
                self.assertGreaterEqual(counts.legs, 0)


class AnatomyLockCase(unittest.TestCase):
    def test_zero_arms_bans_arms_and_hands(self) -> None:
        block = limbs.anatomy_block(limbs.LimbCount("hive", "runner", 0, 6))
        self.assertIn("exactly 0 arms and exactly 6 legs", block)
        self.assertIn("draw no arms and no hands", block)

    def test_positive_arms_uses_exact_phrase(self) -> None:
        block = limbs.anatomy_block(limbs.LimbCount("hive", "shooter", 2, 4))
        self.assertIn("exactly 2 arms and exactly 4 legs", block)
        self.assertIn("draw exactly 2 arms", block)

    def test_singular_grammar(self) -> None:
        block = limbs.anatomy_block(limbs.LimbCount("mech", "runner", 1, 3))
        self.assertIn("exactly 1 arm and exactly 3 legs", block)

    def test_dead_and_appendages_are_excluded(self) -> None:
        block = limbs.anatomy_block(limbs.LimbCount("hive", "runner", 0, 6))
        self.assertIn("dead corpse frame is excluded", block)
        self.assertIn("tentacles", block)
        self.assertIn("jetpacks", block)

    def test_anatomy_lock_wins_over_other_text(self) -> None:
        block = limbs.anatomy_block(limbs.LimbCount("hive", "shooter", 2, 4))
        self.assertIn("this anatomy lock wins", block)

    def test_block_is_deterministic(self) -> None:
        counts = limbs.LimbCount("hive", "runner", 0, 6)
        self.assertEqual(limbs.anatomy_block(counts), limbs.anatomy_block(counts))


class ReviewBlockCase(unittest.TestCase):
    def test_reviewer_must_count_limbs_and_emit_schema(self) -> None:
        block = limbs.review_block(limbs.LimbCount("rebels", "runner", 0, 4))
        self.assertIn("rebels/runner", block)
        self.assertIn("exactly 0 arms and exactly 4 legs", block)
        self.assertIn('"limbs"', block)
        self.assertIn("limb_count", block)
        self.assertIn("FAIL for every race", block)

    def test_reviewer_skips_dead_and_non_body_assets(self) -> None:
        block = limbs.review_block(limbs.LimbCount("rebels", "runner", 0, 4))
        self.assertIn("`dead`", block)
        self.assertIn("item assets", block)
        self.assertIn("`body`", block)


class PromptCompositionCase(unittest.TestCase):
    def test_image_prompt_layer_order_and_exact_counts(self) -> None:
        text = prompt.compose_image_prompt(
            "hive", "runner", "A low chitin beetle.", root=ROOT)
        shared = prompt.load_shared_prompt(root=ROOT)
        order = [
            shared,
            "Race description — hive",
            "Role description — runner",
            "Anatomy lock — limb counts (authoritative):",
            "Artistic part\n\nA low chitin beetle.",
        ]
        positions = [text.find(part) for part in order]
        self.assertNotIn(-1, positions)
        self.assertEqual(positions, sorted(positions))
        self.assertIn("exactly 0 arms and exactly 6 legs", text)

    def test_shooter_prompt_gets_four_legs(self) -> None:
        text = prompt.compose_image_prompt(
            "hive", "shooter", "A chitin carbine trooper.", root=ROOT)
        self.assertIn("exactly 2 arms and exactly 4 legs", text)

    def test_empty_artistic_part_is_rejected(self) -> None:
        with self.assertRaises(prompt.PromptCompositionError):
            prompt.compose_image_prompt("hive", "runner", "   ", root=ROOT)

    def test_text_llm_input_carries_authoritative_counts(self) -> None:
        text = prompt.compose_llm_prompt("hive", "runner", root=ROOT)
        self.assertIn("exactly 0 arms and exactly 6 legs", text)
        self.assertIn("MUST use exactly these counts", text)
        self.assertIn("this constraint wins", text)
        self.assertIn("Write only the Artistic part", text)

    def test_shared_prompt_block_is_extracted_verbatim(self) -> None:
        text = prompt.load_shared_prompt(root=ROOT)
        self.assertTrue(text.startswith("Render a pixel-art enemy sprite sheet."))
        self.assertIn("No crouch frame for any role.", text)
        self.assertNotIn("```", text)

    def test_shared_prompt_is_conditional_on_anatomy_lock(self) -> None:
        block = " ".join(prompt.load_shared_prompt(root=ROOT).split())
        self.assertIn("Anatomy lock wins", block)
        self.assertIn("when the Anatomy lock gives arms > 0", block)
        self.assertIn("If the Anatomy lock gives arms = 0", block)
        self.assertIn("hands are drawn only when the Anatomy lock gives arms > 0",
                      block)
        self.assertIn("dead corpse is excluded from the limb-count check", block)
        self.assertNotIn("same limb count in every body frame", block)

    def test_missing_style_inputs_are_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "refs" / "style origins" / "races" / "hive").mkdir(
                parents=True)
            (root / "refs" / "style origins" / "roles" / "runner").mkdir(
                parents=True)
            with self.assertRaises(prompt.PromptCompositionError):
                prompt.load_shared_prompt(root=root)
        with self.assertRaises(prompt.PromptCompositionError):
            prompt.compose_image_prompt(
                "hive", "runner", "art", root=ROOT,
                shared_prompt_path=ROOT / "missing.md")


class VerdictAuditCase(unittest.TestCase):
    def _verdict(self, frames: list[dict], verdict: str = "pass") -> dict:
        return {
            "verdict": verdict,
            "checks": [{"id": "style_match", "ok": verdict == "pass"}],
            "failed_checks": [] if verdict == "pass" else ["style_match"],
            "frames": frames,
        }

    def test_matching_living_body_frames_pass(self) -> None:
        verdict = self._verdict([
            {"id": "run_1", "class": "body", "limbs": {"arms": 0, "legs": 6}},
            {"id": "run_2", "class": "body", "limbs": {"arms": 0, "legs": 6}},
        ])
        audit = limbs.audit_verdict(
            verdict, limbs.LimbCount("hive", "runner", 0, 6))
        self.assertTrue(audit["ok"])
        self.assertEqual(audit["mismatches"], [])
        self.assertEqual(audit["missing"], [])

    def test_mismatch_fails_for_every_race(self) -> None:
        for race, role, expected in (
            ("hive", "runner", {"arms": 0, "legs": 6}),
            ("rebels", "runner", {"arms": 0, "legs": 4}),
            ("mech", "runner", {"arms": 0, "legs": 4}),
        ):
            with self.subTest(f"{race}/{role}"):
                verdict = self._verdict([{
                    "id": "run_1", "class": "body",
                    "limbs": {"arms": 2, "legs": 2},
                }])
                counts = limbs.LimbCount(race, role, **expected)
                audit = limbs.audit_verdict(verdict, counts)
                self.assertFalse(audit["ok"])
                self.assertEqual(audit["mismatches"][0]["frame"], "run_1")
                enriched = limbs.apply_limb_audit(verdict, counts)
                self.assertEqual(enriched["verdict"], "fail")
                self.assertIn("limb_count", enriched["failed_checks"])
                check = next(c for c in enriched["checks"]
                             if c["id"] == "limb_count")
                self.assertFalse(check["ok"])

    def test_dead_frame_is_not_counted(self) -> None:
        verdict = self._verdict([
            {"id": "run_1", "class": "body", "limbs": {"arms": 0, "legs": 6}},
            {"id": "dead", "class": "corpse",
             "limbs": {"arms": 99, "legs": 99}},
        ])
        audit = limbs.audit_verdict(
            verdict, limbs.LimbCount("hive", "runner", 0, 6))
        self.assertTrue(audit["ok"])
        self.assertNotIn("dead", audit["frames"])

    def test_head_and_item_frames_are_not_counted(self) -> None:
        verdict = self._verdict([
            {"id": "run_1", "class": "body", "limbs": {"arms": 2, "legs": 4}},
            {"id": "head_1", "class": "head", "limbs": {"arms": 9, "legs": 9}},
            {"id": "carbine_1", "class": "item",
             "limbs": {"arms": 9, "legs": 9}},
        ])
        audit = limbs.audit_verdict(
            verdict, limbs.LimbCount("hive", "shooter", 2, 4))
        self.assertEqual(sorted(audit["frames"]), ["run_1"])

    def test_missing_and_invalid_counts_fail(self) -> None:
        counts = limbs.LimbCount("hive", "runner", 0, 6)
        missing = limbs.audit_verdict(self._verdict([
            {"id": "run_1", "class": "body"},
        ]), counts)
        self.assertFalse(missing["ok"])
        self.assertEqual(missing["missing"], ["run_1"])

        invalid_cases = [
            {"arms": 0},
            {"arms": 0, "legs": "6"},
            {"arms": False, "legs": 6},
            {"arms": 0, "legs": -6},
            "0 arms, 6 legs",
        ]
        for payload in invalid_cases:
            with self.subTest(payload=payload):
                audit = limbs.audit_verdict(self._verdict([
                    {"id": "run_1", "class": "body", "limbs": payload},
                ]), counts)
                self.assertFalse(audit["ok"])
                self.assertIn("run_1", audit["invalid"])

    def test_no_living_body_frames_fails(self) -> None:
        verdict = self._verdict([
            {"id": "dead", "class": "corpse"},
            {"id": "head_1", "class": "head"},
        ])
        audit = limbs.audit_verdict(
            verdict, limbs.LimbCount("hive", "runner", 0, 6))
        self.assertFalse(audit["ok"])

    def test_top_level_limb_counts_frames_format_is_accepted(self) -> None:
        verdict = self._verdict([{"id": "run_1", "class": "body"}])
        verdict["limb_counts"] = {"frames": {
            "run_1": {"arms": 0, "legs": 6}}}
        audit = limbs.audit_verdict(
            verdict, limbs.LimbCount("hive", "runner", 0, 6))
        self.assertTrue(audit["ok"])

    def test_apply_is_idempotent_and_keeps_prior_failures(self) -> None:
        counts = limbs.LimbCount("hive", "shooter", 2, 4)
        verdict = self._verdict([
            {"id": "run_1", "class": "body", "limbs": {"arms": 2, "legs": 4}},
        ], verdict="fail")
        first = limbs.apply_limb_audit(verdict, counts)
        second = limbs.apply_limb_audit(first, counts)
        self.assertEqual(second, first)
        self.assertEqual(second["failed_checks"], ["style_match"])
        self.assertTrue(second["limb_counts"]["ok"])
        self.assertEqual(second["frames"][0]["limbs"],
                         {"arms": 2, "legs": 4})

    def test_format_and_note_expose_expected_and_found(self) -> None:
        verdict = self._verdict([
            {"id": "run_1", "class": "body", "limbs": {"arms": 2, "legs": 2}},
        ])
        audit = limbs.audit_verdict(
            verdict, limbs.LimbCount("hive", "runner", 0, 6))
        note = limbs.audit_note(audit)
        self.assertIn("run_1", note)
        self.assertIn("expected arms=0 legs=6", note)
        rendered = limbs.format_audit(audit)
        self.assertIn("expected: arms=0 legs=6", rendered)
        self.assertIn("run_1: arms=2 legs=2 MISMATCH", rendered)
        self.assertIn("limb_count: FAIL", rendered)

    def test_cli_show_and_audit(self) -> None:
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            self.assertEqual(limbs.main(["show", "hive", "shooter"]), 0)
        data = json.loads(buf.getvalue())
        self.assertEqual((data["arms"], data["legs"]), (2, 4))

        verdict = {
            "verdict": "pass",
            "checks": [],
            "failed_checks": [],
            "frames": [{"id": "run_1", "class": "body",
                        "limbs": {"arms": 0, "legs": 6}}],
        }
        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / "verdict.json"
            out = Path(td) / "checked.json"
            src.write_text(json.dumps(verdict), encoding="utf-8")
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                code = limbs.main([
                    "audit", str(src), "hive", "runner", "--out", str(out),
                ])
            self.assertEqual(code, 0)
            self.assertIn("limb_count: PASS", buf.getvalue())
            checked = json.loads(out.read_text(encoding="utf-8"))
            self.assertTrue(checked["limb_counts"]["ok"])


class CliSmokeCase(unittest.TestCase):
    def test_anatomy_and_review_blocks_run(self) -> None:
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            self.assertEqual(limbs.main(["anatomy", "hive", "runner"]), 0)
        self.assertIn("exactly 0 arms and exactly 6 legs", buf.getvalue())

        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            self.assertEqual(
                limbs.main(["review-block", "hive", "runner"]), 0)
        self.assertIn("limb_count", buf.getvalue())

    def test_prompt_llm_cli_runs(self) -> None:
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            self.assertEqual(prompt.main(["llm", "hive", "shooter"]), 0)
        self.assertIn("exactly 2 arms and exactly 4 legs", buf.getvalue())


class RequiredFramesCase(unittest.TestCase):
    """Blocker 1: every role description carries an English id block."""

    def test_every_role_has_english_marker_and_ids(self) -> None:
        roles = sorted(p.name for p in (ROOT / review.ROLES_RELATIVE).iterdir()
                       if (p / "description.txt").is_file())
        self.assertTrue(roles, "no role descriptions found")
        for role in roles:
            with self.subTest(role=role):
                text = (ROOT / review.ROLES_RELATIVE / role / "description.txt"
                        ).read_text(encoding="utf-8")
                self.assertIn(review._FRAME_MARKER, text)
                frames = review.required_frames(role, root=ROOT)
                self.assertIn("dead", frames)
                # every id the parser returns is a real canonical id
                for fid in frames:
                    self.assertIn(fid, review.CANONICAL_FRAME_IDS + (
                        "cleaver", "mace", "pipe", "hammer_1", "hammer_2",
                        "hammer_3", "shield_1", "shield_2", "shield_3",
                        "carbine_1", "carbine_2", "carbine_3"))

    def test_description_without_marker_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            role_dir = Path(td) / review.ROLES_RELATIVE / "ghost"
            role_dir.mkdir(parents=True)
            (role_dir / "description.txt").write_text(
                "Необходимые кадры.\n\n1. Шаг 1.\n", encoding="utf-8")
            with self.assertRaises(review.ReviewError):
                review.required_frames("ghost", root=td)


class PromptOutCase(unittest.TestCase):
    """Blocker 4: prompt.py CLI --out writes prompt.txt."""

    def test_show_out_matches_stdout(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            art = Path(td) / "art.txt"
            art.write_text("pixel knight", encoding="utf-8")
            out = Path(td) / "nested" / "prompt.txt"
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                code = prompt.main(["show", "hive", "runner",
                                    "--artistic-part", str(art),
                                    "--out", str(out)])
            self.assertEqual(code, 0)
            self.assertTrue(out.is_file())
            self.assertEqual(out.read_text(encoding="utf-8"), buf.getvalue())

    def test_llm_out_matches_stdout(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "llm.txt"
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                self.assertEqual(
                    prompt.main(["llm", "hive", "shooter", "--out", str(out)]),
                    0)
            self.assertEqual(out.read_text(encoding="utf-8"), buf.getvalue())


class ReportDeterminismCase(unittest.TestCase):
    """Blockers 2 & 3: tie-break resolves to fail; report derives from it."""

    @staticmethod
    def _verdict(state: str, style: float, failed: list[str],
                 check_note: str) -> dict:
        return {
            "verdict": state,
            "style_match": style,
            "failed_checks": failed,
            "checks": [{"id": "style_match", "ok": state == "pass",
                        "note": check_note}],
            "frames": [{"id": "run_1", "class": "body",
                        "rect": [0, 0, 10, 10], "anchor": {"head": [5, 5]}}],
        }

    def _write_run(self, td: str) -> Path:
        run = Path(td) / "runs" / "hive" / "runner" / "20261226-093315"
        run.mkdir(parents=True)
        (run / "verdict.json").write_text(json.dumps(self._verdict(
            "pass", 0.78, [], "primary note")), encoding="utf-8")
        (run / review.TIEBREAK_NAME).write_text(json.dumps(self._verdict(
            "fail", 0.58, ["style_match"], "tiebreak note")), encoding="utf-8")
        return run

    def test_tiebreak_wins_and_report_matches_resolved(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            run = self._write_run(td)
            summary = review.finalize_run(run, "hive", "runner")
            self.assertEqual(summary["verdict"], "fail")
            self.assertTrue(summary["tie_break"])
            self.assertEqual(summary["source"], review.TIEBREAK_NAME)

            resolved = json.loads((run / review.RESOLVED_NAME).read_text())
            self.assertEqual(resolved["verdict"], "fail")
            self.assertEqual(resolved["style_match"], 0.58)

            report = (run / review.REPORT_NAME).read_text()
            self.assertIn(review.GENERATED_MARKER, report)
            self.assertIn("`fail`", report)
            self.assertIn("style_match **0.58**", report)
            self.assertIn("tiebreak note", report)      # tie-break checks used
            self.assertNotIn("primary note", report)     # primary discarded
            self.assertIn("| verdict.json (primary) | `pass` | 0.78 |",
                          report)

    def test_finalize_is_idempotent(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            run = self._write_run(td)
            review.finalize_run(run, "hive", "runner")
            first = (run / review.REPORT_NAME).read_text()
            review.finalize_run(run, "hive", "runner")
            second = (run / review.REPORT_NAME).read_text()
            self.assertEqual(first, second)

    def test_handwritten_report_is_preserved_once(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            run = self._write_run(td)
            (run / review.REPORT_NAME).write_text("hand written report\n",
                                                 encoding="utf-8")
            summary = review.finalize_run(run, "hive", "runner")
            self.assertEqual(summary["preserved"],
                             str(run / "report.original.md"))
            self.assertEqual((run / "report.original.md").read_text(),
                             "hand written report\n")
            # second finalize must not overwrite the preserved original
            (run / "report.original.md").write_text("edited backup\n")
            review.finalize_run(run, "hive", "runner")
            self.assertEqual((run / "report.original.md").read_text(),
                             "edited backup\n")

    def test_no_tiebreak_reports_primary(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            run = Path(td) / "runs" / "hive" / "runner" / "1"
            run.mkdir(parents=True)
            (run / "verdict.json").write_text(json.dumps(self._verdict(
                "pass", 0.9, [], "only note")), encoding="utf-8")
            summary = review.finalize_run(run, "hive", "runner")
            self.assertEqual(summary["verdict"], "pass")
            self.assertFalse(summary["tie_break"])
            report = (run / review.REPORT_NAME).read_text()
            self.assertIn("`pass`", report)
            self.assertNotIn("## Tie-break", report)


class AnchorCutSizeCase(unittest.TestCase):
    """Blocker 5: the anchor check uses the trimmed cut size, not the rect."""

    def _cut(self, td: str, frame_rect: list[int],
             anchor: dict) -> Path:
        run = Path(td) / "runs" / "hive" / "runner" / "20990101-000000"
        run.mkdir(parents=True)
        arr = np.full((100, 200, 4), 255, np.uint8)
        arr[30:70, 80:120] = [0, 0, 0, 255]   # 40x40 ink block
        Image.fromarray(arr, "RGBA").save(run / "sheet.png")
        verdict = {"verdict": "pass", "style_match": 0.9, "frames": [
            {"id": "body", "class": "body", "rect": frame_rect,
             "anchor": anchor}]}
        (run / "verdict.json").write_text(json.dumps(verdict),
                                         encoding="utf-8")
        out = Path(td) / "cut"
        cut.cut_run(run, out, race="hive", role="runner")
        return out

    def _rows(self, out: Path) -> list[list[str]]:
        import csv
        with (out / "report.csv").open(encoding="utf-8") as fh:
            rows = list(csv.reader(fh))
        header, body = rows[0], rows[1:]
        # columns: stage, object, check, value, verdict, note
        return [row for row in body if "anchor" in row[header.index("check")]]

    def test_anchor_in_trimmed_border_fails_against_cut_size(self) -> None:
        # rect is 80x80 (sheet [60,10,140,90]) but the ink trims to a 40x40
        # part, so trim offset is (20,20) and the cut part covers part-local
        # [0..40).  Anchor sheet [130,80] is inside the rect and maps to
        # part-local (50,50): it would PASS an 80x80 rect check but lies
        # outside the real 40x40 cut part, so the check must FAIL.
        with tempfile.TemporaryDirectory() as td:
            out = self._cut(td, [60, 10, 140, 90], {"head": [130, 80]})
            rows = self._rows(out)
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0][4].strip(), "FAIL")
            self.assertIn("part=40x40", rows[0][3])

    def test_anchor_inside_cut_part_passes(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            out = self._cut(td, [60, 10, 140, 90], {"head": [100, 50]})
            rows = self._rows(out)
            self.assertEqual(rows[0][4].strip(), "PASS")
            self.assertIn("part=40x40", rows[0][3])


if __name__ == "__main__":
    unittest.main()
