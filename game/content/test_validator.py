#!/usr/bin/env python3
"""Self-test for game/content/validator.py (§13).

Each case copies game/content/ and the assets it points at into a temp tree,
mutates one thing, and asserts the validator's verdict. This keeps the gate
honest: a rule that stops firing fails here instead of letting bad content
through.

    python3 game/content/test_validator.py
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
VALIDATOR = ROOT / "game" / "content" / "validator.py"


class ValidatorCase(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="content-"))
        for name in ("game", "assets", "refs", "protocol"):
            src = ROOT / name
            if src.is_dir():
                shutil.copytree(src, self.tmp / name)
        for junk in ("build_report.csv",):
            (self.tmp / junk).unlink(missing_ok=True)
        self.content = self.tmp / "game" / "content"

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    # -- helpers ------------------------------------------------------------
    def run_validator(self) -> tuple[int, list[dict[str, str]]]:
        proc = subprocess.run(
            [sys.executable, str(VALIDATOR), "--root", str(self.tmp)],
            capture_output=True, text=True, check=False,
        )
        rows = []
        report = self.tmp / "build_report.csv"
        if report.is_file():
            import csv
            with report.open(newline="") as fh:
                rows = list(csv.DictReader(fh))
        return proc.returncode, rows

    def fails(self, rows) -> list[dict[str, str]]:
        return [r for r in rows if r["verdict"] == "FAIL"]

    def edit_yaml(self, rel: str, mutate) -> None:
        path = self.content / rel
        data = yaml.safe_load(path.read_text())
        mutate(data)
        path.write_text(yaml.safe_dump(data, sort_keys=False))

    def add_role(self, race: str, role: str, behavior: str, stats: dict) -> None:
        """Add a role that reuses the shooter art but owns its palette copy.

        A role palette is per-role (§13: 5 colours per role), so a new role
        needs its own palette.json; sharing the shooter's would (correctly)
        fail the palette-owner check.
        """
        src = self.tmp / "assets" / "formal" / "enemies" / race / "shooter"
        dst = self.tmp / "assets" / "formal" / "enemies" / race / role
        if dst.exists():
            shutil.rmtree(dst)
        shutil.copytree(src, dst)
        palette = dst / "palette.json"
        data = json.loads(palette.read_text())
        data["role"] = role
        palette.write_text(json.dumps(data, indent=2) + "\n")

        doc = yaml.safe_load((self.content / "races" / race / "shooter.yaml").read_text())
        doc["id"] = role
        doc["behavior"] = behavior
        doc["stats"] = stats
        doc["sprites"]["parts_dir"] = f"assets/formal/enemies/{race}/{role}/parts"
        doc["sprites"]["palette"] = f"assets/formal/enemies/{race}/{role}/palette.json"
        (self.content / "races" / race / f"{role}.yaml").write_text(
            yaml.safe_dump(doc, sort_keys=False))

    # -- the shipped tree ---------------------------------------------------
    def test_shipped_content_has_no_failures(self) -> None:
        code, rows = self.run_validator()
        self.assertEqual(self.fails(rows), [], "the shipped skeleton must be FAIL-free")
        self.assertEqual(code, 0)

    def test_shipped_shooter_is_fully_covered(self) -> None:
        _, rows = self.run_validator()
        bodies = {r["check"] for r in rows
                  if r["stage"] == "enemies" and r["object"] == "rebels/shooter"
                  and r["check"].startswith("body ")}
        self.assertEqual(len(bodies), 6, f"expected 6 body frames, got {sorted(bodies)}")

    # -- FAIL rules ---------------------------------------------------------
    def test_empty_races_enabled_fails(self) -> None:
        self.edit_yaml("build.yaml",
                       lambda d: d["enemies"].__setitem__("races_enabled", []))
        code, rows = self.run_validator()
        self.assertEqual(code, 1)
        self.assertTrue(any("races_enabled" in r["check"] for r in self.fails(rows)))

    def test_missing_archetype_fails(self) -> None:
        self.edit_yaml("build.yaml",
                       lambda d: d["player"].__setitem__("archetype", "ghost"))
        code, rows = self.run_validator()
        self.assertEqual(code, 1)
        self.assertTrue(any("archetype file" in r["check"] for r in self.fails(rows)))

    def test_missing_part_fails(self) -> None:
        def mutate(d):
            d["sprites"]["combos"] = [{"helmet": "helmet_9", "weapon": "carbine_1"}]
        self.edit_yaml("races/rebels/shooter.yaml", mutate)
        code, rows = self.run_validator()
        self.assertEqual(code, 1)
        self.assertTrue(any("helmet_9" in r["value"] for r in self.fails(rows)))

    def test_missing_body_frame_fails(self) -> None:
        self.edit_yaml("races/rebels/shooter.yaml",
                       lambda d: d["sprites"]["bodies"].append("hover"))
        code, rows = self.run_validator()
        self.assertEqual(code, 1)
        self.assertTrue(any("hover" in r["check"] for r in self.fails(rows)))

    def test_corpse_frame_is_mandatory(self) -> None:
        def mutate(d):
            d["sprites"]["bodies"] = [b for b in d["sprites"]["bodies"] if b != "dead"]
        self.edit_yaml("races/rebels/shooter.yaml", mutate)
        code, rows = self.run_validator()
        self.assertEqual(code, 1)
        self.assertTrue(any("corpse" in r["note"] for r in self.fails(rows)))

    def test_dead_is_a_separate_lying_model(self) -> None:
        """PLAN §7: dead must not be a standing pose renamed from a live frame."""
        # Replace the shooter's lying corpse with a copy of its standing idle.
        dead = self.tmp / "assets" / "formal" / "enemies" / "rebels" / "shooter" / "parts" / "dead.png"
        idle = self.tmp / "assets" / "formal" / "enemies" / "rebels" / "shooter" / "parts" / "idle.png"
        shutil.copy2(idle, dead)
        code, rows = self.run_validator()
        self.assertEqual(code, 1)
        fails = self.fails(rows)
        self.assertTrue(any("corpse model" in r["check"] for r in fails),
                        "a standing frame renamed dead must fail the corpse model check")
        self.assertTrue(any("standing pose" in r["note"] for r in fails)
                        or any("copy of a live frame" in r["note"] for r in fails))

    def test_corpse_floating_above_floor_fails(self) -> None:
        """The corpse must rest on the ground plane (4 px margin), not float."""
        dead = self.tmp / "assets" / "formal" / "enemies" / "rebels" / "shooter" / "parts" / "dead.png"
        img = Image.open(dead).convert("RGBA")
        # Shift every opaque pixel 6 px up: the bottom inset now exceeds the
        # 4 px floor margin, so the corpse visibly floats.
        out = Image.new("RGBA", img.size, (0, 0, 0, 0))
        px = img.load()
        for y in range(img.height):
            for x in range(img.width):
                r, g, b, a = px[x, y]
                if a > 0 and y - 6 >= 0:
                    out.putpixel((x, y - 6), (r, g, b, a))
        out.save(dead)
        code, rows = self.run_validator()
        self.assertEqual(code, 1)
        fails = self.fails(rows)
        self.assertTrue(any("floating above the floor" in r["note"] for r in fails),
                        "a corpse lifted off the ground plane must fail")

    def test_palette_must_have_five_roles(self) -> None:
        path = self.tmp / "assets" / "formal" / "enemies" / "rebels" / "shooter" / "palette.json"
        data = json.loads(path.read_text())
        del data["roles"]["highlight"]
        path.write_text(json.dumps(data))
        code, rows = self.run_validator()
        self.assertEqual(code, 1)
        self.assertTrue(any("palette roles" in r["check"] for r in self.fails(rows)))

    def test_off_palette_colour_fails(self) -> None:
        from PIL import Image
        part = self.tmp / "assets" / "formal" / "enemies" / "rebels" / "shooter" / "parts" / "helmet_1.png"
        im = Image.open(part).convert("RGBA")
        im.putpixel((0, 0), (1, 2, 3, 255))
        im.save(part)
        code, rows = self.run_validator()
        self.assertEqual(code, 1)
        self.assertTrue(any("off-palette" in r["note"] for r in self.fails(rows)))

    def test_two_shields_fail(self) -> None:
        def mutate(d):
            d["loadouts"]["double_shield"] = {
                "grip": "G_ONE", "shield": True, "items": ["shield"], "atk": ["bash"]}
        self.edit_yaml("player/archetype_desantnik.yaml", mutate)
        code, rows = self.run_validator()
        self.assertEqual(code, 1)
        self.assertTrue(any("two shields" in r["note"] for r in self.fails(rows)))

    def test_shield_item_plus_flag_counts_twice(self) -> None:
        def mutate(d):
            d["loadouts"]["sword_shield"]["items"] = ["sword", "shield"]
        self.edit_yaml("player/archetype_desantnik.yaml", mutate)
        code, rows = self.run_validator()
        self.assertEqual(code, 1)
        self.assertTrue(any("shield count" in r["check"] for r in self.fails(rows)))

    def test_unknown_behaviour_fails(self) -> None:
        self.edit_yaml("races/rebels/shooter.yaml",
                       lambda d: d.__setitem__("behavior", "teleport"))
        code, rows = self.run_validator()
        self.assertEqual(code, 1)
        self.assertTrue(any("behavior" in r["check"] for r in self.fails(rows)))

    def test_unknown_weapon_in_loadout_fails(self) -> None:
        def mutate(d):
            d["loadouts"]["rifle_2h"]["items"] = ["railgun"]
        self.edit_yaml("player/archetype_desantnik.yaml", mutate)
        code, rows = self.run_validator()
        self.assertEqual(code, 1)
        self.assertTrue(any("railgun" in str(r["value"]) for r in self.fails(rows)))

    def test_two_handed_weapon_needs_two_hand_grip(self) -> None:
        def mutate(d):
            d["loadouts"]["rifle_2h"]["grip"] = "G_ONE"
        self.edit_yaml("player/archetype_desantnik.yaml", mutate)
        code, rows = self.run_validator()
        self.assertEqual(code, 1)
        self.assertTrue(any("two-handed" in r["note"] for r in self.fails(rows)))

    def test_missing_anchor_for_active_frame_fails(self) -> None:
        anchors = self.tmp / "refs" / "rebels" / "config_parts.json"
        data = json.loads(anchors.read_text())
        data["frames"].pop("body_run_1", None)
        anchors.write_text(json.dumps(data))
        code, rows = self.run_validator()
        self.assertEqual(code, 1)
        self.assertTrue(any("body_run_1" in r["check"] for r in self.fails(rows)))

    def test_path_escaping_repo_fails(self) -> None:
        self.edit_yaml("races/rebels/shooter.yaml",
                       lambda d: d["sprites"].__setitem__("parts_dir", "../outside"))
        code, rows = self.run_validator()
        self.assertEqual(code, 1)
        self.assertTrue(any("escapes" in r["note"] for r in self.fails(rows)))

    # -- asset board gate (formal/fallback) --------------------------------
    def test_missing_parade_and_fallback_fails_build(self) -> None:
        """An enabled role with neither a formal nor a fallback sheet is a FAIL.

        The asset board (game/asset_board.py) is a §13 gate: an asset with no
        formal and no fallback stops the build, exactly like a missing yaml
        part.  Removing both trees for an enabled role (which ships fallback
        today) must fail — it would otherwise render nothing on screen.
        """
        for field in ("formal", "fallback"):
            role_dir = self.tmp / "assets" / field / "enemies" / "rebels" / "melee"
            shutil.rmtree(role_dir, ignore_errors=True)
        code, rows = self.run_validator()
        self.assertEqual(code, 1)
        asset_fails = [r for r in self.fails(rows) if r["stage"] == "assets"
                       and r["object"] == "enemies/rebels/melee"]
        self.assertTrue(asset_fails,
                        "enabled role with no formal and no fallback must FAIL the asset board")

    def test_parade_wins_over_fallback(self) -> None:
        """The board prefers the formal branch for an asset that has both."""
        _, rows = self.run_validator()
        shooter = next(r for r in rows if r["stage"] == "assets"
                       and r["object"] == "enemies/rebels/shooter")
        self.assertEqual(shooter["verdict"], "PASS")
        self.assertIn("formal", shooter["value"])

    # -- contract cross-checks ---------------------------------------------
    def test_unknown_race_fails_against_constants(self) -> None:
        def mutate(d):
            d["enemies"]["races_enabled"] = ["orcs"]
        self.edit_yaml("build.yaml", mutate)
        code, rows = self.run_validator()
        self.assertEqual(code, 1)
        self.assertTrue(any("race in game_constants" in r["check"] for r in self.fails(rows)))

    def test_unknown_weapon_part_fails_against_constants(self) -> None:
        def mutate(d):
            d["weapons"]["pistol"]["part"] = "railgun_part"
        self.edit_yaml("player/weapons.yaml", mutate)
        code, rows = self.run_validator()
        self.assertEqual(code, 1)
        self.assertTrue(any("weapon part in game_constants" in r["check"]
                            for r in self.fails(rows)))

    def test_archetype_ids_in_constants(self) -> None:
        # Every shipped archetype yaml must have its id in game_constants.json
        # (TBD-9: the config is the source of truth).  Reading the tree finds
        # all six archetype files; each id must be exported as contract data
        # and the active one validated against build.yaml.
        yaml_ids = set()
        player_dir = self.tmp / "game" / "content" / "player"
        for path in player_dir.glob("archetype_*.yaml"):
            doc = yaml.safe_load(path.read_text())
            yaml_ids.add(doc["id"])
        constants = json.loads(
            (self.tmp / "protocol" / "game_constants.json").read_text())
        published = set(constants["player_archetypes"])
        missing = yaml_ids - published
        self.assertFalse(missing,
                         f"archetype ids not published in game_constants: {missing}")
        # The active archetype is validated against build.yaml without drift.
        build = yaml.safe_load((self.tmp / "game" / "content" / "build.yaml").read_text())
        active = build["player"]["archetype"]
        self.assertIn(active, yaml_ids, "build.yaml names a shipped archetype")
        self.assertIn(active, published, "active archetype must be a contract id")

    def test_missing_constants_warns_not_fails(self) -> None:
        (self.tmp / "protocol" / "game_constants.json").unlink()
        code, rows = self.run_validator()
        self.assertEqual(code, 0)
        self.assertTrue(any("constants" in r["check"] and r["verdict"] == "WARN"
                            for r in rows))

    def test_enabled_loadout_must_exist(self) -> None:
        self.edit_yaml("build.yaml",
                       lambda d: d["player"].__setitem__("loadouts_enabled", ["railgun_kit"]))
        code, rows = self.run_validator()
        self.assertEqual(code, 1)
        self.assertTrue(any("not defined in the archetype" in r["note"]
                            for r in self.fails(rows)))

    def test_empty_loadouts_enabled_fails(self) -> None:
        self.edit_yaml("build.yaml",
                       lambda d: d["player"].__setitem__("loadouts_enabled", []))
        code, rows = self.run_validator()
        self.assertEqual(code, 1)
        self.assertTrue(any("loadouts_enabled" in r["check"] for r in self.fails(rows)))

    # -- §13 separation -----------------------------------------------------
    def write_code(self, rel: str, text: str) -> None:
        path = self.tmp / "server" / "src" / "main" / "java" / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def test_content_id_in_code_warns(self) -> None:
        self.write_code("Probe.java",
                        'final class Probe {\n'
                        '    static final String RACE = "rebels";\n'
                        '}\n')
        code, rows = self.run_validator()
        self.assertEqual(code, 0)
        warn = [r for r in rows if r["check"] == "content id in code"]
        self.assertTrue(warn, "a content id literal in game code must be reported")
        self.assertEqual(warn[0]["verdict"], "WARN")
        self.assertIn("Probe.java", warn[0]["object"])
        self.assertIn("rebels@", warn[0]["value"])

    def test_enemy_part_id_in_code_warns(self) -> None:
        """Enemy parts are content too: a combo part id in code is a WARN."""
        self.write_code("Probe.java",
                        'final class Probe {\n'
                        '    static final String PART = "carbine_1";\n'
                        '}\n')
        _, rows = self.run_validator()
        hits = [r for r in rows if r["check"] == "content id in code"]
        self.assertEqual(hits[0]["verdict"], "WARN")
        self.assertIn("carbine_1@", hits[0]["value"])

    def test_content_id_only_in_comment_is_clean(self) -> None:
        self.write_code("Probe.java",
                        'final class Probe {\n'
                        '    // "rebels" is only mentioned here\n'
                        '    /* and "shooter" here */\n'
                        '    static final String OTHER = "not a content id";\n'
                        '}\n')
        _, rows = self.run_validator()
        hits = [r for r in rows if r["check"] == "content id in code"]
        self.assertEqual(hits[0]["value"], "none")

    # -- frame anchors ------------------------------------------------------
    def test_active_frame_without_anchor_fails(self) -> None:
        """§13: a frame an enabled loadout plays must have an anchor."""
        self.edit_yaml("player/archetype_desantnik.yaml",
                       lambda d: d.__setitem__("status", "ready"))
        manifest = self.tmp / "assets" / "fallback" / "player" / "manifest_fallback.json"
        data = json.loads(manifest.read_text())
        data["frames"] = {"idle": {}, "run_1": {}, "run_2": {}}
        manifest.write_text(json.dumps(data))
        code, rows = self.run_validator()
        self.assertEqual(code, 1)
        missing = [r for r in self.fails(rows) if r["check"] == "frame anchors"]
        self.assertTrue(missing, "bash/jump/crouch come from the enabled loadouts")
        self.assertIn("bash", missing[0]["value"])

    def test_unused_frame_without_anchor_warns_only(self) -> None:
        self.edit_yaml("player/archetype_desantnik.yaml",
                       lambda d: d.__setitem__("status", "ready"))
        active = ["idle", "run_1", "run_2", "jump", "fall", "crouch",
                  "shoot_2H", "melee_1H", "bash"]
        manifest = self.tmp / "assets" / "fallback" / "player" / "manifest_fallback.json"
        data = json.loads(manifest.read_text())
        data["frames"] = {frame: {} for frame in active}
        manifest.write_text(json.dumps(data))
        _, rows = self.run_validator()
        self.assertFalse([r for r in self.fails(rows) if r["check"] == "frame anchors"])
        warn = [r for r in rows if r["check"] == "frame anchors" and r["verdict"] == "WARN"]
        self.assertTrue(warn, "the movement-only frames still need anchors eventually")
        self.assertIn("land", warn[0]["note"])

    def test_melee_role_needs_no_fire_rate(self) -> None:
        """§13: stats follow the mechanic; a melee role does not fire."""
        self.add_role("rebels", "melee", "melee",
                      {"hp": 40, "speed": 70, "damage": 12, "detect_range": 60})
        self.edit_yaml("build.yaml", lambda d: d["enemies"]["per_race"]["rebels"]
                       .__setitem__("roles_enabled", ["shooter", "melee"]))
        code, rows = self.run_validator()
        self.assertEqual(code, 0, [r for r in self.fails(rows)])
        self.assertFalse([r for r in self.fails(rows)
                          if "fire_rate" in (r["note"] or "")],
                         "a melee role must not be asked for a fire rate")
        self.assertIn("rebels/melee", {r["object"] for r in rows})

    def test_ranged_role_still_needs_fire_rate(self) -> None:
        self.add_role("rebels", "sniper", "ranged",
                      {"hp": 20, "speed": 50, "damage": 30, "detect_range": 400})
        self.edit_yaml("build.yaml", lambda d: d["enemies"]["per_race"]["rebels"]
                       .__setitem__("roles_enabled", ["shooter", "sniper"]))
        code, rows = self.run_validator()
        self.assertEqual(code, 1)
        self.assertTrue(any("fire_rate=missing" in (r["note"] or "")
                            for r in self.fails(rows)))

    # -- ranged projectile pool + heavy area melee --------------------------
    def add_role_and_enable(self, role: str, behavior: str, stats: dict) -> None:
        """Copy shooter art into a new role and enable it in build.yaml.

        The copied role reuses the shooter's palette copy (add_role rewrites the
        `role` key), and the new role id is registered in the constants cross
        check so the rule under test is the only failure variable.
        """
        self.add_role("rebels", role, behavior, stats)
        enabled = ["shooter", role]
        self.edit_yaml("build.yaml", lambda d: d["enemies"]["per_race"]["rebels"]
                       .__setitem__("roles_enabled", enabled))
        constants = self.tmp / "protocol" / "game_constants.json"
        data = json.loads(constants.read_text())
        if role not in data["roles"]:
            data["roles"] = data["roles"] + [role]
        constants.write_text(json.dumps(data))

    def test_ranged_role_default_projectile_pool(self) -> None:
        """A ranged role with no `projectiles` still gets the default pool."""
        self.add_role_and_enable("sniper", "ranged",
                                 {"hp": 20, "speed": 50, "damage": 30,
                                  "fire_rate": 0.5, "detect_range": 400})
        # add_role reuses the shooter record, which ships a pool: drop it so the
        # default-pool path is what the test exercises.
        self.edit_yaml("races/rebels/sniper.yaml",
                       lambda d: (d.pop("projectiles", None),
                                  d.pop("projectile_damage", None)))
        code, rows = self.run_validator()
        self.assertEqual(code, 0, [r for r in self.fails(rows)])
        pools = [r for r in rows if r["stage"] == "enemies"
                 and r["check"] == "projectiles"]
        self.assertTrue(pools, "every ranged role is checked for a projectile pool")
        self.assertIn("bullet", pools[-1]["value"])

    def test_ranged_role_unknown_projectile_fails(self) -> None:
        self.add_role_and_enable("sniper", "ranged",
                                 {"hp": 20, "speed": 50, "damage": 30,
                                  "fire_rate": 0.5, "detect_range": 400})
        self.edit_yaml("races/rebels/sniper.yaml",
                       lambda d: d.__setitem__("projectiles", ["photon"]))
        code, rows = self.run_validator()
        self.assertEqual(code, 1)
        self.assertTrue(any("photon" in str(r.get("value"))
                            for r in self.fails(rows)))

    def test_ranged_role_damage_cannot_one_shot(self) -> None:
        self.add_role_and_enable("sniper", "ranged",
                                 {"hp": 20, "speed": 50, "damage": 30,
                                  "fire_rate": 0.5, "detect_range": 400})
        self.edit_yaml("races/rebels/sniper.yaml",
                       lambda d: (d.__setitem__("projectiles", ["bullet"]),
                                  d.__setitem__("projectile_damage", 100)))
        code, rows = self.run_validator()
        self.assertEqual(code, 1)
        self.assertTrue(any("below player base health" in (r["note"] or "")
                            for r in self.fails(rows)))

    def test_ranged_role_empty_projectile_pool_fails(self) -> None:
        self.add_role_and_enable("sniper", "ranged",
                                 {"hp": 20, "speed": 50, "damage": 30,
                                  "fire_rate": 0.5, "detect_range": 400})
        self.edit_yaml("races/rebels/sniper.yaml",
                       lambda d: d.__setitem__("projectiles", []))
        code, rows = self.run_validator()
        self.assertEqual(code, 1)
        self.assertTrue(any("projectiles" in r["check"] for r in self.fails(rows)))

    def test_heavy_role_needs_area_melee(self) -> None:
        self.add_role_and_enable("heavy", "melee",
                                 {"hp": 80, "speed": 35, "damage": 18,
                                  "detect_range": 140})
        self.edit_yaml("races/rebels/heavy.yaml",
                       lambda d: d.pop("area_melee", None))
        code, rows = self.run_validator()
        self.assertEqual(code, 1)
        self.assertTrue(any("area_melee" in r["check"] for r in self.fails(rows)))

    def test_heavy_role_with_area_melee_passes(self) -> None:
        self.add_role_and_enable("heavy", "melee",
                                 {"hp": 80, "speed": 35, "damage": 18,
                                  "detect_range": 140})
        self.edit_yaml("races/rebels/heavy.yaml",
                       lambda d: (d.__setitem__("area_melee", True),
                                  d.__setitem__("area_radius_px", 48)))
        code, rows = self.run_validator()
        self.assertEqual(code, 0, [r for r in self.fails(rows)])
        area = [r for r in rows if r["check"] == "area_melee"]
        self.assertTrue(area, "a heavy with area_melee must be reported as PASS")
        self.assertEqual(area[0]["verdict"], "PASS")

    def test_non_heavy_melee_does_not_require_area(self) -> None:
        """The area property is data for the heavy, not a global melee rule."""
        self.add_role_and_enable("brute", "melee",
                                 {"hp": 60, "speed": 40, "damage": 16,
                                  "detect_range": 150})
        code, rows = self.run_validator()
        self.assertEqual(code, 0, [r for r in self.fails(rows)])
        self.assertFalse([r for r in rows if r["check"] == "area_melee"
                          and r["verdict"] == "FAIL"])

    # -- player fallback -----------------------------------------------------
    def test_player_fallback_covers_all_frames(self) -> None:
        _, rows = self.run_validator()
        frames = [r for r in rows if r["check"] == "fallback frames"
                  and r["stage"] == "player"]
        self.assertTrue(frames, "the fallback frames must be validated")
        self.assertEqual(frames[0]["verdict"], "PASS")
        self.assertEqual(frames[0]["value"], "18 frames")

    def test_player_fallback_missing_frame_fails(self) -> None:
        frame = self.tmp / "assets" / "fallback" / "player" / "frames" / "idle.png"
        frame.unlink()
        code, rows = self.run_validator()
        self.assertEqual(code, 1)
        self.assertTrue(any("fallback frames" in r["check"]
                            for r in self.fails(rows)))

    def test_player_fallback_missing_anchor_fails(self) -> None:
        manifest = self.tmp / "assets" / "fallback" / "player" / "manifest_fallback.json"
        data = json.loads(manifest.read_text())
        del data["frames"]["bash"]
        manifest.write_text(json.dumps(data))
        code, rows = self.run_validator()
        self.assertEqual(code, 1)
        self.assertTrue(any("fallback anchors" in r["check"]
                            for r in self.fails(rows)))

    def test_equipment_none_role_allows_empty_combos(self) -> None:
        """runner/flyer are entities with no helmet/weapon, not a missing combo."""
        _, rows = self.run_validator()
        combos = [r for r in rows if r["stage"] == "enemies"
                  and r["check"] == "combos"
                  and r["object"] in ("rebels/runner", "rebels/flyer")]
        self.assertEqual(len(combos), 2)
        self.assertTrue(all(r["verdict"] == "PASS" for r in combos),
                        "equipment: none roles legitimately have no combos")

    # -- WARN rules ---------------------------------------------------------
    def test_pending_archetype_warns_but_does_not_fail(self) -> None:
        code, rows = self.run_validator()
        self.assertEqual(code, 0)
        self.assertTrue(any(r["check"] == "status" and r["verdict"] == "WARN"
                            for r in rows))

    def test_pending_hatch_closes_when_status_flips(self) -> None:
        """`status: pending` only defers the gap; `ready` must FAIL on it.

        Without this, a skeleton archetype could ship forever: the pending flag
        downgrades the missing A-D sheets to WARN, and nothing would notice if
        it were never removed.  The fallback manifest (which does carry all 18
        frame anchors) must NOT mask that failure: the hatch closes on sheets,
        not on the geometric stand-in.
        """
        self.edit_yaml("player/archetype_desantnik.yaml",
                       lambda d: (d.__setitem__("status", "ready"),
                                  d.pop("todo", None)))
        code, rows = self.run_validator()
        self.assertEqual(code, 1, "a ready archetype with no sheets is not packable")
        checks = {r["check"] for r in self.fails(rows)}
        # The hatch closes on the missing A-D sheets, and on loadouts whose
        # fallback parts cannot supply a hand knot — never on the fallback
        # anchors themselves, which cover every declared frame slot.
        self.assertIn("sheets", checks)
        self.assertIn("anchor hand_front", checks)
        self.assertNotIn("anchors frames", checks, "the fallback manifest HAS all "
                                                   "18 frame anchors")

    def test_thin_barrel_warns(self) -> None:
        _, rows = self.run_validator()
        thin = [r for r in rows if r["verdict"] == "WARN" and "thinner than 2 px" in r["note"]]
        self.assertTrue(thin, "a carbine barrel narrower than 2 px must warn")
        checks = [r["check"] for r in thin]
        self.assertTrue(any("carbine_1" in c for c in checks), checks)
        self.assertTrue(any("carbine_2" in c for c in checks), checks)

    def test_detached_weapon_pixel_warns(self) -> None:
        """carbine_3's muzzle pixel floats free of the body: it must not pass.

        A pixel off the weapon silhouette is a separate defect (it flickers at
        game scale), so the check has to name it rather than fold it into the
        barrel-thickness WARN.
        """
        _, rows = self.run_validator()
        specks = [r for r in rows if r["check"] == "weapon carbine_3 specks"]
        self.assertTrue(specks, "the pixel off carbine_3 must be reported")
        self.assertEqual(specks[0]["verdict"], "WARN")
        self.assertIn("detached px", specks[0]["value"])

    def test_missing_walk_frame_warns(self) -> None:
        """§13 fixes the frame slots; a dropped walk frame is a visible defect."""
        def mutate(d):
            d["sprites"]["bodies"] = [b for b in d["sprites"]["bodies"] if b != "run_2"]
        self.edit_yaml("races/rebels/shooter.yaml", mutate)
        code, rows = self.run_validator()
        self.assertEqual(code, 0, "a missing walk frame is not a broken reference")
        walk = [r for r in rows if r["check"] == "locomotion frames"
                and r["object"] == "rebels/shooter"]
        self.assertTrue(walk, "a one-frame walk cycle must be reported")
        self.assertEqual(walk[0]["verdict"], "WARN")
        self.assertIn("run_2", walk[0]["value"])

    def test_ranged_role_without_attack_frame_warns(self) -> None:
        def mutate(d):
            d["sprites"]["bodies"] = [b for b in d["sprites"]["bodies"] if b != "attack"]
        self.edit_yaml("races/rebels/shooter.yaml", mutate)
        code, rows = self.run_validator()
        self.assertEqual(code, 0)
        warn = [r for r in rows if r["check"] == "attack frame"]
        self.assertTrue(warn, "a ranged role with no attack pose has nothing to play")
        self.assertEqual(warn[0]["verdict"], "WARN")
        self.assertIn("ranged", warn[0]["note"])

    def test_closed_helmet_seam_passes(self) -> None:
        # The shipped shooter uses the sheet pipeline whose rims sit flush:
        # every combo joins 100% of the rim, so no seam seam is reported.
        _, rows = self.run_validator()
        seam = next(r for r in rows if r["check"] == "helmet seam")
        self.assertEqual(seam["verdict"], "PASS")
        self.assertIn("100%", seam["value"])

    def test_helmet_seam_gap_warns(self) -> None:
        report = self.tmp / "assets" / "formal" / "enemies" / "rebels" / "shooter" / "report.csv"
        text = report.read_text().replace(
            "100% joined, 0 px max hole", "48% joined, 3 px max hole")
        report.write_text(text)
        code, rows = self.run_validator()
        self.assertEqual(code, 0)
        seam = next(r for r in rows if r["check"] == "helmet seam")
        self.assertEqual(seam["verdict"], "WARN")
        self.assertIn("seam break", seam["note"])

    def test_pipeline_todo_warns(self) -> None:
        report = self.tmp / "assets" / "formal" / "enemies" / "rebels" / "shooter" / "report.csv"
        text = report.read_text()
        report.write_text(text + "assembly,v9,TODO check,todo,TODO,pending\n")
        code, rows = self.run_validator()
        self.assertEqual(code, 0)
        self.assertTrue(any("pipeline TODO" in r["check"] and r["verdict"] == "WARN"
                            for r in rows))

    def test_pipeline_fail_fails_build(self) -> None:
        report = self.tmp / "assets" / "formal" / "enemies" / "rebels" / "shooter" / "report.csv"
        text = report.read_text()
        report.write_text(text + "assembly,v9,broken,1,FAIL,bad\n")
        code, rows = self.run_validator()
        self.assertEqual(code, 1)
        self.assertTrue(any("pipeline FAIL" in r["check"] for r in self.fails(rows)))

    def test_omitted_roles_enabled_means_all_roles(self) -> None:
        """§13: only `races_enabled` and `archetype` are mandatory."""
        self.edit_yaml("build.yaml",
                       lambda d: d["enemies"]["per_race"]["rebels"].pop("roles_enabled"))
        code, rows = self.run_validator()
        self.assertEqual(code, 0)
        self.assertFalse([r for r in self.fails(rows) if "roles_enabled" in r["check"]])
        self.assertIn("rebels/shooter", {r["object"] for r in rows})

    # -- FX effects --------------------------------------------------------
    def fx_rows(self, rows):
        return [r for r in rows if r["stage"] == "fx"]

    def test_shipped_fx_all_pass(self) -> None:
        """The three shipped effects validate cleanly (armor-hit, blood-hit,
        explosion)."""
        _, rows = self.run_validator()
        fx = self.fx_rows(rows)
        self.assertEqual({r["object"] for r in fx},
                         {"fx/armor-hit", "fx/blood-hit", "fx/explosion"})
        self.assertEqual([r for r in fx if r["verdict"] == "FAIL"], [])

    def test_empty_fx_enabled_fails(self) -> None:
        self.edit_yaml("build.yaml", lambda d: d["fx"].__setitem__("enabled", []))
        code, rows = self.run_validator()
        self.assertEqual(code, 1)
        self.assertTrue(any(r["check"] == "fx.enabled" for r in self.fails(rows)))

    def test_missing_fx_dir_fails(self) -> None:
        self.edit_yaml("build.yaml",
                       lambda d: d["fx"].__setitem__("enabled", ["armor-hit", "ghost-burst"]))
        code, rows = self.run_validator()
        self.assertEqual(code, 1)
        self.assertTrue(any("fx/ghost-burst" == r["object"] and "fx dir" == r["check"]
                            for r in self.fails(rows)))

    def test_fx_frame_with_off_palette_colour_fails(self) -> None:
        """A frame that silently gained a colour outside its sheet palette is a
        FAIL: FX have no outline role and never recolour glow, so any stray
        pixel is an error, not a forgiven speck."""
        self.edit_yaml("build.yaml",
                       lambda d: d["fx"].__setitem__("enabled", ["armor-hit"]))
        png = self.tmp / "assets" / "formal" / "fx" / "armor-hit" / "parts" / "frame_f1.png"
        im = Image.open(png).convert("RGBA")
        a = list(im.tobytes())  # deprecation-free RGBA bytes
        # repaint one opaque pixel magenta (not on the sheet palette)
        for i in range(0, len(a), 4):
            if a[i + 3] != 0:
                a[i:i + 3] = (255, 0, 255)
                break
        im2 = Image.new("RGBA", im.size)
        im2.frombytes(bytes(a))
        im2.save(png)
        code, rows = self.run_validator()
        self.assertEqual(code, 1)
        self.assertTrue(any("off" in r["check"] or "outside" in r["note"]
                            for r in self.fails(rows)))

    def test_fx_enabled_list_missing_is_ok(self) -> None:
        """No `fx` key at all: nothing to check, validator stays clean."""
        self.edit_yaml("build.yaml", lambda d: d.pop("fx"))
        code, rows = self.run_validator()
        self.assertEqual(code, 0)
        fx = self.fx_rows(rows)
        self.assertEqual([r for r in fx if r["verdict"] == "FAIL"], [])
        self.assertTrue(all("fx.enabled" == r["check"] for r in fx))


if __name__ == "__main__":
    unittest.main(verbosity=2)
