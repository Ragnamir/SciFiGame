#!/usr/bin/env python3
"""Vision reviewer input and verdict audit for the vision-first sprite pipeline.

R3 layer of the pipeline.  Two deterministic jobs, no LLM calls:

* ``review_prompt`` — compose the reviewer instruction: the shared invariant
  block, the race/role descriptions, the forbidden frame rules, the expected
  frame list and the limb-count ``review_block`` from ``limbs.py``;
* ``audit_verdict`` — validate a vision ``verdict.json`` against the pipeline
  contract: every required frame id is present, every failed check is listed,
  every frame carries a cut rect and the anchors the flow requires, and the
  limb counts match ``limb_counts.toml``.

On ``pass`` the verdict must be complete (frames + rects + anchors + limb
counts); on ``fail`` the failed checks must be listed and ``verdict`` is
forced to ``fail``.  A verdict that fails the audit is never cut.

    python3 asset_pipeline/review.py prompt hive shooter
    python3 asset_pipeline/review.py audit verdict.json hive shooter \\
        --out verdict.checked.json
"""

from __future__ import annotations

import argparse
import copy
import json
import re
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

try:
    from asset_pipeline import limbs, prompt
except ModuleNotFoundError:  # direct script execution
    import limbs
    import prompt

ROOT = Path(__file__).resolve().parents[1]
ROLES_RELATIVE = Path("refs") / "style origins" / "roles"
REQUIRED_ANCHORS = {
    "body": ("head",),
    "corpse": ("head",),
    "head": (),
    "item": ("grip",),
}
ALLOWED_CLASSES = ("body", "corpse", "head", "item")


class ReviewError(ValueError):
    """Raised when a verdict or a reviewer input cannot be validated."""


# ---------------------------------------------------------------------------
# reviewer prompt
# ---------------------------------------------------------------------------

CANONICAL_FRAME_IDS = (
    "run_1", "run_2", "idle", "attack", "attack_lunge", "attack_slam",
    "attack_dive", "fly_1", "fly_2", "dead", "head_1", "head_2", "head_3",
)
_FRAME_ID_SET = frozenset(CANONICAL_FRAME_IDS)
_TOKEN_RE = re.compile(r"[A-Za-z][A-Za-z0-9_]*")
_FRAME_MARKER = "Required frames (canonical ids):"


def _frame_block(text: str, path: Path) -> tuple[str, int]:
    """Return the paragraph that follows the canonical-id marker."""
    start = text.find(_FRAME_MARKER)
    if start == -1:
        raise ReviewError(f"role description has no '{_FRAME_MARKER}' block: {path}")
    rest_start = start + len(_FRAME_MARKER)
    lines: list[str] = []
    for line in text[rest_start:].splitlines():
        if not line.strip():
            if lines:
                break
            continue
        lines.append(line)
    return "\n".join(lines), rest_start


def _item_ids(text: str, from_index: int) -> list[str]:
    """Ids declared on the ``Items:`` line after the frame block."""
    ids: list[str] = []
    for line in text[from_index:].splitlines():
        stripped = line.strip()
        if stripped.lower().startswith("items:"):
            payload = stripped.split(":", 1)[1]
            for token in re.split(r"[\s,]+", payload):
                token = token.strip("`.;:*")
                if token and token.lower() != "items" and token not in ids:
                    ids.append(token)
            break
    return ids


def required_frames(role: str, *, root: Path | str = ROOT) -> list[str]:
    """Extract canonical frame ids from the role description.

    The role description declares its frame list explicitly under
    "Required frames (canonical ids)".  Ids are recognised as whole tokens
    against :data:`CANONICAL_FRAME_IDS` in the order the description lists them,
    so ``attack`` never matches inside ``attack_lunge``.  An optional
    ``Items:`` line after the frame list adds the item ids (those need not end in
    ``_1.._3``: ``cleaver``/``mace``/``pipe`` are valid).  A role description
    without the block is an error so the reviewer can never be given an empty
    frame list.
    """
    path = Path(root) / ROLES_RELATIVE / role / "description.txt"
    if not path.is_file():
        raise ReviewError(f"role description not found for '{role}': {path}")
    text = path.read_text(encoding="utf-8")
    block, marker_end = _frame_block(text, path)
    ids: list[str] = []
    for token in _TOKEN_RE.findall(block):
        if token in _FRAME_ID_SET and token not in ids:
            ids.append(token)
    for token in _item_ids(text, marker_end):
        if token not in ids:
            ids.append(token)
    if not ids:
        raise ReviewError(f"role description frame block lists no ids: {path}")
    return ids


def review_prompt(race: str, role: str, *, root: Path | str = ROOT,
                  config_path: Path | str | None = None,
                  shared_prompt_path: Path | str | None = None) -> str:
    """Compose the full reviewer instruction for one (race, role) run."""
    shared = prompt.load_shared_prompt(shared_prompt_path, root=root)
    race_text = prompt._read_race_description(race, Path(root))
    role_text = prompt._read_role_description(role, Path(root))
    counts = limbs.resolve_limbs(race, role, config_path=config_path,
                                 root=root)
    frames = ", ".join(required_frames(role, root=root))
    return "\n\n".join([
        shared,
        f"Race description — {race}\n\n{race_text}",
        f"Role description — {role}\n\n{role_text}",
        "Review this sheet against the race style origin and the contract.",
        "Return a strict JSON object with: verdict (pass|fail), style_match "
        "(0..1), checks (list of {id, ok, note}), failed_checks (list of "
        "ids), frames (list of {id, class, rect, anchor}).",
        f"Required frame ids (exactly these, no more and no fewer): {frames}.",
        "For every frame return rect = [x0, y0, x1, y1] and anchor: "
        "body/corpse -> head; item -> grip (carbine also muzzle); head -> "
        "no anchor. "
        "A passed verdict must be complete: every required id, every rect, "
        "every anchor, plus per-frame limb counts.",
        limbs.review_block(counts),
    ]) + "\n"


# ---------------------------------------------------------------------------
# verdict audit
# ---------------------------------------------------------------------------

def _frame_class(frame: Mapping[str, Any]) -> str:
    cls = str(frame.get("class") or "body").strip().lower()
    return cls if cls else "body"


def _anchor_keys(frame: Mapping[str, Any]) -> dict[str, Any]:
    anchor = frame.get("anchor")
    if anchor is None:
        return {}
    if not isinstance(anchor, Mapping):
        raise ReviewError(
            f"frame {frame.get('id')!r} anchor is not an object: {anchor!r}")
    return dict(anchor)


def audit_verdict(verdict: Mapping[str, Any], race: str, role: str, *,
                  root: Path | str = ROOT,
                  config_path: Path | str | None = None) -> dict[str, Any]:
    """Validate a vision verdict against the pipeline contract.

    Returns ``{ok, verdict, errors, warnings, limb_counts}``.  The original
    verdict is not modified; use :func:`apply_review_audit` for the enriched
    copy that may be written to disk.
    """
    if not isinstance(verdict, Mapping):
        raise ReviewError("verdict must be a JSON object")
    counts = limbs.resolve_limbs(race, role, config_path=config_path, root=root)
    required = required_frames(role, root=root)
    errors: list[str] = []
    warnings: list[str] = []

    state = verdict.get("verdict")
    if state not in ("pass", "fail"):
        errors.append(f"verdict must be 'pass' or 'fail', got {state!r}")
    checks = verdict.get("checks")
    if checks is not None and not isinstance(checks, list):
        errors.append("checks must be a list")
    failed_checks = verdict.get("failed_checks")
    if failed_checks is not None and not isinstance(failed_checks, list):
        errors.append("failed_checks must be a list")

    frames = verdict.get("frames")
    if not isinstance(frames, list):
        errors.append("frames must be a list")
        frames = []

    seen: dict[str, Mapping[str, Any]] = {}
    for i, frame in enumerate(frames):
        if not isinstance(frame, Mapping):
            errors.append(f"frames[{i}] is not an object")
            continue
        fid = frame.get("id")
        if not isinstance(fid, str) or not fid:
            errors.append(f"frames[{i}] has no id")
            continue
        if fid in seen:
            errors.append(f"duplicate frame id: {fid}")
        seen[fid] = frame

    if state == "pass":
        missing = [fid for fid in required if fid not in seen]
        extra = [fid for fid in seen if fid not in required]
        if missing:
            errors.append("missing required frames: " + ", ".join(missing))
        if extra:
            errors.append("unexpected frames: " + ", ".join(extra))
        for fid, frame in seen.items():
            cls = _frame_class(frame)
            if cls not in ALLOWED_CLASSES:
                errors.append(f"frame {fid!r} has unknown class {cls!r}")
            rect = frame.get("rect")
            if (not isinstance(rect, (list, tuple)) or len(rect) != 4
                    or not all(isinstance(v, (int, float)) and not isinstance(v, bool)
                               for v in rect)):
                errors.append(f"frame {fid!r} has no valid rect: {rect!r}")
            try:
                anchor = _anchor_keys(frame)
            except ReviewError as exc:
                errors.append(str(exc))
                anchor = {}
            need = REQUIRED_ANCHORS.get(cls, ())
            if cls == "item" and fid.startswith("carbine"):
                need = ("grip", "muzzle")
            for key in need:
                if key not in anchor:
                    errors.append(f"frame {fid!r} is missing anchor {key!r}")
            for key, value in anchor.items():
                if (not isinstance(value, (list, tuple)) or len(value) != 2
                        or not all(isinstance(v, (int, float))
                                   and not isinstance(v, bool) for v in value)):
                    errors.append(
                        f"frame {fid!r} anchor {key!r} is not a coordinate "
                        f"pair: {value!r}")
    elif state == "fail":
        if not failed_checks:
            errors.append("fail verdict has no failed_checks")
        checked = {c.get("id") for c in (checks or [])
                   if isinstance(c, Mapping) and c.get("ok") is False}
        if checked:
            for fid in sorted(checked):
                if fid not in failed_checks:
                    errors.append(
                        f"check {fid!r} is not ok but missing from "
                        "failed_checks")

    limb_audit = limbs.audit_verdict(verdict, counts)
    if state == "pass" and not limb_audit["ok"]:
        errors.append("limb count audit failed: " + limbs.audit_note(limb_audit))
    if state == "fail" and not limb_audit["ok"] and "limb_count" not in (failed_checks or []):
        warnings.append("limb count audit failed but limb_count is not in failed_checks")

    return {
        "ok": not errors,
        "verdict": state,
        "errors": errors,
        "warnings": warnings,
        "limb_counts": limb_audit,
    }


def apply_review_audit(verdict: Mapping[str, Any], race: str, role: str, *,
                       root: Path | str = ROOT,
                       config_path: Path | str | None = None) -> dict[str, Any]:
    """Return an enriched copy of the verdict with the review result recorded."""
    out = limbs.apply_limb_audit(verdict, limbs.resolve_limbs(
        race, role, config_path=config_path, root=root))
    result = audit_verdict(verdict, race, role, root=root,
                           config_path=config_path)
    out["review"] = {
        "ok": result["ok"],
        "errors": list(result["errors"]),
        "warnings": list(result["warnings"]),
    }
    if not result["ok"]:
        out["verdict"] = "fail"
        failed = out.get("failed_checks")
        if not isinstance(failed, list):
            failed = []
            out["failed_checks"] = failed
        for name in ("review_schema",):
            if name not in failed:
                failed.append(name)
    return out


# ---------------------------------------------------------------------------
# verdict resolution (primary vs tie-break) and report rendering
# ---------------------------------------------------------------------------

TIEBREAK_NAME = "verdict_tiebreak.json"
RESOLVED_NAME = "verdict.resolved.json"
REPORT_NAME = "report.md"
GENERATED_MARKER = "<!-- generated by review.py finalize; do not edit by hand -->"


def resolve_verdict(primary: Mapping[str, Any],
                    tiebreak: Mapping[str, Any] | None = None, *,
                    tiebreak_name: str = TIEBREAK_NAME) -> dict[str, Any]:
    """Return the authoritative verdict for a run.

    A run may carry a tie-break verdict written when the primary review was
    ambiguous.  The tie-break verdict, **when present, is authoritative**: the
    resolved verdict copies it and records the primary outcome (verdict,
    style_match, failed_checks) under ``resolved.primary`` so the report can
    explain the decision.  Without a tie-break the primary verdict is returned
    with ``resolved.tie_break = False``.
    """
    if not isinstance(primary, Mapping):
        raise ReviewError("verdict must be a JSON object")
    summary = {
        "verdict": primary.get("verdict"),
        "style_match": primary.get("style_match"),
        "failed_checks": list(primary.get("failed_checks") or []),
    }
    if tiebreak is None:
        out = copy.deepcopy(dict(primary))
        out["resolved"] = {
            "source": "verdict.json",
            "tie_break": False,
            "verdict": primary.get("verdict"),
            "primary": summary,
        }
        return out
    if not isinstance(tiebreak, Mapping):
        raise ReviewError("tie-break verdict must be a JSON object")
    out = copy.deepcopy(dict(tiebreak))
    out["resolved"] = {
        "source": tiebreak_name,
        "tie_break": True,
        "verdict": tiebreak.get("verdict"),
        "rule": "tie-break verdict is authoritative",
        "primary": summary,
        "tiebreak": {
            "verdict": tiebreak.get("verdict"),
            "style_match": tiebreak.get("style_match"),
            "failed_checks": list(tiebreak.get("failed_checks") or []),
        },
    }
    return out


def _fmt_number(value: Any) -> str:
    if isinstance(value, float):
        return f"{value:.2f}"
    return str(value)


def render_report(verdict: Mapping[str, Any], race: str, role: str, *,
                  run_name: str | None = None,
                  root: Path | str = ROOT) -> str:
    """Render ``report.md`` from a (resolved) verdict, deterministically.

    The report is derived only from the verdict so it can never drift from the
    decision it documents.  It records the resolved verdict and style_match, the
    tie-break history when one was applied, the per-check table, the frames with
    their rects and anchors, the limb-count block, and any review-audit errors.
    """
    if not isinstance(verdict, Mapping):
        raise ReviewError("verdict must be a JSON object")
    resolved = verdict.get("resolved") or {}
    state = verdict.get("verdict")
    title_run = f" — run {run_name}" if run_name else ""
    lines: list[str] = [GENERATED_MARKER, "",
                        f"# {race.capitalize()} {role}{title_run}", ""]

    lines.append("## Verdict")
    if state not in ("pass", "fail"):
        lines.append(f"`{state}` — not a valid verdict (expected pass|fail).")
    else:
        sm = verdict.get("style_match")
        sm_txt = f"style_match **{_fmt_number(sm)}**" if sm is not None else "no style_match reported"
        failed = verdict.get("failed_checks") or []
        if state == "pass":
            lines.append(f"`pass` — {sm_txt}. No failed checks.")
        else:
            names = ", ".join(f"**{n}**" for n in failed) if failed else "(none listed)"
            lines.append(f"`fail` — {sm_txt}. Failed: {names}.")
    lines.append("")

    if resolved.get("tie_break"):
        primary = resolved.get("primary") or {}
        tie = resolved.get("tiebreak") or {}
        lines.append("## Tie-break")
        lines.append(
            "The primary verdict was ambiguous, so a tie-break review was "
            "recorded. The tie-break verdict is authoritative.")
        lines.append("")
        lines.append("| source | verdict | style_match | failed checks |")
        lines.append("|---|---|---|---|")
        lines.append(
            f"| verdict.json (primary) | `{primary.get('verdict')}` | "
            f"{_fmt_number(primary.get('style_match'))} | "
            f"{', '.join(primary.get('failed_checks') or []) or '—'} |")
        lines.append(
            f"| {resolved.get('source', TIEBREAK_NAME)} (tie-break) | "
            f"`{tie.get('verdict')}` | {_fmt_number(tie.get('style_match'))} | "
            f"{', '.join(tie.get('failed_checks') or []) or '—'} |")
        lines.append("")
        lines.append(
            f"Resolved verdict: `{state}` from the tie-break. "
            "The pair is marked failed and is regenerated; no cut assets are "
            "produced.")
        lines.append("")

    checks = verdict.get("checks")
    if isinstance(checks, list) and checks:
        lines.append("## Checks")
        lines.append("")
        lines.append("| check | result | note |")
        lines.append("|---|---|---|")
        for check in checks:
            if not isinstance(check, Mapping):
                continue
            ok = check.get("ok")
            result = "pass" if ok is True else "FAIL" if ok is False else "?"
            note = str(check.get("note") or "").replace("\n", " ").strip()
            note = note.replace("|", "\\|")
            lines.append(f"| {check.get('id')} | {result} | {note} |")
        lines.append("")

    frames = verdict.get("frames")
    if isinstance(frames, list) and frames:
        lines.append("## Frames")
        lines.append("")
        lines.append("| id | class | rect | anchors |")
        lines.append("|---|---|---|---|")
        for frame in frames:
            if not isinstance(frame, Mapping):
                continue
            rect = frame.get("rect")
            rect_txt = f"[{', '.join(str(v) for v in rect)}]" if isinstance(rect, (list, tuple)) else "—"
            anchor = frame.get("anchor") or {}
            anchor_txt = ", ".join(
                f"{k}: [{', '.join(str(v) for v in val)}]"
                for k, val in anchor.items()
                if isinstance(val, (list, tuple))) or "—"
            lines.append(
                f"| {frame.get('id')} | {frame.get('class') or 'body'} | "
                f"{rect_txt} | {anchor_txt} |")
        lines.append("")

    limb = verdict.get("limb_counts")
    if isinstance(limb, Mapping):
        lines.append("## Limb counts")
        lines.append("")
        expected = limb.get("expected") or {}
        lines.append(
            f"expected: arms={expected.get('arms')} legs={expected.get('legs')} — "
            f"limb_count: {'PASS' if limb.get('ok') else 'FAIL'}")
        per_frame = limb.get("frames") or {}
        for fid, found in per_frame.items():
            if isinstance(found, Mapping):
                mark = "" if (
                    found.get("arms") == expected.get("arms")
                    and found.get("legs") == expected.get("legs")) else " MISMATCH"
                lines.append(
                    f"- {fid}: arms={found.get('arms')} "
                    f"legs={found.get('legs')}{mark}")
        lines.append("")

    review = verdict.get("review")
    if isinstance(review, Mapping) and not review.get("ok", True):
        lines.append("## Review audit")
        lines.append("")
        lines.append("The verdict failed the deterministic review audit and was "
                     "forced to `fail`:")
        for err in review.get("errors") or []:
            lines.append(f"- {err}")
        lines.append("")

    lines.append("## Next step")
    if state == "pass":
        lines.append("Cut the sheet deterministically with `cut.py`.")
    else:
        lines.append(
            "No cut assets are produced. Regenerate this (race, role) pair with "
            "the failed checks in mind; the pipeline does not retry on its own.")
    lines.append("")
    return "\n".join(lines)


def _read_json(path: Path) -> Mapping[str, Any] | None:
    if not path.is_file():
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ReviewError(f"{path} is not valid JSON: {exc}") from exc
    if not isinstance(payload, Mapping):
        raise ReviewError(f"{path} must contain a JSON object")
    return payload


def resolve_run(run_dir: Path | str, *, verdict_name: str = "verdict.json",
                tiebreak_name: str = TIEBREAK_NAME) -> dict[str, Any]:
    """Load and resolve the verdict(s) in a run directory."""
    run_dir = Path(run_dir)
    primary = _read_json(run_dir / verdict_name)
    if primary is None:
        raise ReviewError(f"verdict not found: {run_dir / verdict_name}")
    tiebreak = _read_json(run_dir / tiebreak_name)
    return resolve_verdict(primary, tiebreak, tiebreak_name=tiebreak_name)


def finalize_run(run_dir: Path | str, race: str, role: str, *,
                 verdict_name: str = "verdict.json",
                 tiebreak_name: str = TIEBREAK_NAME,
                 resolved_name: str = RESOLVED_NAME,
                 report_name: str = REPORT_NAME,
                 write_report: bool = True) -> dict[str, Any]:
    """Resolve a run's verdicts and write ``verdict.resolved.json`` (+ report).

    The resolved verdict is the single authoritative artifact: it is what the
    report is rendered from and what ``cut.py`` reads, so the decision, the
    report and the cut can never disagree.  When a tie-break verdict exists it
    wins; the primary outcome stays recorded under ``resolved.primary``.
    """
    run_dir = Path(run_dir)
    resolved = resolve_run(run_dir, verdict_name=verdict_name,
                           tiebreak_name=tiebreak_name)
    resolved_path = run_dir / resolved_name
    resolved_path.write_text(
        json.dumps(resolved, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8")
    summary: dict[str, Any] = {
        "run": str(run_dir),
        "verdict": resolved.get("verdict"),
        "style_match": resolved.get("style_match"),
        "tie_break": resolved["resolved"]["tie_break"],
        "source": resolved["resolved"]["source"],
        "resolved": str(resolved_path),
        "report": None,
        "preserved": None,
    }
    if write_report:
        text = render_report(resolved, race, role, run_name=run_dir.name)
        report_path = run_dir / report_name
        # Never clobber a hand-written report: keep it as report.original.md
        # the first time finalize replaces it with the derived report.
        if report_path.is_file():
            existing = report_path.read_text(encoding="utf-8")
            if GENERATED_MARKER not in existing and \
                    not (run_dir / "report.original.md").exists():
                backup = run_dir / "report.original.md"
                backup.write_text(existing, encoding="utf-8")
                summary["preserved"] = str(backup)
        report_path.write_text(text, encoding="utf-8")
        summary["report"] = str(report_path)
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)

    show = sub.add_parser("prompt", help="print the vision reviewer instruction")
    show.add_argument("race")
    show.add_argument("role")
    show.add_argument("--config", default=None)
    show.add_argument("--shared-prompt", default=None)
    show.add_argument("--out", default=None,
                      help="write the reviewer prompt to this file")

    audit = sub.add_parser("audit", help="validate a verdict.json")
    audit.add_argument("verdict")
    audit.add_argument("race")
    audit.add_argument("role")
    audit.add_argument("--config", default=None)
    audit.add_argument("--out", default=None,
                       help="write the enriched verdict JSON here")

    report = sub.add_parser(
        "report", help="render report.md from a resolved verdict")
    report.add_argument("run_dir",
                        help="run directory holding verdict.json and any "
                             "verdict_tiebreak.json")
    report.add_argument("race")
    report.add_argument("role")
    report.add_argument("--verdict", default="verdict.json")
    report.add_argument("--tiebreak", default=TIEBREAK_NAME)
    report.add_argument("--out", default=None,
                        help="write report.md here (default: <run_dir>/report.md)")

    final = sub.add_parser(
        "finalize",
        help="resolve primary/tie-break verdicts, write "
             "verdict.resolved.json and report.md")
    final.add_argument("run_dir")
    final.add_argument("race")
    final.add_argument("role")
    final.add_argument("--verdict", default="verdict.json")
    final.add_argument("--tiebreak", default=TIEBREAK_NAME)
    final.add_argument("--resolved-name", default=RESOLVED_NAME)
    final.add_argument("--report-name", default=REPORT_NAME)
    final.add_argument("--no-report", action="store_true",
                       help="write only verdict.resolved.json")

    args = parser.parse_args(argv)
    try:
        if args.command == "prompt":
            text = review_prompt(args.race, args.role,
                                 config_path=args.config,
                                 shared_prompt_path=args.shared_prompt)
            if args.out:
                Path(args.out).write_text(text, encoding="utf-8")
            print(text, end="")
        elif args.command == "report":
            run_dir = Path(args.run_dir)
            resolved = resolve_run(run_dir, verdict_name=args.verdict,
                                   tiebreak_name=args.tiebreak)
            text = render_report(resolved, args.race, args.role,
                                 run_name=run_dir.name)
            out = Path(args.out) if args.out else run_dir / "report.md"
            out.write_text(text, encoding="utf-8")
            print(json.dumps({
                "verdict": resolved.get("verdict"),
                "style_match": resolved.get("style_match"),
                "tie_break": resolved["resolved"]["tie_break"],
                "report": str(out),
            }, indent=2, ensure_ascii=False))
            return 0
        elif args.command == "finalize":
            summary = finalize_run(
                Path(args.run_dir), args.race, args.role,
                verdict_name=args.verdict, tiebreak_name=args.tiebreak,
                resolved_name=args.resolved_name,
                report_name=args.report_name,
                write_report=not args.no_report)
            print(json.dumps(summary, indent=2, ensure_ascii=False))
            return 0
        else:
            payload = json.loads(Path(args.verdict).read_text(encoding="utf-8"))
            result = audit_verdict(payload, args.race, args.role,
                                   config_path=args.config)
            enriched = apply_review_audit(payload, args.race, args.role,
                                          config_path=args.config)
            if args.out:
                Path(args.out).write_text(
                    json.dumps(enriched, indent=2, ensure_ascii=False) + "\n",
                    encoding="utf-8")
            print(json.dumps({
                "ok": result["ok"],
                "verdict": enriched.get("verdict"),
                "errors": result["errors"],
                "warnings": result["warnings"],
                "limb_count": result["limb_counts"]["ok"],
            }, indent=2, ensure_ascii=False))
            return 0 if result["ok"] else 1
    except (limbs.LimbConfigError, prompt.PromptCompositionError,
            ReviewError, OSError, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
