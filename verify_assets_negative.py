#!/usr/bin/env python3
"""Negative controls for verify_assets.py.

A verifier that always prints PASS is worthless.  Each case copies the project
into a scratch directory, corrupts exactly one thing, and asserts that the
independent check reports FAIL with a message naming that thing.

Run: python3 verify_assets_negative.py
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

RESULT_FAIL = re.compile(r"^RESULT\s+:\s+FAIL$", re.MULTILINE)

ROOT = Path(__file__).resolve().parent


def prepare(tmp: Path) -> Path:
    for name in ("assets", "protocol", "contracts"):
        shutil.copytree(ROOT / name, tmp / name)
    shutil.copy2(ROOT / "verify_assets.py", tmp / "verify_assets.py")
    return tmp


def run(work: Path) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "verify_assets.py"], cwd=work,
                          capture_output=True, text=True)


def edit_json(path: Path, mutate) -> None:
    data = json.loads(path.read_text())
    mutate(data)
    path.write_text(json.dumps(data, indent=2) + "\n")


def case_alias_race(tmp: Path) -> None:
    def mutate(d):
        d["races"]["asset_directories"]["hive"] = "hive"
    edit_json(tmp / "contracts" / "asset_alias.json", mutate)


def case_alias_archetype(tmp: Path) -> None:
    def mutate(d):
        d["player_archetypes"] = ["desantnik"]
    edit_json(tmp / "contracts" / "asset_alias.json", mutate)


def case_sprite_part_shrink(tmp: Path) -> None:
    """Removing a shipped fallback player part id from sprite_parts must FAIL:
    the game could roll a part the player can no longer draw."""
    def mutate(d):
        d["sprite_parts"] = [p for p in d["sprite_parts"] if p != "lasgun"]
    edit_json(tmp / "protocol" / "game_constants.json", mutate)


def case_enemy_anchor_orbits_missing_body(tmp: Path) -> None:
    """An anchor that names a body part the sheet does not ship must FAIL."""
    def mutate(d):
        d["frames"]["idle"]["head"] = [999.0, 999.0]
        d["frames"].pop("run_1", None)
        d["frames"]["ghost_tumble"] = {"head": [1.0, 1.0]}
    edit_json(tmp / "assets" / "formal" / "enemies" / "rebels" / "shooter" / "anchors.json", mutate)


def case_fallback_part_pop_off_palette(tmp: Path) -> None:
    """Drop a weapon part id; the verifier must notice the dangling anchor and
    the missing PNG."""
    def mutate(d):
        d["parts"] = [p for p in d["parts"] if p["name"] != "lasgun"]
        d["part_count"] = len(d["parts"])
    edit_json(tmp / "assets" / "fallback" / "player" / "manifest_fallback.json", mutate)


def case_fallback_part_missing_png(tmp: Path) -> None:
    # Deleting the PNG behind a listed part must be caught.
    (tmp / "assets" / "fallback" / "player" / "parts" / "weapon2h" / "lasgun.png").unlink()


def case_fallback_frame_missing(tmp: Path) -> None:
    # A declared frame slot that loses its PNG must be caught.
    (tmp / "assets" / "fallback" / "player" / "frames" / "climb.png").unlink()


def case_projectile_atlas_padding(tmp: Path) -> None:
    def mutate(d):
        d["padding"] = 1
    edit_json(tmp / "assets" / "fallback" / "projectiles" / "manifest_projectiles.json", mutate)


def case_projectile_part_count_drift(tmp: Path) -> None:
    def mutate(d):
        d["part_count"] = d["part_count"] + 1
    edit_json(tmp / "assets" / "fallback" / "projectiles" / "manifest_projectiles.json", mutate)


def case_enemy_report_fail(tmp: Path) -> None:
    """A FAIL verdict in an enemy sheet's report.csv must stop the verifier."""
    report = tmp / "assets" / "formal" / "enemies" / "rebels" / "shooter" / "report.csv"
    text = report.read_text()
    report.write_text(text + "assembly,v9,broken,1,FAIL,bad\n")


def case_fx_report_fail(tmp: Path) -> None:
    report = tmp / "assets" / "formal" / "fx" / "armor-hit" / "report.csv"
    text = report.read_text()
    report.write_text(text + "assembly,v9,broken,1,FAIL,bad\n")


def case_tiles_palette_gutted(tmp: Path) -> None:
    def mutate(d):
        d.pop("night", None)
    edit_json(tmp / "assets" / "fallback" / "tiles" / "palette.json", mutate)


CASES = [
    ("alias race directory", case_alias_race, "contract"),
    ("alias archetype list", case_alias_archetype, "player_archetypes"),
    ("sprite part shrink", case_sprite_part_shrink, "sprite_parts"),
    ("enemy anchor orbits missing body", case_enemy_anchor_orbits_missing_body, "anchor frame"),
    ("player part dropped from manifest", case_fallback_part_pop_off_palette, "lasgun"),
    ("player part png missing", case_fallback_part_missing_png, "missing"),
    ("player frame missing", case_fallback_frame_missing, "missing frames/climb.png"),
    ("projectile atlas padding", case_projectile_atlas_padding, "padding"),
    ("projectile part_count drift", case_projectile_part_count_drift, "part_count"),
    ("enemy report FAIL bites", case_enemy_report_fail, "pipeline FAIL"),
    ("fx report FAIL bites", case_fx_report_fail, "pipeline report FAIL"),
    ("tiles palette gutted", case_tiles_palette_gutted, "scheme"),
]


def main() -> int:
    failures = []
    for name, mutate, needle in CASES:
        with tempfile.TemporaryDirectory() as raw:
            work = prepare(Path(raw))
            mutate(work)
            result = run(work)
            if result.returncode == 0:
                failures.append(f"{name}: verifier still passed (no FAIL)")
                continue
            if not RESULT_FAIL.search(result.stdout):
                failures.append(f"{name}: exit {result.returncode} but no FAIL line")
                continue
            if needle not in result.stdout:
                failures.append(f"{name}: FAIL did not mention {needle!r}")
                continue
            print(f"ok   {name}")
    if failures:
        print("\nnegative controls that did not bite:")
        for failure in failures:
            print("  - " + failure)
        return 1
    print(f"\n{len(CASES)} negative controls caught, verifier is not vacuous")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
