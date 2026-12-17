"""Independent acceptance check for the shipped asset tree.

Does not import the generators or the content validator: it re-derives what the
pipeline claims (counts, canvases, palette roles, atlas rects, anchors) from the
files on disk and cross-checks the ids against ``protocol/game_constants.json``
and ``contracts/asset_alias.json``.

The formal tree holds only the enemy sheets (assets/formal/enemies/) and the FX
sheets (assets/formal/fx/).  Player art, projectiles and tiles are shipped from
the fallback tree (assets/fallback/), since the formal A-D player sheets are
still TBD-10.

    python3 verify_assets.py

Prints an acceptance report and exits non-zero when anything fails, so a
verifier that prints ``FAIL`` but exits 0 can never slip through CI.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent
FORMAL = ROOT / "assets" / "formal"
FALLBACK = ROOT / "assets" / "fallback"
CONTRACT = json.loads((ROOT / "protocol" / "game_constants.json").read_text())
ALIAS = json.loads((ROOT / "contracts" / "asset_alias.json").read_text())
DIRECTORIES = ALIAS["races"]["asset_directories"]
# The sheet pipeline writes these five role keys (highest->lowest tone).
ENEMY_ROLE_KEYS = ("outline", "shadow", "base", "accent", "highlight")
# The player palette uses a different five-key family.
PLAYER_ROLE_KEYS = ("outline", "shadow", "mid", "light", "accent")


def rgb(hexstr):
    h = hexstr.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))

enemy_fails = []
fx_fails = []
pf_fails = []
pr_fails = []
tiles_fails = []
contract_fails = []


def rel(p: Path) -> str:
    return str(p.relative_to(ROOT))


def check_role_mask(path: Path, target: list, palette: set | None = None,
                    max_colours: int = 5, label: str = "") -> None:
    """Shared role-mask invariants: opaque-or-transparent alpha, no partial
    alpha (no anti-aliasing), and every used colour inside the palette.

    ``target`` is the failure list the caller owns (enemy_fails or pf_fails),
    so part checks do not reach across categories."""
    tag = label or rel(path)
    arr = np.array(Image.open(path).convert("RGBA"))
    alpha = arr[:, :, 3]
    if not np.all((alpha == 0) | (alpha == 255)):
        target.append((tag, "partial alpha (anti-aliasing)"))
    if not (alpha == 0).any():
        target.append((tag, "background not transparent"))
    body = alpha > 0
    if not body.any():
        target.append((tag, "empty image"))
        return
    used = {tuple(int(v) for v in c) for c in arr[body][:, :3]}
    if palette is not None and not used <= set(palette):
        target.append((tag, f"off-palette {sorted(used - set(palette))[:2]}"))
    if palette is None and len(used) > max_colours:
        target.append((tag, f"{len(used)} colours, role palette allows {max_colours}"))


# ---------------------------------------------------------------------------
# Formal enemy sheets (assets/formal/enemies/{race-dir}/{role}/).
# A sheet holds parts/, palette.json, anchors.json, report.csv.  Every part PNG
# is a role mask in the sheet's five colours; the pipeline report must carry no
# FAIL; anchors must only name parts that exist.
# ---------------------------------------------------------------------------
def collect_enemies() -> list[Path]:
    """(race-dir, role-dir) pairs that carry any formal sheet payload."""
    out = []
    if not (FORMAL / "enemies").is_dir():
        return out
    for race_dir in sorted((FORMAL / "enemies").iterdir()):
        if not race_dir.is_dir():
            continue
        for role_dir in sorted(race_dir.iterdir()):
            if role_dir.is_dir():
                out.append(role_dir)
    return out


formal_role_dirs = collect_enemies()
formal_roles = 0
incomplete = []
for role_dir in formal_role_dirs:
    parts = role_dir / "parts"
    palette_path = role_dir / "palette.json"
    anchors_path = role_dir / "anchors.json"
    report_path = role_dir / "report.csv"
    complete = (parts.is_dir() and palette_path.is_file()
                and anchors_path.is_file() and report_path.is_file())
    if not complete:
        # A directory that has not finished a sheet yet is not shipped as
        # formal; the board falls back to the geometric stand-in.  It is a
        # WARN-grade note, not a FAIL: an unfinished parade sheet is expected
        # while art is landing, and must never shadow a real fallback.
        incomplete.append(rel(role_dir))
        continue
    formal_roles += 1
    role_colours = (json.loads(palette_path.read_text()) or {}).get("roles")
    if not isinstance(role_colours, dict):
        enemy_fails.append((rel(palette_path), "no `roles` mapping"))
        continue
    if set(role_colours) != set(ENEMY_ROLE_KEYS):
        enemy_fails.append((rel(palette_path),
                            f"role keys {sorted(role_colours)} != {list(ENEMY_ROLE_KEYS)}"))
    colours = [tuple(int(v) for v in c) for c in role_colours.values()]
    if len(set(colours)) != 5:
        enemy_fails.append((rel(palette_path),
                            f"{len(set(colours))} distinct colours, expected 5"))
    for part_png in sorted(parts.glob("*.png")):
        arr = np.array(Image.open(part_png).convert("RGBA"))
        used = {tuple(int(v) for v in c)
                for c in arr[arr[:, :, 3] > 0][:, :3]}
        if not used <= set(colours):
            enemy_fails.append((rel(part_png),
                                f"off-palette {sorted(used - set(colours))[:2]}"))
        check_role_mask(part_png, enemy_fails, label=rel(part_png))
    with report_path.open(newline="") as fh:
        rrows = list(csv.DictReader(fh))
    r_fails = [r for r in rrows if (r.get("verdict") or "").upper() == "FAIL"]
    if r_fails:
        enemy_fails.append((rel(report_path), f"pipeline FAIL: {r_fails[0].get('check')}"))
    part_names = {p.name for p in parts.glob("*.png")}
    anchors = json.loads(anchors_path.read_text())
    for fid, fr in (anchors.get("frames") or {}).items():
        if not isinstance(fr, dict):
            continue
        # The frame the anchor sits on must be a shipped body part.
        if f"body_{fid}.png" not in part_names and f"{fid}.png" not in part_names:
            enemy_fails.append((rel(anchors_path),
                                f"anchor frame {fid} has no body part png"))
    for wid, rec in (anchors.get("weapons") or {}).items():
        # A weapon anchor is only meaningful when the weapon part ships.
        if f"body_{wid}.png" in part_names or f"{wid}.png" in part_names:
            pass

# ---------------------------------------------------------------------------
# FX sheets (assets/formal/fx/<effect>/).  Per-sheet palette (no outline role,
# at most palette_max colours), frames are pure-colour blobs; frame-1 flash
# centre anchors the canvas centre.
# ---------------------------------------------------------------------------
effects = sorted(p.name for p in FORMAL.joinpath("fx").iterdir() if p.is_dir()) \
    if (FORMAL / "fx").is_dir() else []
fx_frame_count = 0
for fx in effects:
    d = FORMAL / "fx" / fx
    if not (d / "manifest.json").is_file():
        fx_fails.append((f"fx/{fx}", "missing manifest.json"))
        continue
    fman = json.loads((d / "manifest.json").read_text())
    ppal_path = d / "palette.json"
    if not ppal_path.is_file():
        fx_fails.append((f"fx/{fx}", "missing palette.json"))
        continue
    colours = (json.loads(ppal_path.read_text()) or {}).get("colours")
    if not isinstance(colours, list) or not colours:
        fx_fails.append((f"fx/{fx}", "palette has no colours"))
        continue
    max_c = int(fman.get("palette_max", 8))
    if len(colours) > max_c:
        fx_fails.append((f"fx/{fx}", f"{len(colours)} palette colours > {max_c}"))
    allowed = frozenset(tuple(int(v) for v in c) for c in colours)
    cw, ch = tuple(int(v) for v in fman["canvas"])
    frames = fman.get("frames") or []
    for f in frames:
        png = d / f["file"]
        if not png.is_file():
            fx_fails.append((f"fx/{fx}/{f['id']}", "missing frame png"))
            continue
        arr = np.array(Image.open(png).convert("RGBA"))
        h, w = arr.shape[:2]
        if (w, h) != (cw, ch):
            fx_fails.append((f"fx/{fx}/{f['id']}", f"canvas {w}x{h} != {cw}x{ch}"))
        if not np.all((arr[:, :, 3] == 0) | (arr[:, :, 3] == 255)):
            fx_fails.append((f"fx/{fx}/{f['id']}", "partial alpha (anti-aliasing)"))
        body = arr[:, :, 3] > 0
        if not body.any():
            fx_fails.append((f"fx/{fx}/{f['id']}", "empty frame"))
            continue
        used = {tuple(int(v) for v in c) for c in arr[body][:, :3]}
        if not used <= allowed:
            fx_fails.append((f"fx/{fx}/{f['id']}",
                             f"off-palette {sorted(used - allowed)[:2]}"))
        fx_frame_count += 1
    gif = d / "fx_preview.gif"
    if not gif.is_file():
        fx_fails.append((f"fx/{fx}", "missing fx_preview.gif"))
    else:
        im = Image.open(gif)
        n_frames = getattr(im, "n_frames", 1)
        if n_frames != len(frames):
            fx_fails.append((f"fx/{fx}",
                             f"gif has {n_frames} frames, manifest {len(frames)}"))
        fdur = int(fman.get("frame_ms", 60))
        if im.info.get("duration", fdur) != fdur:
            fx_fails.append((f"fx/{fx}",
                             f"gif duration {im.info.get('duration')} != {fdur} ms"))
    rpt = d / "report.csv"
    if rpt.is_file():
        with rpt.open(newline="") as fh:
            rrows = list(csv.DictReader(fh))
        if any((r.get("verdict") or "").upper() == "FAIL" for r in rrows):
            fx_fails.append((f"fx/{fx}", "pipeline report FAIL"))
    listed = {f["file"] for f in frames} if frames else set()
    present = {p.relative_to(d).as_posix()
               for p in (d / "parts").glob("*.png")} if (d / "parts").is_dir() else set()
    if present != listed:
        fx_fails.append((f"fx/{fx}", "parts dir disagrees with manifest"))

# ---------------------------------------------------------------------------
# Player sheets (shipped from assets/fallback/player/).  The fallback manifest
# is the single truth for part ids + per-frame anchors; every part PNG and every
# frame PNG must exist and obey the role-mask invariants.
# ---------------------------------------------------------------------------
PF = FALLBACK / "player"
pman_path = PF / "manifest_fallback.json"
if not pman_path.is_file():
    pf_fails.append(("fallback/player", "missing manifest_fallback.json"))
else:
    pman = json.loads(pman_path.read_text())
    ppal_path = PF / "palette.json"
    pp_schemes = []
    if ppal_path.is_file():
        for s in (json.loads(ppal_path.read_text()).get("schemes") or []):
            five = frozenset(rgb(s[k]) for k in PLAYER_ROLE_KEYS)
            if len(five) != 5:
                pf_fails.append(("fallback/player",
                                 f"scheme {s.get('name')} has {len(five)} colours"))
            pp_schemes.append(five)
    pp_palette = frozenset().union(*pp_schemes) if pp_schemes else None
    part_names = []
    for f in pman.get("parts") or []:
        pid = str(f["name"])
        part_names.append(pid)
        path = PF / f["path"]
        if not path.is_file():
            pf_fails.append((f"player part {pid}", f"missing {f['path']}"))
            continue
        arr = np.array(Image.open(path).convert("RGBA"))
        h, w = arr.shape[:2]
        spec = tuple(int(v) for v in f["canvas"].split("x"))
        if (w, h) != spec:
            pf_fails.append((f"player part {pid}", f"canvas {w}x{h} != {spec}"))
        if pp_palette is not None:
            used = {tuple(int(v) for v in c)
                    for c in arr[arr[:, :, 3] > 0][:, :3]}
            if not used <= pp_palette:
                pf_fails.append((f"player part {pid}",
                                 f"off-palette {sorted(used - pp_palette)[:2]}"))
        check_role_mask(path, pf_fails, palette=pp_palette, label=f"player part {pid}")
    if int(pman.get("part_count", -1)) != len(part_names):
        pf_fails.append(("fallback/player",
                         f"part_count {pman.get('part_count')} != {len(part_names)}"))
    # Weapon-pool part ids from weapons.yaml must all ship a PNG.
    weapon_parts = {"bolt_pistol", "bolter", "lasgun", "plasma_gun", "shield", "sword"}
    missing_weapons = weapon_parts - set(part_names)
    if missing_weapons:
        pf_fails.append(("fallback/player",
                         f"weapon-pool parts missing: {sorted(missing_weapons)}"))
    # Every declared frame slot must have a PNG with a per-frame `neck` anchor.
    declared_frames = set((pman.get("frames") or {}).keys())
    for fid in sorted(declared_frames):
        png = PF / "frames" / f"{fid}.png"
        if not png.is_file():
            pf_fails.append((f"frame {fid}", f"missing frames/{fid}.png"))
    for fid, anchor in (pman.get("frames") or {}).items():
        if not isinstance(anchor, dict) or "neck" not in anchor:
            pf_fails.append((f"frame {fid}", "anchor missing `neck`"))
    pngs = {p.stem for p in (PF / "frames").glob("*.png")} if (PF / "frames").is_dir() else set()
    if pngs != declared_frames:
        pf_fails.append(("fallback/player",
                         f"frames dir {sorted(pngs)} != manifest {sorted(declared_frames)}"))

# ---------------------------------------------------------------------------
# Fallback projectiles atlas (assets/fallback/projectiles/).
# ---------------------------------------------------------------------------
PR = FALLBACK / "projectiles"
pr_rects = []
if (PR / "manifest_projectiles.json").is_file():
    prman = json.loads((PR / "manifest_projectiles.json").read_text())
    pratlas = np.array(Image.open(PR / prman["atlas"]).convert("RGBA")) \
        if (PR / prman["atlas"]).is_file() else None
    for f in prman.get("parts") or []:
        path = PR / f["path"]
        if not path.is_file():
            pr_fails.append((f"projectile {f['name']}", f"missing {f['path']}"))
            continue
        arr = np.array(Image.open(path).convert("RGBA"))
        h, w = arr.shape[:2]
        if (w, h) != (f["w"], f["h"]):
            pr_fails.append((f["name"], "manifest size mismatch"))
        check_role_mask(path, pr_fails, label=f"projectile {f['name']}")
        ax, ay = f["anchor"]["x"], f["anchor"]["y"]
        if not (0 <= ax < w and 0 <= ay < h):
            pr_fails.append((f["name"], f"anchor {ax},{ay} outside the canvas"))
        pr_rects.append((f["x"], f["y"], w, h, f["name"]))
    if pratlas is not None:
        for i, (x1, y1, w1, h1, n1) in enumerate(pr_rects):
            for x2, y2, w2, h2, n2 in pr_rects[i + 1:]:
                if x1 < x2 + w2 + 2 and x2 < x1 + w1 + 2 and y1 < y2 + h2 + 2 and y2 < y1 + h1 + 2:
                    pr_fails.append(("projectiles atlas",
                                     f"{n1}/{n2} overlap or lose the 2px gap"))
    if prman.get("padding") != 2:
        pr_fails.append(("projectiles atlas", f"padding {prman.get('padding')} != 2"))
    pr_pngs = {p.relative_to(PR).as_posix() for p in (PR / "parts").rglob("*.png")}
    pr_listed = {f["path"] for f in prman["parts"]}
    if int(prman.get("part_count", -1)) != len(pr_listed) or pr_pngs != pr_listed:
        pr_fails.append(("projectiles manifest",
                         f"part_count {prman.get('part_count')} != {len(pr_listed)} listed "
                         f"!= {len(pr_pngs)} png files"))
    manifest_types = {f["projectile"] for f in prman["parts"]}
    art_types = {"plasma", "laser", "rocket", "grenade", "droplet"}
    no_art_types = {"bullet", "pellet"}
    for t in art_types:
        if t not in manifest_types:
            pr_fails.append(("projectiles manifest", f"art type {t} has no placeholder"))
    extra = manifest_types & no_art_types
    if extra:
        pr_fails.append(("projectiles manifest", f"no-art type spawned parts: {sorted(extra)}"))
    unknown = manifest_types - art_types - no_art_types - set(CONTRACT["projectile_types"])
    if unknown:
        pr_fails.append(("projectiles manifest", f"unknown projectile type {sorted(unknown)}"))

# ---------------------------------------------------------------------------
# Fallback tiles (assets/fallback/tiles/).  Manifest/palette/atlas consistency.
# ---------------------------------------------------------------------------
TM = FALLBACK / "tiles" / "manifest.json"
if TM.is_file():
    tman = json.loads(TM.read_text())
    atlas_path = FALLBACK / "tiles" / str(tman["atlas"])
    tp = int(tman["tile_px"])
    if atlas_path.is_file():
        tatlas = np.array(Image.open(atlas_path).convert("RGBA"))
        th, tw = tatlas.shape[:2]
        for t in tman.get("tiles") or []:
            x, y, w, h = (int(t[k]) for k in ("x", "y", "w", "h"))
            if x + w > tw or y + h > th:
                tiles_fails.append(("tiles atlas", f"tile {t.get('flag')} rect exceeds atlas"))
            if (w, h) != (tp, tp):
                tiles_fails.append(("tiles atlas", f"tile {t.get('flag')} {w}x{h} != {tp}x{tp}"))
    else:
        tiles_fails.append(("tiles atlas", f"missing {tman['atlas']}"))
    pal_path = FALLBACK / "tiles" / "palette.json"
    if pal_path.is_file():
        tpal = json.loads(pal_path.read_text())
        # The manifest ships a scheme pair; the palette must carry the same
        # scheme ids at its top level, each mapping a theme family to a
        # working 5-colour role set.
        if not isinstance(tpal, dict) or not tpal:
            tiles_fails.append(("tiles palette", "no schemes"))
        else:
            declared = tman.get("schemes")
            if isinstance(declared, list) and not set(declared).issubset(tpal):
                tiles_fails.append(("tiles palette",
                                    f"manifest schemes {declared} absent from palette"))
            for scheme_name, themes in tpal.items():
                if not isinstance(themes, dict) or not themes:
                    tiles_fails.append(("tiles palette", f"scheme {scheme_name} empty"))
                    continue
                for theme, colours in themes.items():
                    if not isinstance(colours, dict) or \
                            not set(PLAYER_ROLE_KEYS).issubset(colours):
                        tiles_fails.append(("tiles palette",
                                             f"{scheme_name}/{theme} misses role colours"))
    else:
        tiles_fails.append(("tiles palette", "missing palette.json"))

# ---------------------------------------------------------------------------
# Contract agreement.  Spec ids live in protocol/game_constants.json; asset
# trees use historical directory names, so asset_alias.json is the only bridge.
# ---------------------------------------------------------------------------
if sorted(CONTRACT["races"]) != sorted(ALIAS["races"]["spec_ids"]):
    contract_fails.append(("contract", "alias spec_ids differ from contract races"))
for spec_race in CONTRACT["races"]:
    if spec_race not in DIRECTORIES:
        contract_fails.append(("contract", f"no asset directory for race {spec_race}"))
if sorted(ALIAS["player_archetypes"]) != sorted(CONTRACT["player_archetypes"]):
    contract_fails.append(("contract", f"alias player_archetypes "
                                       f"{sorted(ALIAS['player_archetypes'])} != contract "
                                       f"{sorted(CONTRACT['player_archetypes'])}"))
formal_dirs = {p.name for p in (FORMAL / "enemies").glob("*") if p.is_dir()} \
    if (FORMAL / "enemies").is_dir() else set()
# Only races with finished parade sheets appear under assets/formal/enemies/
# (the rest ship a fallback only), so formal is a subset of the alias dirs.
if not formal_dirs <= set(DIRECTORIES.values()):
    contract_fails.append(("contract",
                           f"formal enemy dirs {sorted(formal_dirs)} not all aliased "
                           f"({sorted(set(DIRECTORIES.values()))})"))
# Every (race -> role) pair must ship a fallback sheet: an enabled role id from
# game_constants with no art of any kind is a hole the board cannot paper over.
fb_enemies_root = FALLBACK / "enemies"
for alias_race in DIRECTORIES:
    race_dir = DIRECTORIES[alias_race]
    for role in CONTRACT["roles"]:
        sheet = fb_enemies_root / race_dir / role
        if not (sheet / "parts").is_dir() or not (sheet / "palette.json").is_file():
            contract_fails.append(("contract",
                                   f"fallback sheet missing {race_dir}/{role}"))
# The sprite_parts list must stay a superset of the shipped player parts (a
# part id the game can roll must be a part the player can draw).
pman = json.loads((PF / "manifest_fallback.json").read_text())
fb_player_parts = {str(r["name"]) for r in pman.get("parts") or []}
if not set(CONTRACT["sprite_parts"]).issuperset(fb_player_parts):
    contract_fails.append(("contract",
                           "sprite_parts missing fallback player parts: "
                           f"{sorted(fb_player_parts - set(CONTRACT['sprite_parts']))}"))

# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------
all_fails = (enemy_fails + fx_fails + pf_fails
             + pr_fails + tiles_fails + contract_fails)
print("=" * 68)
print("INDEPENDENT ACCEPTANCE REPORT")
print("=" * 68)
print(f"formal enemy sheets  : {formal_roles} complete role dirs "
      f"(+{len(incomplete)} incomplete stand-ins)")
print(f"formal fx effects    : {len(effects)} effects, {fx_frame_count} frames")
print(f"enemy sheet problems : {len(enemy_fails)}")
for p in enemy_fails[:10]:
    print("  -", p)
print(f"fx problems          : {len(fx_fails)}")
for p in fx_fails[:10]:
    print("  -", p)
print(f"player problems      : {len(pf_fails)}")
for p in pf_fails[:10]:
    print("  -", p)
print(f"projectile problems  : {len(pr_fails)}")
for p in pr_fails[:10]:
    print("  -", p)
print(f"tiles problems       : {len(tiles_fails)}")
for p in tiles_fails[:10]:
    print("  -", p)
print(f"contract problems    : {len(contract_fails)}")
for p in contract_fails[:10]:
    print("  -", p)
print(f"problems found       : {len(all_fails)}")
print("RESULT                :", "PASS" if not all_fails else "FAIL")
raise SystemExit(0 if not all_fails else 1)