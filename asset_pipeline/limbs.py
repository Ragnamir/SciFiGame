#!/usr/bin/env python3
"""Limb-count contract for the vision-first sprite pipeline.

The editable source of truth is ``refs/style origins/limb_counts.toml``.
Counts are resolved field by field in this order:

    [default] -> [<race>] -> [<race>.<role>]

Only living body frames are checked.  The ``dead`` frame, separate head and
item assets, hands gripping an item, and non-arm/non-leg appendages (wings,
tails, tentacles, jetpacks, ...) are excluded.  A mismatch is a FAIL for every
race.

The module also formats the deterministic Anatomy lock block for the image
prompt, the limb-count instruction for the vision reviewer, and audits a
vision ``verdict.json`` by adding ``limb_counts`` output and a ``limb_count``
check.

    python3 asset_pipeline/limbs.py show hive runner
    python3 asset_pipeline/limbs.py anatomy hive runner
    python3 asset_pipeline/limbs.py review-block hive runner
    python3 asset_pipeline/limbs.py audit verdict.json hive runner --out verdict.checked.json
"""

from __future__ import annotations

import argparse
import copy
import json
import sys
import tomllib
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
CONFIG_RELATIVE = Path("refs") / "style origins" / "limb_counts.toml"
RACES_RELATIVE = Path("refs") / "style origins" / "races"
ROLES_RELATIVE = Path("refs") / "style origins" / "roles"
LIMB_FIELDS = ("arms", "legs")


class LimbConfigError(ValueError):
    """Raised when the limb-count file or a lookup is invalid."""


@dataclass(frozen=True)
class LimbCount:
    """Resolved arm/leg counts for one (race, role) pair."""

    race: str
    role: str
    arms: int
    legs: int

    def as_dict(self) -> dict[str, int]:
        return {"arms": self.arms, "legs": self.legs}


def limb_phrase(count: int, noun: str) -> str:
    """Return a grammatically correct English count phrase."""
    return f"{count} {noun}" if count == 1 else f"{count} {noun}s"


def _validate_count(value: Any, where: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise LimbConfigError(f"{where}: expected a non-negative integer, got {value!r}")
    if value < 0:
        raise LimbConfigError(f"{where}: expected a non-negative integer, got {value!r}")
    return value


def _known_names(root: Path) -> tuple[set[str], set[str]]:
    races_dir = root / RACES_RELATIVE
    roles_dir = root / ROLES_RELATIVE
    if not races_dir.is_dir():
        raise LimbConfigError(f"race descriptions directory not found: {races_dir}")
    if not roles_dir.is_dir():
        raise LimbConfigError(f"role descriptions directory not found: {roles_dir}")
    races = {p.name for p in races_dir.iterdir()
             if p.is_dir() and not p.name.startswith(".")}
    roles = {p.name for p in roles_dir.iterdir()
             if p.is_dir() and not p.name.startswith(".")}
    return races, roles


def _resolve_config_path(config_path: Path | str | None, root: Path) -> Path:
    if config_path is None:
        return root / CONFIG_RELATIVE
    path = Path(config_path)
    return path if path.is_absolute() else root / path


def _parse_default(table: Any, source: Path) -> dict[str, int]:
    if not isinstance(table, Mapping):
        raise LimbConfigError(f"{source}: [default] must be a table")
    unknown = set(table) - set(LIMB_FIELDS)
    if unknown:
        raise LimbConfigError(
            f"{source}: [default]: unknown key(s): {', '.join(sorted(unknown))}")
    values: dict[str, int] = {}
    for field in LIMB_FIELDS:
        if field not in table:
            raise LimbConfigError(f"{source}: [default] is missing '{field}'")
        values[field] = _validate_count(table[field], f"{source}: [default].{field}")
    return values


def _parse_role(table: Any, source: Path, race: str, role: str) -> dict[str, int]:
    if not isinstance(table, Mapping):
        raise LimbConfigError(f"{source}: [{race}.{role}] must be a table")
    unknown = set(table) - set(LIMB_FIELDS)
    if unknown:
        raise LimbConfigError(
            f"{source}: [{race}.{role}]: unknown key(s): "
            f"{', '.join(sorted(unknown))}")
    return {
        field: _validate_count(table[field], f"{source}: [{race}.{role}].{field}")
        for field in LIMB_FIELDS if field in table
    }


def _normalize_config(raw: Mapping[str, Any], known_races: set[str],
                      known_roles: set[str], source: Path) -> dict[str, Any]:
    unknown_top = set(raw) - {"default"} - known_races
    if unknown_top:
        raise LimbConfigError(
            f"{source}: unknown top-level section(s): "
            f"{', '.join(sorted(unknown_top))}. Known races: "
            f"{', '.join(sorted(known_races))}")
    if "default" not in raw:
        raise LimbConfigError(f"{source}: missing [default] section")
    default = _parse_default(raw["default"], source)
    races: dict[str, dict[str, Any]] = {}
    for race in sorted(set(raw) - {"default"}):
        entry = raw[race]
        if not isinstance(entry, Mapping):
            raise LimbConfigError(f"{source}: [{race}] must be a table")
        race_values: dict[str, int] = {}
        roles: dict[str, dict[str, int]] = {}
        for key, value in entry.items():
            if key in LIMB_FIELDS:
                race_values[key] = _validate_count(value, f"{source}: [{race}].{key}")
            elif isinstance(value, Mapping):
                if key not in known_roles:
                    raise LimbConfigError(
                        f"{source}: unknown role '{key}' under [{race}]. "
                        f"Known roles: {', '.join(sorted(known_roles))}")
                roles[key] = _parse_role(value, source, race, key)
            else:
                raise LimbConfigError(
                    f"{source}: [{race}]: unknown key '{key}'. Allowed: "
                    f"{', '.join(LIMB_FIELDS)} or a role table")
        races[race] = {"values": race_values, "roles": roles}
    return {"default": default, "races": races}


def load_config(config_path: Path | str | None = None, *,
                root: Path | str = ROOT) -> dict[str, Any]:
    """Load and validate ``limb_counts.toml``; return a normalized mapping."""
    root = Path(root)
    path = _resolve_config_path(config_path, root)
    if not path.is_file():
        raise LimbConfigError(f"limb counts file not found: {path}")
    try:
        with path.open("rb") as fh:
            raw = tomllib.load(fh)
    except tomllib.TOMLDecodeError as exc:
        raise LimbConfigError(f"{path}: invalid TOML: {exc}") from exc
    known_races, known_roles = _known_names(root)
    return _normalize_config(raw, known_races, known_roles, path)


def resolve_limbs(race: str, role: str, *, config_path: Path | str | None = None,
                  root: Path | str = ROOT) -> LimbCount:
    """Resolve arms/legs for one (race, role) with default -> race -> role merge."""
    root = Path(root)
    known_races, known_roles = _known_names(root)
    if race not in known_races:
        raise LimbConfigError(
            f"unknown race '{race}'. Known races: {', '.join(sorted(known_races))}")
    if role not in known_roles:
        raise LimbConfigError(
            f"unknown role '{role}'. Known roles: {', '.join(sorted(known_roles))}")
    config = load_config(config_path, root=root)
    values = dict(config["default"])
    race_entry = config["races"].get(race)
    if race_entry:
        values.update(race_entry["values"])
        values.update(race_entry["roles"].get(role, {}))
    return LimbCount(race=race, role=role, arms=values["arms"], legs=values["legs"])


def anatomy_block(counts: LimbCount) -> str:
    """Deterministic Anatomy lock block appended to every image prompt."""
    arms = limb_phrase(counts.arms, "arm")
    legs = limb_phrase(counts.legs, "leg")
    lines = [
        "Anatomy lock — limb counts (authoritative):",
        f"- Every living body frame shows exactly {arms} and exactly {legs}.",
        "- Arm and leg counts and structure must be identical in every living body frame.",
        "- Do not add, remove, merge or duplicate limbs.",
    ]
    if counts.arms == 0:
        lines.append(
            "- Arms = 0: draw no arms and no hands in any living body frame; "
            "a hand gripping a separate item asset does not count.")
    else:
        lines.append(
            f"- Arms = {counts.arms}: draw exactly {arms} in every living body frame.")
    lines.extend([
        "- The dead corpse frame is excluded from the limb-count check; draw "
        "its limbs curled and splayed as a corpse.",
        "- Separate head assets and item assets do not count; hands gripping "
        "an item do not count; wings, tails, tentacles, jetpacks and similar "
        "appendages are not arms or legs.",
        "- If any other prompt text gives a different limb count, this anatomy lock wins.",
    ])
    return "\n".join(lines)


def review_block(counts: LimbCount) -> str:
    """Instruction block for the vision reviewer that forces limb counting."""
    arms = limb_phrase(counts.arms, "arm")
    legs = limb_phrase(counts.legs, "leg")
    return "\n".join([
        "Limb-count check (living body frames only):",
        f"- Expected anatomy for {counts.race}/{counts.role}: exactly {arms} "
        f"and exactly {legs}.",
        "- Count arms and legs on every frame whose class is `body` and whose "
        "id is not `dead`. Exclude the `dead` frame, separate head assets and "
        "item assets; hands gripping an item do not count; wings, tails, "
        "tentacles, jetpacks and similar appendages are not arms or legs.",
        "- In verdict.json, add `\"limbs\": {\"arms\": <n>, \"legs\": <n>}` to "
        "every counted frame object.",
        "- Add the check `{\"id\": \"limb_count\", \"ok\": <bool>, \"note\": "
        "\"...\"}`; ok is true only when every counted frame matches the "
        "expected counts exactly.",
        "- Any limb-count mismatch or missing count is a FAIL for every race; "
        "put `limb_count` in failed_checks.",
    ])


def counted_body_frames(verdict: Mapping[str, Any]) -> list[Mapping[str, Any]]:
    """Living body frames whose limbs are checked; excludes dead/head/item."""
    frames = verdict.get("frames") or []
    if not isinstance(frames, list):
        return []
    out: list[Mapping[str, Any]] = []
    for frame in frames:
        if not isinstance(frame, Mapping):
            continue
        fid = str(frame.get("id", ""))
        if fid == "dead":
            continue
        if str(frame.get("class", "")).strip().lower() != "body":
            continue
        out.append(frame)
    return out


def _parse_reported_counts(payload: Any) -> tuple[dict[str, int] | None, str | None]:
    if not isinstance(payload, Mapping):
        return None, "not an object"
    out: dict[str, int] = {}
    for field in LIMB_FIELDS:
        if field not in payload:
            return None, f"missing {field}"
        value = payload[field]
        if isinstance(value, bool) or not isinstance(value, int):
            return None, f"{field} is not an integer"
        if value < 0:
            return None, f"{field} is negative"
        out[field] = value
    return out, None


def _reported_for_frame(verdict: Mapping[str, Any],
                        frame: Mapping[str, Any]) -> Any:
    payload = frame.get("limbs")
    if payload is None:
        payload = frame.get("limb_counts")
    if payload is None:
        top = verdict.get("limb_counts")
        if isinstance(top, Mapping):
            top_frames = top.get("frames")
            if isinstance(top_frames, Mapping):
                payload = top_frames.get(str(frame.get("id", "")))
    return payload


def audit_verdict(verdict: Mapping[str, Any], counts: LimbCount) -> dict[str, Any]:
    """Compare living body-frame limb counts in a verdict against the contract."""
    if not isinstance(verdict, Mapping):
        raise TypeError("verdict must be a mapping")
    expected = counts.as_dict()
    frames_out: dict[str, dict[str, int] | None] = {}
    missing: list[str] = []
    invalid: dict[str, str] = {}
    mismatches: list[dict[str, Any]] = []
    for frame in counted_body_frames(verdict):
        fid = str(frame.get("id", ""))
        payload = _reported_for_frame(verdict, frame)
        if payload is None:
            frames_out[fid] = None
            missing.append(fid)
            continue
        pair, error = _parse_reported_counts(payload)
        if error:
            frames_out[fid] = None
            invalid[fid] = error
            continue
        frames_out[fid] = pair
        if pair != expected:
            mismatches.append({
                "frame": fid,
                "expected": dict(expected),
                "found": dict(pair),
            })
    ok = bool(frames_out) and not missing and not invalid and not mismatches
    return {
        "expected": expected,
        "frames": frames_out,
        "ok": ok,
        "mismatches": mismatches,
        "missing": missing,
        "invalid": invalid,
    }


def audit_note(audit: Mapping[str, Any]) -> str:
    """Human-readable one-line summary of a limb audit."""
    if not audit.get("frames"):
        return "No living body frames found to check."
    parts: list[str] = []
    if audit.get("missing"):
        parts.append("missing limb count for " + ", ".join(audit["missing"]))
    if audit.get("invalid"):
        parts.append("invalid limb count for " + ", ".join(
            f"{fid} ({reason})" for fid, reason in audit["invalid"].items()))
    expected = audit["expected"]
    for mismatch in audit.get("mismatches", []):
        found = mismatch["found"]
        parts.append(
            f"{mismatch['frame']}: expected arms={expected['arms']} "
            f"legs={expected['legs']}, got arms={found['arms']} "
            f"legs={found['legs']}")
    if parts:
        return "; ".join(parts) + "."
    return (
        f"All {len(audit['frames'])} living body frames match expected "
        f"arms={expected['arms']} legs={expected['legs']}.")


def format_audit(audit: Mapping[str, Any]) -> str:
    """Deterministic console/report rendering of the limb-count output."""
    expected = audit["expected"]
    lines = [f"expected: arms={expected['arms']} legs={expected['legs']}"]
    invalid = audit.get("invalid", {})
    for fid, found in audit.get("frames", {}).items():
        if found is None:
            if fid in invalid:
                lines.append(f"{fid}: invalid ({invalid[fid]})")
            else:
                lines.append(f"{fid}: not reported")
            continue
        status = "OK" if found == expected else "MISMATCH"
        lines.append(
            f"{fid}: arms={found['arms']} legs={found['legs']} {status}")
    if audit.get("ok"):
        lines.append("limb_count: PASS")
    else:
        lines.append(f"limb_count: FAIL ({audit_note(audit)})")
    return "\n".join(lines)


def apply_limb_audit(verdict: Mapping[str, Any],
                     counts: LimbCount) -> dict[str, Any]:
    """Return a copy of the verdict with limb counts and the limb_count check."""
    out = copy.deepcopy(dict(verdict))
    audit = audit_verdict(out, counts)
    note = audit_note(audit)
    out["limb_counts"] = {
        "expected": dict(audit["expected"]),
        "frames": {fid: (dict(found) if found is not None else None)
                   for fid, found in audit["frames"].items()},
        "ok": audit["ok"],
        "mismatches": copy.deepcopy(audit["mismatches"]),
        "missing": list(audit["missing"]),
        "invalid": dict(audit["invalid"]),
        "note": note,
    }
    frames = out.get("frames")
    if isinstance(frames, list):
        for frame in frames:
            if not isinstance(frame, dict):
                continue
            fid = str(frame.get("id", ""))
            found = audit["frames"].get(fid)
            if found is not None:
                frame["limbs"] = dict(found)
    checks = out.get("checks")
    if not isinstance(checks, list):
        checks = []
        out["checks"] = checks
    check = {"id": "limb_count", "ok": audit["ok"], "note": note}
    replaced = False
    for index, item in enumerate(checks):
        if isinstance(item, dict) and item.get("id") == "limb_count":
            checks[index] = check
            replaced = True
            break
    if not replaced:
        checks.append(check)
    failed = out.get("failed_checks")
    if not isinstance(failed, list):
        failed = []
        out["failed_checks"] = failed
    failed[:] = [item for item in failed if item != "limb_count"]
    if not audit["ok"]:
        failed.append("limb_count")
        out["verdict"] = "fail"
    return out


def _print_json(data: Any) -> None:
    print(json.dumps(data, indent=2, ensure_ascii=False))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)

    for name, help_text in (
        ("show", "print resolved arm/leg counts as JSON"),
        ("anatomy", "print the deterministic Anatomy lock block"),
        ("review-block", "print the vision-review limb-count instruction block"),
    ):
        cmd = sub.add_parser(name, help=help_text)
        cmd.add_argument("race")
        cmd.add_argument("role")
        cmd.add_argument("--config", default=None,
                         help="override limb_counts.toml path")

    audit_cmd = sub.add_parser(
        "audit", help="audit a verdict.json and print/enrich limb counts")
    audit_cmd.add_argument("verdict")
    audit_cmd.add_argument("race")
    audit_cmd.add_argument("role")
    audit_cmd.add_argument("--config", default=None,
                           help="override limb_counts.toml path")
    audit_cmd.add_argument("--out", default=None,
                           help="write the enriched verdict JSON here")

    args = parser.parse_args(argv)
    try:
        counts = resolve_limbs(args.race, args.role, config_path=args.config)
        if args.command == "show":
            _print_json({"race": counts.race, "role": counts.role,
                         **counts.as_dict()})
        elif args.command == "anatomy":
            print(anatomy_block(counts))
        elif args.command == "review-block":
            print(review_block(counts))
        elif args.command == "audit":
            verdict_path = Path(args.verdict)
            verdict = json.loads(verdict_path.read_text(encoding="utf-8"))
            enriched = apply_limb_audit(verdict, counts)
            print(format_audit(audit_verdict(verdict, counts)))
            if args.out:
                Path(args.out).write_text(
                    json.dumps(enriched, indent=2, ensure_ascii=False) + "\n",
                    encoding="utf-8")
    except (LimbConfigError, OSError, json.JSONDecodeError, TypeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
