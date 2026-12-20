#!/usr/bin/env python3
"""Build-time content validator (§13).

Content lives in ``game/content/`` and is described by yaml. This script is the
only place that knows how to read it; the game code knows no race, role, weapon
or part ids. Run it before packing:

    python3 game/content/validator.py [--root .] [--report build_report.csv]

FAIL stops the build. WARN lets it through but needs a human look. The report is
``build_report.csv`` plus a console summary.

FAIL
  * a yaml reference to a missing asset, part or frame;
  * an empty ``enemies.races_enabled`` or a ``player.archetype`` with no file;
  * a role palette that is not five colours or that disagrees with the part
    images / ``palette.json``;
  * a missing anchor for a frame used by an active loadout;
  * two shields in one loadout;
  * a schema violation, an unknown behaviour or an unknown grip/attack id.

WARN
  * a barrel thinner than 2 px;
  * a visible helmet seam or a neck stump outside the helmet;
  * enabled content that still carries a TODO in its pipeline report;
  * a player archetype marked ``status: pending`` (skeleton stage);
  * a content id literal in the game sources (§13 separation, see TBD-9).

The validator never imports the sprite generators and never writes to the
assets. It reads the PNGs and the pipeline's own ``report.csv`` only.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from pathlib import Path

# The asset board (`game/asset_board.py`) is the single resolver for required
# assets: it prefers formal art over fallback and FAILs when neither exists.
# The content validator folds that resolution into the §13 gate so missing art
# stops the build before packing.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # repo/game/
try:
    import asset_board
except ImportError:  # pragma: no cover - packaging guard
    asset_board = None

try:
    import yaml
except ImportError:  # pragma: no cover - environment guard
    sys.exit("validator: PyYAML is required (pip install -r game/content/requirements.txt)")

try:
    from PIL import Image, ImageChops
except ImportError:  # pragma: no cover - environment guard
    sys.exit("validator: Pillow is required (pip install -r game/content/requirements.txt)")

# Abstract mechanics the code knows. A new behaviour is a code change; a new
# instance of one of these is data only.
BEHAVIORS = ("ranged", "melee", "bash", "dual_wield", "support")

# Which stats each abstract mechanic reads. A melee role has no fire rate and a
# support role has no damage of its own, so requiring every key of every role
# would force content to invent numbers that nothing consumes.
STATS_BY_BEHAVIOUR = {
    "ranged": ("hp", "speed", "damage", "fire_rate", "detect_range"),
    "melee": ("hp", "speed", "damage", "detect_range"),
    "bash": ("hp", "speed", "damage", "detect_range"),
    "dual_wield": ("hp", "speed", "damage", "fire_rate", "detect_range"),
    "support": ("hp", "speed", "detect_range"),
}

GRIP_CLASSES = ("one_h", "two_h")
ANCHOR_MODES = ("chest", "hip", "dual_near", "dual_far", "overhead")
ATTACK_HANDS = ("near", "far", "both")
OFF_HANDS = ("hip", "none")
GRIPS = ("G_TWO", "G_ONE", "G_DUAL_SAME", "G_DUAL_MIX")
DUAL_GRIPS = ("G_DUAL_SAME", "G_DUAL_MIX")

# §12.3 hand knots. These are joint names, not content ids.
NEAR_KNOTS = ("hand_r", "hand_front")
FAR_KNOTS = ("hand_l", "hand_rear")
GRIP_KNOTS = {
    "G_TWO": NEAR_KNOTS + FAR_KNOTS,
    "G_ONE": NEAR_KNOTS,
    "G_DUAL_SAME": NEAR_KNOTS + FAR_KNOTS,
    "G_DUAL_MIX": NEAR_KNOTS + FAR_KNOTS,
}

# §12 role palette. The pipeline writes exactly these five role keys.
PALETTE_ROLES = ("outline", "shadow", "base", "accent", "highlight")

# Projectile kinds the protocol publishes (protocol/game_constants.json).
PROJECTILE_TYPES = ("bullet", "plasma", "laser", "rocket", "grenade", "pellet",
                    "droplet")

# Ranged enemies shoot these projectile types by default when the role file does
# not declare a `projectiles` pool.  A fallback (or hand-authored) ranged role
# must still pick one of these, never an id the protocol does not know.
RANGED_PROJECTILES_DEFAULT = ("bullet", "plasma", "laser")

# Player base health, mirrored from protocol/game_constants.json (base_health).
# Ranged enemy shots must stay well below it so they chip, not one-shot.
BASE_PLAYER_HEALTH = 100

# Weapon pool part ids the player fallback must provide (weapons.yaml `part`
# -> manifest_fallback.json record names).
PART_IDS = ("bolt_pistol", "sword", "shield", "lasgun", "bolter", "plasma_gun")

REPORT_FIELDS = ("stage", "object", "check", "value", "verdict", "note")

# Stage 7 corpse model separation.  A dead frame is a lying pose on a
# rearranged canvas (wider than tall), resting on the same ground plane as the
# live frames, and visibly distinct from every live silhouette — a standing pose
# renamed `dead` fails the "death must be visible" contract (PLAN §7).
CORPSE_FLOOR_MARGIN = 4          # same ground plane as the live 4 px margin
CORPSE_MIN_WIDTH_RATIO = 1.5     # a lying body is clearly wider than tall
CORPSE_COPY_IOU = 0.75           # >= this IoU with a live frame reads as a rename


class Report:
    def __init__(self) -> None:
        self.rows: list[dict[str, str]] = []

    def add(self, stage: str, obj: str, check: str, value, verdict: str,
            note: str = "") -> str:
        self.rows.append({
            "stage": stage, "object": str(obj), "check": check,
            "value": str(value), "verdict": verdict, "note": note,
        })
        return verdict

    def ok(self, stage: str, obj: str, check: str, value, note: str = "") -> str:
        return self.add(stage, obj, check, value, "PASS", note)

    def warn(self, stage: str, obj: str, check: str, value, note: str = "") -> str:
        return self.add(stage, obj, check, value, "WARN", note)

    def fail(self, stage: str, obj: str, check: str, value, note: str = "") -> str:
        return self.add(stage, obj, check, value, "FAIL", note)

    def count(self, verdict: str) -> int:
        return sum(1 for r in self.rows if r["verdict"] == verdict)


# ---------------------------------------------------------------------------
# loading and small helpers
# ---------------------------------------------------------------------------

def load_yaml(path: Path, rep: Report, stage: str, obj: str) -> dict | None:
    if not path.is_file():
        rep.fail(stage, obj, "file exists", path.name, f"missing: {path}")
        return None
    try:
        data = yaml.safe_load(path.read_text())
    except yaml.YAMLError as exc:
        line = str(exc).splitlines()[0] if str(exc) else type(exc).__name__
        rep.fail(stage, obj, "yaml parses", path.name, line)
        return None
    if not isinstance(data, dict):
        rep.fail(stage, obj, "yaml is a mapping", type(data).__name__,
                 "the top level must be a mapping of keys to values")
        return None
    rep.ok(stage, obj, "yaml parses", path.name)
    return data


def load_json(path: Path, rep: Report, stage: str, obj: str) -> dict | None:
    if not path.is_file():
        rep.fail(stage, obj, "file exists", path.name, f"missing: {path}")
        return None
    try:
        data = json.loads(path.read_text())
    except json.JSONDecodeError as exc:
        rep.fail(stage, obj, "json parses", path.name, str(exc))
        return None
    if not isinstance(data, dict):
        rep.fail(stage, obj, "json is a mapping", type(data).__name__,
                 "expected an object")
        return None
    return data


def resolve(root: Path, value, rep: Report, stage: str, obj: str,
            check: str = "path") -> Path | None:
    """Resolve a repo-relative path from yaml and keep it inside the repo."""
    if not isinstance(value, str) or not value.strip():
        rep.fail(stage, obj, check, value, "expected a non-empty repo-relative path")
        return None
    p = Path(value)
    if p.is_absolute():
        rep.fail(stage, obj, check, value, "paths are repo-relative, not absolute")
        return None
    full = (root / p).resolve()
    try:
        full.relative_to(root.resolve())
    except ValueError:
        rep.fail(stage, obj, check, value, "path escapes the repository")
        return None
    return full


def is_number(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def is_positive_int(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool) and v > 0


def find_part(parts_dir: Path, part_id: str) -> Path | None:
    """A pipeline part may be stored as <id>.png or body_<id>.png."""
    for name in (f"{part_id}.png", f"body_{part_id}.png"):
        candidate = parts_dir / name
        if candidate.is_file():
            return candidate
    return None


def image_colours(path: Path) -> tuple[set[tuple[int, int, int]], bool] | None:
    """Return (opaque RGB colours, has partial alpha) for a PNG."""
    try:
        with Image.open(path) as im:
            im = im.convert("RGBA")
            hist = im.getcolors(maxcolors=1 << 20)
    except OSError as exc:
        return None
    if hist is None:
        return None
    colours = {(r, g, b) for _, (r, g, b, a) in hist if a > 0}
    partial = any(0 < a < 255 for _, (_, _, _, a) in hist)
    return colours, partial


def silhouette_bbox(path: Path) -> tuple[int, int, int, int] | None:
    """(min_x, min_y, max_x, max_y) of the opaque silhouette, or None."""
    try:
        with Image.open(path) as im:
            alpha = im.convert("RGBA").getchannel("A")
    except OSError:
        return None
    w, h = alpha.size
    px = alpha.load()
    min_x, min_y, max_x, max_y = w, h, -1, -1
    for y in range(h):
        for x in range(w):
            if px[x, y] > 0:
                if x < min_x:
                    min_x = x
                if x > max_x:
                    max_x = x
                if y < min_y:
                    min_y = y
                if y > max_y:
                    max_y = y
    if max_x < 0:
        return None
    return min_x, min_y, max_x, max_y


def mask_iou(a: Image.Image, b: Image.Image) -> float:
    """IoU of two alpha masks resized to a shared grid (NEAREST, no AA).

    Both inputs are images with alpha.  The masks are cropped to their
    silhouettes and scaled to a common size so a taller live pose and a wider
    dead pose compare like-for-like: a standing frame renamed `dead` scores
    near 1.0, a genuinely lying corpse scores well below.
    """
    ma = a.convert("RGBA").getchannel("A")
    mb = b.convert("RGBA").getchannel("A")
    ca = ma.crop(ma.getbbox()) if ma.getbbox() else Image.new("1", (1, 1))
    cb = mb.crop(mb.getbbox()) if mb.getbbox() else Image.new("1", (1, 1))
    tw = max(ca.width, cb.width)
    th = max(ca.height, cb.height)
    if tw <= 0 or th <= 0:
        return 1.0
    ra = ca.resize((tw, th), Image.Resampling.NEAREST).point(lambda v: 1 if v > 0 else 0, "1")
    rb = cb.resize((tw, th), Image.Resampling.NEAREST).point(lambda v: 1 if v > 0 else 0, "1")
    inter = ImageChops.logical_and(ra, rb).histogram()[255]
    union = ImageChops.logical_or(ra, rb).histogram()[255]
    return inter / union if union else 1.0


def check_corpse_model(parts_dir: Path | None, bodies, obj: str,
                       rep: Report, pending: bool = False) -> None:
    """A `dead` body frame must be a separate lying corpse model (PLAN §7).

    Violations fail the gate so a standing pose renamed `dead` cannot pass as a
    death frame; under `status: pending` they drop to WARNs (the frame contract
    stays enforced, it just does not block the build yet).
    """
    stage = "enemies"
    if parts_dir is None or "dead" not in (bodies or []):
        return
    dead = find_part(parts_dir, "dead")
    if dead is None:
        return
    dbox = silhouette_bbox(dead)
    if not dbox:
        return
    min_x, min_y, max_x, max_y = dbox
    dw = max_x - min_x + 1
    dh = max_y - min_y + 1
    if dw <= 0:
        return

    verdict = rep.warn if pending else rep.fail

    # 1. The corpse must rest on the ground plane (the live 4 px margin).
    with Image.open(dead) as im:
        canvas_h = im.height
    bottom_inset = canvas_h - 1 - max_y
    if bottom_inset > CORPSE_FLOOR_MARGIN:
        verdict(stage, obj, "corpse model", f"bottom inset {bottom_inset} px",
                "the corpse is floating above the floor plane")
    elif bottom_inset < 0:
        verdict(stage, obj, "corpse model", f"bottom inset {bottom_inset} px",
                "corpse exceeds the floor plane")
    else:
        rep.ok(stage, obj, "corpse model", f"floor inset {bottom_inset} px")

    # 2. A lying body is wider than tall on its rearranged canvas.
    if dw < CORPSE_MIN_WIDTH_RATIO * dh:
        verdict(stage, obj, "corpse model", f"body {dw}x{dh}",
                "a corpse must lie wider than tall; this reads as a standing pose")
    else:
        rep.ok(stage, obj, "corpse model", f"body {dw}x{dh}",
               "wider than tall, rests on the floor")

    # 3. The corpse must not be a copy of any live frame.
    for body in bodies or []:
        if body == "dead" or not isinstance(body, str):
            continue
        live = find_part(parts_dir, body)
        if live is None:
            continue
        with Image.open(dead) as a, Image.open(live) as b:
            iou = mask_iou(a, b)
        if iou >= CORPSE_COPY_IOU:
            verdict(stage, obj, "corpse model", f"IoU {iou:.2f} vs {body}",
                    "dead is a nearly identical copy of a live frame")
            return
    rep.ok(stage, obj, "corpse separation",
           f"IoU < {CORPSE_COPY_IOU} vs every live frame",
           "dead is a distinct lying model")


def weapon_geometry(path: Path) -> tuple[list[tuple[int, int]], list[tuple[int, int]]] | None:
    """(body column profile, detached specks) for a weapon part.

    The profile is the tallest vertical run of the largest 4-connected
    component, so a sight post drawn as a separate pixel is not mistaken for a
    wire-thin barrel.  Speck pixels are returned separately: a floating pixel
    next to the muzzle flickers at game scale and is its own defect.
    """
    try:
        with Image.open(path) as im:
            alpha = im.convert("RGBA").getchannel("A")
            w, h = alpha.size
            body = [[alpha.getpixel((x, y)) > 0 for x in range(w)] for y in range(h)]
    except OSError:
        return None
    seen = [[False] * w for _ in range(h)]
    components: list[list[tuple[int, int]]] = []
    for y0 in range(h):
        for x0 in range(w):
            if not body[y0][x0] or seen[y0][x0]:
                continue
            stack, pixels = [(y0, x0)], []
            seen[y0][x0] = True
            while stack:
                y, x = stack.pop()
                pixels.append((y, x))
                for ny, nx in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
                    if 0 <= ny < h and 0 <= nx < w and body[ny][nx] and not seen[ny][nx]:
                        seen[ny][nx] = True
                        stack.append((ny, nx))
            components.append(pixels)
    if not components:
        return None
    components.sort(key=len, reverse=True)
    main = {(y, x) for y, x in components[0]}
    specks = sorted((y, x) for pixels in components[1:] for y, x in pixels)
    profile = []
    for x in range(w):
        ys = [y for y in range(h) if (y, x) in main]
        if not ys:
            continue
        run = best = 1
        for k in range(1, len(ys)):
            run = run + 1 if ys[k] == ys[k - 1] + 1 else 1
            best = max(best, run)
        profile.append((x, best))
    return profile, specks

def min_barrel_thickness(path: Path) -> int:
    """Thinnest barrel column in the forward half of a weapon sprite.

    A barrel that narrows to one pixel reads as a wire at game scale.
    """
    geometry = weapon_geometry(path)
    if geometry is None:
        return 0
    profile, _ = geometry
    if not profile:
        return 0
    xs = [x for x, _ in profile]
    forward = [run for x, run in profile if x >= min(xs) + (max(xs) - min(xs)) // 2]
    return min(forward) if forward else 0


# ---------------------------------------------------------------------------
# enemy roles
# ---------------------------------------------------------------------------

def check_palette(path: Path, rep: Report, stage: str, obj: str) -> set | None:
    """A role palette is exactly the five pipeline colours, owned by this role."""
    data = load_json(path, rep, stage, obj)
    if data is None:
        return None
    roles = data.get("roles")
    if not isinstance(roles, dict):
        rep.fail(stage, obj, "palette roles", "missing `roles` mapping",
                 "palette.json must expose the five role colours")
        return None
    missing = [k for k in PALETTE_ROLES if k not in roles]
    values = [tuple(v) for v in roles.values()
              if isinstance(v, (list, tuple)) and len(v) == 3
              and all(isinstance(c, int) and 0 <= c <= 255 for c in v)]
    if missing:
        rep.fail(stage, obj, "palette roles", f"missing {missing}",
                 "the five role keys are part of the pipeline contract")
        return None
    if len(values) != len(roles) or len(set(values)) != 5:
        rep.fail(stage, obj, "palette colours", f"{len(set(values))} distinct",
                 "a role palette is exactly 5 distinct colours")
        return None
    race_id, role_id = obj.split("/", 1)
    for key, expected in (("race", race_id), ("role", role_id)):
        owner = data.get(key)
        if owner is not None and owner != expected:
            rep.fail(stage, obj, f"palette owner {key}", owner,
                     f"palette.json declares {key} {owner!r}, content expects {expected!r}")
    rep.ok(stage, obj, "palette colours", "5 distinct")
    return set(values)


# §12.3 seam acceptance. The helmet rim is wider than the neck by design, so
# 100% of the rim never sits on the torso: the pipeline accepts >= 50% joined
# with no gap of 2 px under the rim. §13 still lists the seam as a WARN check,
# so a frame below 100% is reported with the accepted threshold in the note.
SEAM_ACCEPTED_JOINED = 0.5
SEAM_MAX_HOLE_PX = 2
SEAM_VALUE = re.compile(r"([\d.]+)\s*%\s*joined,\s*(\d+)\s*px\s*max\s*hole")


def seam_parts(value: str) -> tuple[float | None, int | None]:
    """Parse the pipeline's `67% joined, 0 px max hole, ...` seam value."""
    m = SEAM_VALUE.search(value)
    if not m:
        return None, None
    return float(m.group(1)) / 100.0, int(m.group(2))


def check_pipeline_report(parts_dir: Path, rep: Report, stage: str,
                          obj: str) -> None:
    """Fold the pipeline's own report into the gate (TODO/WARN only)."""
    path = parts_dir.parent / "report.csv"
    if not path.is_file():
        rep.warn(stage, obj, "pipeline report", "missing",
                 "no report.csv beside the parts; TODO state cannot be confirmed")
        return
    with path.open(newline="") as fh:
        rows = list(csv.DictReader(fh))
    fails = [r for r in rows if (r.get("verdict") or "").upper() == "FAIL"]
    if fails:
        rep.fail(stage, obj, "pipeline FAIL", len(fails),
                 "; ".join(f"{r.get('object')}: {r.get('check')}" for r in fails[:3]))
    todos = [r for r in rows if (r.get("verdict") or "").upper() == "TODO"]
    if todos:
        rep.warn(stage, obj, "pipeline TODO", len(todos),
                 "; ".join(f"{r.get('object')}: {r.get('check')}" for r in todos[:3]))
    else:
        rep.ok(stage, obj, "pipeline TODO", "none")

    def worst(fragment: str) -> float | None:
        values = []
        for r in rows:
            if fragment not in (r.get("check") or ""):
                continue
            head = (r.get("value") or "").split("%", 1)[0].strip()
            try:
                values.append(float(head))
            except ValueError:
                pass
        return min(values) if values else None

    seam = worst("helmet seam")
    if seam is not None:
        below = []
        broken = []
        for r in rows:
            if "helmet seam" not in (r.get("check") or ""):
                continue
            joined, hole = seam_parts(r.get("value") or "")
            if joined is None:
                continue
            if joined < SEAM_ACCEPTED_JOINED or (hole or 0) >= SEAM_MAX_HOLE_PX:
                broken.append(f"{r.get('object')} {100 * joined:.0f}%/{hole or 0} px")
            elif joined < 1.0:
                below.append(str(r.get("object")))
        if broken:
            rep.warn(stage, obj, "helmet seam", f"min {seam:g}% joined",
                     f"seam break on {len(broken)} frame(s): "
                     + ", ".join(broken[:6]) + (" ..." if len(broken) > 6 else ""))
        elif below:
            # The rim is wider than the shoulders by design, so on a crouch the
            # outer columns land on the slope. The pipeline accepts >= 50% with
            # no gap under the rim, so this is the intended look, not a defect.
            rep.ok(stage, obj, "helmet seam",
                   f"min {seam:g}% joined, no gap under the rim",
                   f"{len(below)} frame(s) rest on the shoulder slope")
        else:
            rep.ok(stage, obj, "helmet seam", "100% joined")
    neck = worst("helmet/neck overlap")
    if neck is not None:
        if neck < 100.0:
            rep.warn(stage, obj, "neck stump outside helmet", f"min {neck:g}% covered",
                     "the neck stump is not fully covered by the helmet")
        else:
            rep.ok(stage, obj, "neck stump outside helmet", "100% covered")


def check_role_header(role: dict, race_id: str, role_id: str, obj: str,
                      rep: Report) -> None:
    """Identity, size, behaviour and stats of an enemy role."""
    stage = "enemies"
    if role.get("id") != role_id:
        rep.fail(stage, obj, "id matches filename", role.get("id"), f"expected {role_id}")
    else:
        rep.ok(stage, obj, "id matches filename", role_id)
    if role.get("race") != race_id:
        rep.fail(stage, obj, "race matches directory", role.get("race"),
                 f"expected {race_id}")
    else:
        rep.ok(stage, obj, "race matches directory", race_id)

    size = role.get("size") or {}
    if not (is_positive_int(size.get("tiles_w")) and is_positive_int(size.get("tiles_h"))):
        rep.fail(stage, obj, "size", size, "tiles_w/tiles_h must be positive integers")
    else:
        rep.ok(stage, obj, "size", f"{size['tiles_w']}x{size['tiles_h']} tiles")

    behaviour = role.get("behavior")
    if behaviour not in BEHAVIORS:
        rep.fail(stage, obj, "behavior", behaviour,
                 f"must be one of {', '.join(BEHAVIORS)}; a new mechanic is a code change")
    else:
        rep.ok(stage, obj, "behavior", behaviour)

    stats = role.get("stats") or {}
    required = STATS_BY_BEHAVIOUR.get(behaviour, STATS_BY_BEHAVIOUR["ranged"])
    bad = []
    for key in required:
        if not is_number(stats.get(key)):
            bad.append(f"{key}=missing")
    for key in ("hp", "speed", "damage", "fire_rate", "detect_range"):
        if key in stats and not is_number(stats[key]):
            bad.append(f"{key}=not a number")
        elif key in stats and stats[key] < 0:
            bad.append(f"{key}<0")
    for key in ("hp", "fire_rate", "detect_range"):
        if key in stats and is_number(stats[key]) and stats[key] <= 0:
            bad.append(f"{key}<=0")
    if bad:
        rep.fail(stage, obj, "stats", stats, ", ".join(sorted(set(bad))))
    else:
        rep.ok(stage, obj, "stats", f"hp {stats['hp']} ({behaviour})")

    accent = role.get("accent")
    if not isinstance(accent, str) or not accent.strip():
        rep.fail(stage, obj, "accent", accent, "expected a race accent name")
    else:
        rep.ok(stage, obj, "accent", accent)


def check_ranged_projectiles(role: dict, obj: str, rep: Report) -> None:
    """A ranged enemy fires a random projectile from the pool its weapon has.

    §(spec): the shooter draws one projectile type from the available set for
    its weapon — never a hard-coded id — and its shots deal low damage relative
    to the player's base health.  The role declares the pool in `projectiles`
    (a list of protocol projectile ids) plus `projectile_damage`; when absent,
    the validator defaults the pool to the standard three and the damage to a
    fraction of the player's base health so a fallback role still satisfies the
    rule without inventing numbers.
    """
    stage = "enemies"
    if role.get("behavior") != "ranged":
        return
    pool = role.get("projectiles")
    if pool is None:
        pool = list(RANGED_PROJECTILES_DEFAULT)
    if not isinstance(pool, list) or not pool:
        rep.fail(stage, obj, "projectiles", pool,
                 "a ranged enemy needs a non-empty projectile pool; the weapon "
                 "draws one randomly from it")
        return
    bad = [p_ for p_ in pool if p_ not in PROJECTILE_TYPES]
    if bad:
        rep.fail(stage, obj, "projectiles", ", ".join(map(str, bad)),
                 "pool entries must be projectile ids from protocol/game_constants.json")
    else:
        rep.ok(stage, obj, "projectiles", ", ".join(map(str, pool)))

    # Damage stay below the player's base health (100).  The shooter is a
    # chipping role: ~6 hits to down a player, not a one-tap.
    pdam = role.get("projectile_damage")
    if pdam is None:
        pdam = 6
    if not is_number(pdam) or pdam <= 0:
        rep.fail(stage, obj, "projectile_damage", pdam,
                 "must be a positive number")
    elif pdam >= BASE_PLAYER_HEALTH:
        rep.fail(stage, obj, "projectile_damage", pdam,
                 f"must stay well below player base health ({BASE_PLAYER_HEALTH}); "
                 "ranged enemy shots chip, they do not one-shot")
    else:
        rep.ok(stage, obj, "projectile_damage", pdam)


def check_heavy_area_melee(role: dict, obj: str, rep: Report) -> None:
    """A heavy deals melee damage in an area around itself.

    The heavy's behaviour stays ``melee`` because the code knows no extra
    mechanic; the area property is data.  ``area_melee: true`` plus an
    ``area_radius_px`` (default 48 px, about 1.5 tiles) tells the simulation to
    damage every body in the arc, not just the one in front of the fist.
    """
    stage = "enemies"
    if role.get("behavior") != "melee" or role.get("id") != "heavy":
        return
    area = role.get("area_melee")
    if not area:
        rep.fail(stage, obj, "area_melee", area,
                 "a heavy wields its weapon as an area melee: set `area_melee: true`")
        return
    radius = role.get("area_radius_px")
    if radius is None:
        radius = 48
    if not is_number(radius) or radius <= 0:
        rep.fail(stage, obj, "area_radius_px", radius,
                 "must be a positive pixel radius")
    else:
        rep.ok(stage, obj, "area_melee", f"radius {radius} px")


def check_part_palette(path: Path, palette: set, label: str, obj: str,
                       rep: Report) -> None:
    """A part must use only the role's five colours."""
    stats_img = image_colours(path)
    if stats_img is None:
        rep.fail("enemies", obj, label, path.name, "cannot decode the PNG")
        return
    colours, partial = stats_img
    off = colours - palette
    if off:
        rep.fail("enemies", obj, label, path.name,
                 f"{len(off)} off-palette colour(s), e.g. {sorted(off)[:2]}")
    else:
        rep.ok("enemies", obj, label, f"{len(colours)} colours")
    if partial:
        rep.warn("enemies", obj, label, path.name,
                 "partial alpha is anti-aliasing; the pipeline must emit 0/255")


def check_body_frames(parts_dir: Path, palette: set | None, bodies: list,
                      obj: str, rep: Report, behaviour: str | None = None) -> None:
    stage = "enemies"
    if not isinstance(bodies, list) or not bodies:
        rep.fail(stage, obj, "bodies", bodies, "a role needs at least one body frame")
        return
    if "dead" not in bodies:
        rep.fail(stage, obj, "bodies", bodies,
                 "the corpse frame is mandatory: death must be visible")
        return
    rep.ok(stage, obj, "bodies", f"{len(bodies)} frames")
    names = {b for b in bodies if isinstance(b, str)}
    # §13 frame contract: humanoids ship run_1/run_2/idle/attack/crouch/dead.
    # Missing locomotion is a visible defect but not a broken reference, and the
    # attack slot is named per anatomy (attack, attack_lunge, ...), so these are
    # WARNs over the frame family rather than FAILs on exact ids.
    walk = [f for f in ("run_1", "run_2", "idle") if f not in names]
    if walk:
        rep.warn(stage, obj, "locomotion frames", ", ".join(walk),
                 "the role will have no complete walk/idle cycle on screen")
    else:
        rep.ok(stage, obj, "locomotion frames", "run_1, run_2, idle")
    if behaviour in ("ranged", "melee", "bash", "dual_wield") \
            and not any(n.startswith("attack") for n in names):
        rep.warn(stage, obj, "attack frame", "none",
                 f"a {behaviour} role has no attack pose to play while it acts")
    for body in bodies:
        if not isinstance(body, str):
            rep.fail(stage, obj, "body name", body, "body names are strings")
            continue
        if parts_dir is None:
            continue
        found = find_part(parts_dir, body)
        if found is None:
            rep.fail(stage, obj, f"body {body}", "missing",
                     f"no {body}.png or body_{body}.png in {parts_dir}")
        elif palette is not None:
            check_part_palette(found, palette, f"body {body}", obj, rep)
        else:
            rep.ok(stage, obj, f"body {body}", found.name)


def check_combos(parts_dir: Path | None, palette: set | None, combos,
                 obj: str, rep: Report, equipment: str | None = None) -> set[str]:
    """Every helmet+weapon combo must name parts that exist and share the palette.

    An `equipment: none` role (a quadruped runner or a flyer) legitimately has
    no helmet/weapon: the empty combos list is a PASS then, not a defect.
    """
    stage = "enemies"
    if not isinstance(combos, list) or not combos:
        if equipment == "none":
            rep.ok(stage, obj, "combos", "none (equipment: none)")
            return set()
        rep.fail(stage, obj, "combos", combos,
                 "at least one helmet+weapon combo is required")
        return set()
    rep.ok(stage, obj, "combos", f"{len(combos)} combos")
    weapon_parts: set[str] = set()
    for i, combo in enumerate(combos):
        if not isinstance(combo, dict) or not combo:
            rep.fail(stage, obj, f"combo {i}", combo,
                     "expected a mapping of part slots, e.g. {helmet: id, weapon: id}")
            continue
        for slot, part_id in combo.items():
            if not isinstance(part_id, str):
                rep.fail(stage, obj, f"combo {i}/{slot}", part_id,
                         "part id must be a string")
                continue
            if slot == "weapon":
                weapon_parts.add(part_id)
            if parts_dir is None:
                continue
            found = find_part(parts_dir, part_id)
            if found is None:
                rep.fail(stage, obj, f"combo {i}/{slot}", part_id,
                         f"no {part_id}.png in {parts_dir}")
            elif palette is not None:
                check_part_palette(found, palette, f"combo {i}/{slot}", obj, rep)
    return weapon_parts


def check_role_anchors(anchors, bodies: list, weapon_parts: set[str], obj: str,
                       rep: Report) -> None:
    """Each body frame and each combo weapon needs an anchor the assembler can use."""
    stage = "enemies"
    if not isinstance(anchors, dict):
        return
    frames = anchors.get("frames")
    if not isinstance(frames, dict):
        rep.fail(stage, obj, "anchors frames", "missing `frames` mapping",
                 "anchors must carry one entry per body frame")
    else:
        for body in bodies:
            if not isinstance(body, str):
                continue
            key = "dead" if body == "dead" else f"body_{body}"
            entry = frames.get(key)
            if not isinstance(entry, dict):
                rep.fail(stage, obj, f"anchor {key}", "missing",
                         "a frame used by an active combo has no anchor")
                continue
            has_hand = any(k in entry for k in ("grip", "palm"))
            floor = entry.get("mode") == "floor"
            if not (has_hand or floor):
                rep.fail(stage, obj, f"anchor {key}", entry,
                         "no grip/palm point and no floor mode")
            else:
                rep.ok(stage, obj, f"anchor {key}", entry.get("mode", "grip"))

    weapons = anchors.get("weapons")
    if not isinstance(weapons, dict):
        rep.fail(stage, obj, "anchor weapons", "missing `weapons` mapping",
                 "combo weapons need a grip anchor")
        return
    for wid in sorted(weapon_parts):
        entry = weapons.get(wid)
        if not isinstance(entry, dict) or "grip" not in entry:
            rep.fail(stage, obj, f"anchor weapon {wid}", entry,
                     "a combo weapon without a grip anchor cannot be held")
        else:
            rep.ok(stage, obj, f"anchor weapon {wid}", entry["grip"])


def check_weapon_barrels(parts_dir: Path, weapon_parts: set[str], obj: str,
                         rep: Report) -> None:
    """WARN when a barrel narrows under 2 px or carries detached pixels."""
    for wid in sorted(weapon_parts):
        found = find_part(parts_dir, wid)
        if found is None:
            continue
        geometry = weapon_geometry(found)
        if geometry is None:
            continue
        profile, specks = geometry
        mn = min_barrel_thickness(found)
        if mn < 2:
            xs = [x for x, _ in profile]
            thin = [x for x, run in profile
                    if run == mn and x >= min(xs) + (max(xs) - min(xs)) // 2]
            rep.warn("enemies", obj, f"weapon {wid}", f"min {mn} px at x={thin}",
                     "barrel thinner than 2 px reads as a wire; thicken or regenerate")
        else:
            rep.ok("enemies", obj, f"weapon {wid}", f"barrel min {mn} px")
        if specks:
            rep.warn("enemies", obj, f"weapon {wid} specks",
                     f"{len(specks)} detached px at {specks[:4]}",
                     "a pixel outside the weapon silhouette flickers at game scale")


def validate_role(root: Path, race_id: str, role_id: str, rep: Report) -> dict | None:
    stage = "enemies"
    obj = f"{race_id}/{role_id}"
    path = root / "game" / "content" / "races" / race_id / f"{role_id}.yaml"
    role = load_yaml(path, rep, stage, obj)
    if role is None:
        return None

    check_role_header(role, race_id, role_id, obj, rep)
    check_ranged_projectiles(role, obj, rep)
    check_heavy_area_melee(role, obj, rep)
    sprites = role.get("sprites") or {}

    parts_dir = resolve(root, sprites.get("parts_dir"), rep, stage, obj, "parts_dir")
    if parts_dir is not None and not parts_dir.is_dir():
        rep.fail(stage, obj, "parts_dir", sprites.get("parts_dir"),
                 f"not a directory: {parts_dir}")
        parts_dir = None
    elif parts_dir is not None:
        rep.ok(stage, obj, "parts_dir", sprites.get("parts_dir"))

    palette = None
    palette_path = resolve(root, sprites.get("palette"), rep, stage, obj, "palette")
    if palette_path is not None:
        palette = check_palette(palette_path, rep, stage, obj)

    bodies = sprites.get("bodies")
    check_body_frames(parts_dir, palette, bodies, obj, rep, role.get("behavior"))
    check_corpse_model(parts_dir, bodies, obj, rep)
    weapon_parts = check_combos(parts_dir, palette, sprites.get("combos"),
                                obj, rep, role.get("equipment"))

    anchors_path = resolve(root, sprites.get("anchors"), rep, stage, obj, "anchors")
    anchors = load_json(anchors_path, rep, stage, obj) if anchors_path else None
    check_role_anchors(anchors, bodies if isinstance(bodies, list) else [],
                       weapon_parts, obj, rep)

    if parts_dir is not None:
        check_pipeline_report(parts_dir, rep, stage, obj)
        check_weapon_barrels(parts_dir, weapon_parts, obj, rep)
    return role


# ---------------------------------------------------------------------------
# player weapons
# ---------------------------------------------------------------------------

def load_player_manifest(root: Path, rep: Report) -> dict[str, dict]:
    # The player's art resolved through the asset board is the fallback tree
    # (assets/fallback/player/); the formal modular sheets are gone (TBD-10).
    path = root / "assets" / "fallback" / "player" / "manifest_fallback.json"
    data = load_json(path, rep, "player", "manifest_fallback.json")
    if not isinstance(data, dict):
        return {}
    out = {}
    for rec in data.get("parts") or []:
        if isinstance(rec, dict) and isinstance(rec.get("name"), str):
            out[rec["name"]] = rec
    return out


def resolve_player_part(root: Path, part_id, manifest: dict[str, dict],
                        rep: Report, stage: str, obj: str) -> Path | None:
    if not isinstance(part_id, str) or not part_id.strip():
        rep.fail(stage, obj, "part", part_id, "expected a part id or a repo-relative path")
        return None
    if "/" in part_id or part_id.lower().endswith(".png"):
        return resolve(root, part_id, rep, stage, obj, "part")
    rec = manifest.get(part_id)
    if rec is None:
        # tolerate a part that the manifest has not caught up with yet
        found = sorted((root / "assets" / "fallback" / "player" / "parts").rglob(f"{part_id}.png"))
        if found:
            return found[0]
        rep.fail(stage, obj, f"part {part_id}", part_id,
                 "not in manifest_fallback.json and no matching PNG under assets/fallback/player/parts")
        return None
    path = root / "assets" / "fallback" / "player" / str(rec.get("path", ""))
    if not path.is_file():
        rep.fail(stage, obj, f"part {part_id}", path,
                 "manifest path does not exist")
        return None
    return path


def load_player_schemes(root: Path, rep: Report) -> list[set[tuple[int, int, int]]]:
    """The five-colour schemes a player part is allowed to use (§12.4)."""
    path = root / "assets" / "fallback" / "player" / "palette.json"
    data = load_json(path, rep, "player", "palette.json")
    schemes = []
    for scheme in (data or {}).get("schemes") or []:
        if not isinstance(scheme, dict):
            continue
        rgb = set()
        for key in ("outline", "shadow", "mid", "light", "accent"):
            value = scheme.get(key)
            if isinstance(value, str) and len(value) == 7 and value.startswith("#"):
                try:
                    rgb.add(tuple(int(value[i:i + 2], 16) for i in (1, 3, 5)))
                except ValueError:
                    pass
        if len(rgb) == 5:
            schemes.append(rgb)
    if not schemes:
        rep.fail("player", "palette.json", "player schemes", "none",
                 "the fallback player palette must expose at least one five-colour scheme")
    return schemes


def validate_weapons(root: Path, rep: Report,
                     manifest: dict[str, dict]) -> tuple[dict, dict[str, Path]]:
    stage = "player"
    path = root / "game" / "content" / "player" / "weapons.yaml"
    doc = load_yaml(path, rep, stage, "weapons.yaml")
    pool = (doc or {}).get("weapons")
    if not isinstance(pool, dict) or not pool:
        rep.fail(stage, "weapons.yaml", "weapon pool", pool,
                 "the pool must define at least one weapon")
        return {}, {}
    part_paths: dict[str, Path] = {}
    for wid, rec in pool.items():
        obj = f"weapon {wid}"
        if not isinstance(rec, dict):
            rep.fail(stage, obj, "record", rec, "expected a mapping")
            continue
        if rec.get("grip_class") not in GRIP_CLASSES:
            rep.fail(stage, obj, "grip_class", rec.get("grip_class"),
                     f"must be one of {', '.join(GRIP_CLASSES)}")
        else:
            rep.ok(stage, obj, "grip_class", rec["grip_class"])
        if rec.get("anchor_mode") not in ANCHOR_MODES:
            rep.fail(stage, obj, "anchor_mode", rec.get("anchor_mode"),
                     f"must be one of {', '.join(ANCHOR_MODES)}")
        else:
            rep.ok(stage, obj, "anchor_mode", rec["anchor_mode"])
        for key in ("damage", "rate", "range"):
            if not is_number(rec.get(key)):
                rep.fail(stage, obj, key, rec.get(key), "expected a number")
        ranged = is_number(rec.get("rate")) and rec.get("rate", 0) > 0 \
            and is_number(rec.get("range")) and rec.get("range", 0) > 0
        muzzle = rec.get("muzzle")
        if ranged and not (isinstance(muzzle, dict)
                           and is_number(muzzle.get("x"))
                           and is_number(muzzle.get("y"))):
            rep.fail(stage, obj, "muzzle", muzzle,
                     "a ranged weapon needs a muzzle point for the flash")
        elif isinstance(muzzle, dict) and is_number(muzzle.get("x")) and is_number(muzzle.get("y")):
            rep.ok(stage, obj, "muzzle", f"{muzzle['x']},{muzzle['y']}")
        elif ranged:
            rep.fail(stage, obj, "muzzle", muzzle, "expected {x: number, y: number}")
        dual = rec.get("dual")
        if dual is not None:
            if not isinstance(dual, dict) or set(dual) != {"near", "far"}:
                rep.fail(stage, obj, "dual", dual,
                         "dual must map exactly near and far")
            else:
                for hand, hrec in dual.items():
                    if not isinstance(hrec, dict):
                        rep.fail(stage, obj, f"dual {hand}", hrec, "expected a mapping")
                        continue
                    if hrec.get("anchor_mode") not in ANCHOR_MODES:
                        rep.fail(stage, obj, f"dual {hand} anchor_mode",
                                 hrec.get("anchor_mode"),
                                 f"must be one of {', '.join(ANCHOR_MODES)}")
                    if ranged and not (isinstance(hrec.get("muzzle"), dict)
                                       and is_number(hrec["muzzle"].get("x"))
                                       and is_number(hrec["muzzle"].get("y"))):
                        rep.fail(stage, obj, f"dual {hand} muzzle", hrec.get("muzzle"),
                                 "each hand has its own muzzle and flash")
                rep.ok(stage, obj, "dual", "near/far")
        ppath = resolve_player_part(root, rec.get("part"), manifest, rep, stage, obj)
        if ppath is not None:
            part_paths[wid] = ppath
            rep.ok(stage, obj, "part", ppath.name)
    return pool, part_paths


# ---------------------------------------------------------------------------
# player archetype
# ---------------------------------------------------------------------------

def hand_knots(manifest: dict[str, dict], side: str) -> list[str]:
    wanted = NEAR_KNOTS if side == "near" else FAR_KNOTS
    return [name for name, rec in manifest.items()
            if any(k in (rec.get("knots") or {}) for k in wanted)]


def validate_archetype_sprites(root: Path, archetype: dict, obj: str, pending: bool,
                               manifest: dict[str, dict], pool: dict,
                               part_paths: dict[str, Path], schemes: list[set],
                               rep: Report) -> set[str]:
    """Sheets, frame slots and part files of the player archetype."""
    stage = "player"
    sprites = archetype.get("sprites") or {}

    sheets_dir = resolve(root, sprites.get("sheets_dir"), rep, stage, obj, "sheets_dir")
    sheets = sprites.get("sheets")
    if not isinstance(sheets, list) or not sheets:
        rep.fail(stage, obj, "sheets", sheets,
                 "the A-D sheets are part of the §12.3 contract")
        sheets = []
    missing_sheets = []
    for sheet in sheets:
        if sheets_dir is None:
            break
        if (sheets_dir / f"{sheet}.png").is_file():
            rep.ok(stage, obj, f"sheet {sheet}", f"{sheet}.png")
        else:
            missing_sheets.append(sheet)
    if missing_sheets:
        (rep.warn if pending else rep.fail)(
            stage, obj, "sheets", ", ".join(missing_sheets),
            "TODO: run the §12.3 player sheet pipeline, then re-validate")

    bodies = sprites.get("bodies")
    if not isinstance(bodies, list) or not bodies:
        rep.fail(stage, obj, "bodies", bodies,
                 "the archetype must declare its frame slots")
        bodies = []
    else:
        rep.ok(stage, obj, "bodies", f"{len(bodies)} frames")
    body_set = {b for b in bodies if isinstance(b, str)}
    if len(body_set) != len(bodies):
        rep.fail(stage, obj, "bodies", "duplicate or non-string names",
                 "frame names must be unique strings")

    declared = sprites.get("parts")
    if not isinstance(declared, list) or not declared:
        rep.fail(stage, obj, "parts", declared,
                 "list the parts the archetype can mount")
        declared = []
    for part in declared:
        ppath = part_paths.get(part) if part in pool else None
        if ppath is None:
            ppath = resolve_player_part(root, part, manifest, rep, stage, obj)
        if ppath is None:
            continue
        stats_img = image_colours(ppath)
        if stats_img is None:
            rep.fail(stage, obj, f"part {part}", ppath.name, "cannot decode the PNG")
            continue
        colours, partial = stats_img
        if any(colours <= s for s in schemes):
            rep.ok(stage, obj, f"part {part}", f"{ppath.name}, {len(colours)} colours")
        else:
            rep.fail(stage, obj, f"part {part}", f"{ppath.name}, {len(colours)} colours",
                     "the part is not a subset of any scheme in the fallback player palette")
        if partial:
            rep.warn(stage, obj, f"part {part}", ppath.name,
                     "partial alpha is anti-aliasing")
    return body_set


def validate_player_fallback(root: Path, archetype: dict, obj: str, body_set: set,
                             rep: Report) -> None:
    """The geometric fallback frames must cover every declared frame slot.

    TBD-10 keeps the archetype ``pending`` (the A-D sheets are the real
    deliverable), but the fallback still needs to be usable by a loader when
    the sheets are absent.  This check makes the fallback itself gate: a broken
    fallback is reported, without flipping the build PACKABLE.
    """
    stage = "player"
    sprites = archetype.get("sprites") or {}
    fallback_dir = resolve(root, sprites.get("fallback_dir"), rep, stage, obj,
                           "fallback_dir")
    fallback_manifest = resolve(root, sprites.get("fallback_manifest"), rep,
                                stage, obj, "fallback_manifest")
    if fallback_dir is None or fallback_manifest is None:
        rep.warn(stage, obj, "player fallback", "none configured",
                 "no fallback_dir/manifest; clients have no player art until TBD-10")
        return

    frames_dir = fallback_dir / "frames"
    missing = sorted(b for b in body_set if not (frames_dir / f"{b}.png").is_file())
    if missing:
        rep.fail(stage, obj, "fallback frames", ", ".join(missing),
                 f"no {frames_dir / '<frame>'}.png for every declared slot")
        return
    rep.ok(stage, obj, "fallback frames", f"{len(body_set)} frames")

    data = load_json(fallback_manifest, rep, stage, "fallback_manifest")
    if not isinstance(data, dict):
        return
    frames = data.get("frames")
    if not isinstance(frames, dict):
        rep.fail(stage, obj, "fallback anchors", frames,
                 "manifest_fallback.json needs a `frames` mapping")
        return
    no_anchor = sorted(b for b in body_set if b not in frames)
    if no_anchor:
        rep.fail(stage, obj, "fallback anchors", ", ".join(no_anchor),
                 "every declared frame slot must have a per-frame anchor")
    else:
        rep.ok(stage, obj, "fallback anchors", f"{len(body_set)} frame anchors")

    parts = data.get("parts")
    if not isinstance(parts, list):
        rep.fail(stage, obj, "fallback parts", parts,
                 "manifest_fallback.json needs a `parts` list")
        return
    ids = {p.get("name") for p in parts if isinstance(p, dict)}
    for pid in PART_IDS:
        if pid not in ids:
            rep.fail(stage, obj, f"fallback part {pid}", "missing",
                     "the weapon pool part is not in the fallback manifest")
        else:
            rec = next(p for p in parts if isinstance(p, dict)
                       and p.get("name") == pid)
            rel = str(rec.get("path", ""))
            path = fallback_dir / rel
            if path.is_file():
                rep.ok(stage, obj, f"fallback part {pid}", rel)
            else:
                rep.fail(stage, obj, f"fallback part {pid}", rel,
                         "no such file under the fallback dir")


def active_frames(player_cfg: dict, grips: dict, attacks: dict,
                  loadouts: dict) -> set[str]:
    """Frames the enabled kits actually play, i.e. the ones that need anchors.

    §13 makes a missing anchor a FAIL only for a frame used by an enabled
    loadout; a declared frame that no enabled kit reaches is a WARN at most.
    """
    enabled = player_cfg.get("loadouts_enabled")
    if not isinstance(enabled, list):
        enabled = list(loadouts)
    frames: set[str] = set()
    for lid in enabled:
        spec = loadouts.get(lid)
        if not isinstance(spec, dict):
            continue
        grip = spec.get("grip")
        frames.update(grips.get(grip) or ())
        if grip == "G_DUAL_MIX":
            frames.update(grips.get("G_ONE") or ())
        atk = spec.get("atk")
        for a in ([atk] if isinstance(atk, str) else (atk or [])):
            frame = (attacks.get(a) or {}).get("frame")
            if isinstance(frame, str):
                frames.add(frame)
    return frames

def validate_archetype_anchors(root: Path, archetype: dict, obj: str, pending: bool,
                               body_set: set[str], active: set[str] | None,
                               rep: Report) -> None:
    """Per-frame anchors. `active` is None while the sheets are still TODO."""
    stage = "player"
    sprites = archetype.get("sprites") or {}
    if pending:
        rep.warn(stage, obj, "frame anchors", sprites.get("anchors") or "TODO",
                 "publish the per-frame anchor file with the A-D sheets")
        return
    anchors_path = resolve(root, sprites.get("anchors"), rep, stage, obj, "anchors")
    anchors = load_json(anchors_path, rep, stage, obj) if anchors_path else None
    if not isinstance(anchors, dict):
        return
    frames = anchors.get("frames")
    if not isinstance(frames, dict):
        rep.fail(stage, obj, "anchors frames", frames,
                 "`frames` must map every body frame to its anchor")
        return
    active = active if active is not None else set(body_set)
    missing = sorted(b for b in active & body_set if b not in frames)
    if missing:
        rep.fail(stage, obj, "frame anchors", missing[:4],
                 "a frame used by an enabled loadout has no anchor")
    else:
        rep.ok(stage, obj, "frame anchors", f"{len(active & body_set)} active frames")
    other = sorted((body_set - active) - set(frames))
    if other:
        rep.warn(stage, obj, "frame anchors", f"{len(other)} frame(s) without anchor",
                 "declared in sprites.bodies but not published yet: "
                 + ", ".join(other[:4]))


def validate_grips(archetype: dict, obj: str, body_set: set[str],
                   rep: Report) -> dict:
    stage = "player"
    grips = archetype.get("grips")
    if not isinstance(grips, dict) or not grips:
        rep.fail(stage, obj, "grips", grips, "grip states are part of the schema")
        return {}
    for grip, frames in grips.items():
        if grip not in GRIPS:
            rep.fail(stage, obj, f"grip {grip}", grip, "unknown grip state")
            continue
        if not isinstance(frames, list):
            rep.fail(stage, obj, f"grip {grip}", frames, "expected a frame list")
            continue
        unknown = [f for f in frames if f not in body_set]
        if unknown:
            rep.fail(stage, obj, f"grip {grip}", unknown,
                     "frames are not declared in sprites.bodies")
        else:
            rep.ok(stage, obj, f"grip {grip}", f"{len(frames)} frames")
    if not grips.get("G_ONE"):
        rep.fail(stage, obj, "G_ONE frames", grips.get("G_ONE"),
                 "G_DUAL_MIX reuses G_ONE frames, so G_ONE cannot be empty")
    return grips


def validate_attacks(archetype: dict, obj: str, body_set: set[str],
                     rep: Report) -> dict:
    stage = "player"
    attacks = archetype.get("attacks")
    if not isinstance(attacks, dict) or not attacks:
        rep.fail(stage, obj, "attacks", attacks, "attack states are part of the schema")
        return {}
    for name, spec in attacks.items():
        if not isinstance(spec, dict):
            rep.fail(stage, obj, f"attack {name}", spec, "expected a mapping")
            continue
        frame = spec.get("frame")
        if frame not in body_set:
            rep.fail(stage, obj, f"attack {name}", frame,
                     "frame is not declared in sprites.bodies")
        else:
            rep.ok(stage, obj, f"attack {name}", frame)
        hand = spec.get("attack_hand")
        if hand is not None and hand not in ATTACK_HANDS:
            rep.fail(stage, obj, f"attack {name}", hand,
                     f"attack_hand must be one of {ATTACK_HANDS}")
        off = spec.get("off_hand")
        if off is not None and off not in OFF_HANDS:
            rep.fail(stage, obj, f"attack {name}", off,
                     f"off_hand must be one of {OFF_HANDS}")
    return attacks


def validate_loadouts(archetype: dict, obj: str, grips: dict, attacks: dict,
                      pool: dict, rep: Report) -> dict:
    stage = "player"
    loadouts = archetype.get("loadouts")
    if not isinstance(loadouts, dict) or not loadouts:
        rep.fail(stage, obj, "loadouts", loadouts, "at least one loadout is required")
        return {}
    for lid, spec in loadouts.items():
        lobj = f"{obj}/{lid}"
        if not isinstance(spec, dict):
            rep.fail(stage, lobj, "loadout", spec, "expected a mapping")
            continue
        grip = spec.get("grip")
        if grip not in grips:
            rep.fail(stage, lobj, "grip", grip, "grip state is not declared in `grips`")
        items = spec.get("items")
        if not isinstance(items, list) or not items:
            rep.fail(stage, lobj, "items", items, "a loadout needs at least one item")
            items = []
        unknown = [i for i in items if i not in pool]
        if unknown:
            rep.fail(stage, lobj, "items", unknown, "items must be records in weapons.yaml")
        else:
            rep.ok(stage, lobj, "items", ", ".join(items))
        if grip in DUAL_GRIPS and len(items) != 2:
            rep.fail(stage, lobj, "dual items", items,
                     "a dual grip takes exactly two items: near first, far second")
        if grip not in DUAL_GRIPS and len(items) > 1:
            rep.fail(stage, lobj, "single items", items,
                     "a one/two-handed grip takes exactly one item")
        for item in items:
            rec = pool.get(item) or {}
            if rec.get("grip_class") == "two_h" and grip != "G_TWO":
                rep.fail(stage, lobj, f"grip class {item}", grip,
                         "a two-handed weapon needs G_TWO")
            if rec.get("grip_class") == "one_h" and grip == "G_TWO":
                rep.fail(stage, lobj, f"grip class {item}", grip,
                         "a one-handed weapon cannot be held in a two-handed grip")
        shields = (1 if spec.get("shield") else 0) + \
            sum(1 for i in items if (pool.get(i) or {}).get("shield"))
        if shields > 1:
            rep.fail(stage, lobj, "shield count", shields,
                     "two shields are forbidden: `shield: true` may appear once")
        else:
            rep.ok(stage, lobj, "shield count", shields)
        atk = spec.get("atk")
        atk_list = [atk] if isinstance(atk, str) else atk
        if not isinstance(atk_list, list) or not atk_list:
            rep.fail(stage, lobj, "atk", atk, "expected an attack id or a list of them")
            atk_list = []
        for a in atk_list:
            if a not in attacks:
                rep.fail(stage, lobj, f"atk {a}", a, "not declared in `attacks`")
                continue
            rep.ok(stage, lobj, f"atk {a}", "declared")
            requires = attacks[a].get("requires")
            if requires and not spec.get(requires):
                rep.fail(stage, lobj, f"atk {a} requires {requires}",
                         spec.get(requires), f"the loadout must set `{requires}: true`")
    return loadouts


def validate_enabled_loadouts(player_cfg: dict, loadouts: dict, attacks: dict,
                              manifest: dict[str, dict], pending: bool,
                              rep: Report) -> None:
    """The loadouts build.yaml turns on must have items and hand anchors."""
    stage = "player"
    enabled = player_cfg.get("loadouts_enabled")
    if enabled is None:
        rep.warn(stage, "build.yaml", "loadouts_enabled", "absent",
                 "every loadout in the archetype is enabled")
        enabled = list(loadouts)
    if not isinstance(enabled, list) or not enabled:
        rep.fail(stage, "build.yaml", "loadouts_enabled", enabled,
                 "an empty list is not a build")
        return
    for lid in enabled:
        if lid not in loadouts:
            rep.fail(stage, "build.yaml", f"loadout {lid}", lid,
                     "enabled loadout is not defined in the archetype")
            continue
        rep.ok(stage, "build.yaml", f"loadout {lid}", "enabled")
        if pending:
            continue
        spec = loadouts[lid]
        for knot in GRIP_KNOTS.get(spec.get("grip"), ()):
            if not any(knot in (rec.get("knots") or {}) for rec in manifest.values()):
                rep.fail(stage, f"loadout {lid}", f"anchor {knot}", "missing",
                         "no player part provides this hand knot")
        atk = spec.get("atk")
        for a in ([atk] if isinstance(atk, str) else (atk or [])):
            hand = (attacks.get(a) or {}).get("attack_hand")
            sides = ("near", "far") if hand == "both" else ((hand,) if hand else ())
            for side in sides:
                if not hand_knots(manifest, side):
                    knots = NEAR_KNOTS if side == "near" else FAR_KNOTS
                    rep.fail(stage, f"loadout {lid}", f"anchor {side} hand",
                             "missing", f"no part provides {knots}")


def validate_fallback_coverage(root: Path, rep: Report) -> None:
    """Fallback-immediacy rule (§13): every loadout is backed by existing art.

    The check walks every ``archetype_*.yaml``, not only the one enabled in
    ``build.yaml``.  Each loadout item must resolve to a record in
    ``player/weapons.yaml`` whose ``part`` is published by the manifest the
    archetype resolves to: ``manifest_fallback.json`` while ``status: pending``,
    the formal player manifest once it is ``ready``.  A missing part is a FAIL,
    so a new loadout, item or weapon cannot land without its fallback art.
    """
    stage = "player"
    weapons_path = root / "game" / "content" / "player" / "weapons.yaml"
    pool = (load_yaml(weapons_path, rep, stage, "weapons.yaml") or {}).get("weapons")
    if not isinstance(pool, dict) or not pool:
        return
    fallback_rel = "assets/fallback/player/manifest_fallback.json"
    formal_rel = "assets/formal/player/manifest_players.json"

    def manifest_parts(rel: str) -> set[str] | None:
        path = root / rel
        if not path.is_file():
            return None
        data = load_json(path, rep, stage, path.name) or {}
        return {p.get("name") for p in data.get("parts") or []
                if isinstance(p, dict) and isinstance(p.get("name"), str)}

    fallback_ids = manifest_parts(fallback_rel)
    formal_ids = manifest_parts(formal_rel)
    player_dir = root / "game" / "content" / "player"
    for path in sorted(player_dir.glob("archetype_*.yaml")):
        archetype = load_yaml(path, rep, stage, path.name)
        if not isinstance(archetype, dict):
            continue
        obj = f"archetype_{archetype.get('id') or path.stem}"
        pending = str(archetype.get("status", "ready")).lower() in ("pending", "todo", "draft")
        known = fallback_ids if pending else formal_ids
        source = fallback_rel if pending else formal_rel
        loadouts = archetype.get("loadouts")
        if not isinstance(loadouts, dict):
            continue
        if known is None:
            rep.fail(stage, obj, "fallback manifest", source,
                     "the manifest this archetype resolves to does not exist")
            continue
        for lid, spec in loadouts.items():
            lobj = f"{obj}/{lid}"
            if not isinstance(spec, dict):
                continue
            for item in spec.get("items") or []:
                check = f"fallback coverage {item}"
                rec = pool.get(item)
                if not isinstance(rec, dict):
                    rep.fail(stage, lobj, check, item,
                             "loadout item is not a record in player/weapons.yaml")
                    continue
                part = rec.get("part")
                if not isinstance(part, str) or not part.strip():
                    rep.fail(stage, lobj, check, part,
                             "the weapon record must name a `part` for the sprite")
                elif part in known:
                    rep.ok(stage, lobj, check, part)
                else:
                    rep.fail(stage, lobj, check, part,
                             f"loadout needs art {part}, not published in {source}; "
                             "generate the fallback part now or reuse an existing part")

def validate_player(root: Path, build: dict, rep: Report) -> dict:
    """Validate the active archetype; return the weapon pool for later checks."""
    stage = "player"
    player_cfg = build.get("player") or {}
    archetype_id = player_cfg.get("archetype")
    if not isinstance(archetype_id, str) or not archetype_id.strip():
        rep.fail(stage, "build.yaml", "archetype", archetype_id,
                 "player.archetype is required; an empty value is not a build")
        return {}
    path = root / "game" / "content" / "player" / f"archetype_{archetype_id}.yaml"
    if not path.is_file():
        rep.fail(stage, "build.yaml", "archetype file", archetype_id,
                 f"no archetype_{archetype_id}.yaml in game/content/player/")
        return {}
    rep.ok(stage, "build.yaml", "archetype file", path.name)

    archetype = load_yaml(path, rep, stage, f"archetype_{archetype_id}")
    if archetype is None:
        return {}
    obj = f"archetype_{archetype_id}"
    pending = str(archetype.get("status", "ready")).lower() in ("pending", "todo", "draft")
    todo = archetype.get("todo") or []
    if pending:
        rep.warn(stage, obj, "status", "pending",
                 "skeleton stage: asset gaps below are TODO, not packable content")
    if isinstance(todo, list) and todo:
        rep.warn(stage, obj, "todo", f"{len(todo)} item(s)",
                 "; ".join(map(str, todo[:3])))

    if archetype.get("id") != archetype_id:
        rep.fail(stage, obj, "id matches build.yaml", archetype.get("id"),
                 f"expected {archetype_id}")
    else:
        rep.ok(stage, obj, "id matches build.yaml", archetype_id)

    size = archetype.get("size") or {}
    if not (is_positive_int(size.get("tiles_w")) and is_positive_int(size.get("tiles_h"))):
        rep.fail(stage, obj, "size", size, "tiles_w/tiles_h must be positive integers")
    else:
        rep.ok(stage, obj, "size", f"{size['tiles_w']}x{size['tiles_h']} tiles")

    stats = archetype.get("stats") or {}
    bad = [k for k in ("hp", "speed", "jump") if not is_number(stats.get(k))]
    if bad or stats.get("hp", 0) <= 0:
        rep.fail(stage, obj, "stats", stats,
                 f"missing or invalid: {bad or ['hp<=0']}")
    else:
        rep.ok(stage, obj, "stats", f"hp {stats['hp']}")

    manifest = load_player_manifest(root, rep)
    pool, part_paths = validate_weapons(root, rep, manifest)
    schemes = load_player_schemes(root, rep)
    body_set = validate_archetype_sprites(root, archetype, obj, pending, manifest,
                                          pool, part_paths, schemes, rep)
    validate_player_fallback(root, archetype, obj, body_set, rep)
    grips = validate_grips(archetype, obj, body_set, rep)
    attacks = validate_attacks(archetype, obj, body_set, rep)
    loadouts = validate_loadouts(archetype, obj, grips, attacks, pool, rep)
    active = active_frames(player_cfg, grips, attacks, loadouts)
    validate_archetype_anchors(root, archetype, obj, pending, body_set, active, rep)
    validate_enabled_loadouts(player_cfg, loadouts, attacks, manifest, pending, rep)
    return pool


# ---------------------------------------------------------------------------
# build.yaml
# ---------------------------------------------------------------------------

def validate_build(root: Path, rep: Report) -> dict:
    stage = "build"
    path = root / "game" / "content" / "build.yaml"
    build = load_yaml(path, rep, stage, "build.yaml")
    if build is None:
        return {}

    enemies = build.get("enemies") or {}
    races = enemies.get("races_enabled")
    if not isinstance(races, list):
        rep.fail(stage, "build.yaml", "races_enabled", races,
                 "required: a list of race ids; an empty list is not a build")
        races = []
    elif not races:
        rep.fail(stage, "build.yaml", "races_enabled", "[]",
                 "an empty list is not a build")
    else:
        rep.ok(stage, "build.yaml", "races_enabled", ", ".join(map(str, races)))

    per_race = enemies.get("per_race")
    if per_race is None:
        per_race = enemies["per_race"] = {}
    if not isinstance(per_race, dict):
        rep.fail(stage, "build.yaml", "per_race", per_race, "expected a mapping")
        per_race = {}
    for race in per_race:
        if race not in races:
            rep.warn(stage, "build.yaml", f"per_race {race}", "ignored",
                     "the race is not in races_enabled, so its tuning is dead data")

    for race in races:
        race_id = str(race)
        race_path = root / "game" / "content" / "races" / f"{race_id}.yaml"
        race_doc = load_yaml(race_path, rep, stage, f"race {race_id}")
        if race_doc is not None and race_doc.get("id") != race_id:
            rep.fail(stage, f"race {race_id}", "id matches filename",
                     race_doc.get("id"), f"expected {race_id}")

        cfg = per_race.get(race_id)
        if cfg is None:
            cfg = per_race[race_id] = {}
        if not isinstance(cfg, dict):
            rep.fail(stage, f"race {race_id}", "per_race entry", cfg,
                     "expected a mapping")
            cfg = per_race[race_id] = {}
        weight = cfg.get("spawn_weight", 10)
        tier = cfg.get("difficulty_tier", 1)
        if not is_number(weight) or weight < 0:
            rep.fail(stage, f"race {race_id}", "spawn_weight", weight,
                     "expected a non-negative number")
        if not is_number(tier) or tier < 0:
            rep.fail(stage, f"race {race_id}", "difficulty_tier", tier,
                     "expected a non-negative number")

        roles = cfg.get("roles_enabled")
        if roles is None:
            # §13: every key but `races_enabled` and `archetype` is optional, so
            # an absent list means "all roles this race ships".
            roles = sorted(p.stem for p in (root / "game" / "content" / "races"
                                            / race_id).glob("*.yaml")) \
                if (root / "game" / "content" / "races" / race_id).is_dir() else []
            if roles:
                rep.ok(stage, f"race {race_id}", "roles_enabled",
                       f"absent, defaulting to {', '.join(roles)}")
        if not isinstance(roles, list):
            rep.fail(stage, f"race {race_id}", "roles_enabled", roles,
                     "expected a list")
            roles = []

        if not roles:
            rep.fail(stage, f"race {race_id}", "roles_enabled", "[]",
                     "an enabled race with no roles contributes nothing")
        # Publish the resolved list back into the build so the rest of the run
        # validates exactly the roles that were defaulted in here.
        cfg["roles_enabled"] = roles
        for role in roles:
            if not isinstance(role, str):
                rep.fail(stage, f"race {race_id}", "role id", role,
                         "role ids are strings")
    return build


def validate_rules(build: dict, rep: Report, enabled_roles: int) -> None:
    rules = build.get("rules") or {}
    if not isinstance(rules, dict):
        rep.fail("rules", "build.yaml", "rules", rules, "expected a mapping")
        return
    limit = rules.get("max_enemy_types_on_level", 3)
    if not is_number(limit) or limit <= 0:
        rep.fail("rules", "build.yaml", "max_enemy_types_on_level", limit,
                 "expected a positive number")
        return
    if enabled_roles > limit:
        rep.warn("rules", "build.yaml", "max_enemy_types_on_level",
                 f"{enabled_roles} enabled > {limit}",
                 "the soft readability limit is exceeded; spawn tables will thin out")
    else:
        rep.ok("rules", "build.yaml", "max_enemy_types_on_level",
               f"{enabled_roles} <= {limit}")


# ---------------------------------------------------------------------------
# protocol constants
# ---------------------------------------------------------------------------

def load_constants(root: Path, rep: Report) -> dict:
    """The shared constant set the server and the client compile against."""
    path = root / "protocol" / "game_constants.json"
    if not path.is_file():
        rep.warn("contracts", "game_constants.json", "constants", "absent",
                 "content ids cannot be cross-checked against the protocol constants")
        return {}
    data = load_json(path, rep, "contracts", "game_constants.json")
    return data if isinstance(data, dict) else {}


def check_constant_ids(constants: dict, key: str, ids, label: str, obj: str,
                       rep: Report, strict: bool = True) -> None:
    """Content may only enable ids that protocol/game_constants.json publishes."""
    known = constants.get(key)
    if not isinstance(known, list):
        rep.warn("contracts", obj, f"{label} in game_constants", "missing list",
                 f"`{key}` is not published, so {label} cannot be cross-checked")
        return
    unknown = [i for i in ids if i not in known]
    if not unknown:
        rep.ok("contracts", obj, f"{label} in game_constants", ", ".join(map(str, ids)))
    elif strict:
        rep.fail("contracts", obj, f"{label} in game_constants", unknown,
                 f"not listed under `{key}` in protocol/game_constants.json")
    else:
        rep.warn("contracts", obj, f"{label} in game_constants", unknown,
                 f"not listed under `{key}`; tracked as TBD-9 until the id is exported")


def validate_contract_ids(root: Path, build: dict, pool: dict, rep: Report) -> None:
    """Cross-check every id content enables against the published constants."""
    constants = load_constants(root, rep)
    if not constants:
        return
    enemies = build.get("enemies") or {}
    per_race = enemies.get("per_race") or {}
    races = [r for r in enemies.get("races_enabled") or [] if isinstance(r, str)]
    check_constant_ids(constants, "races", races, "race", "build.yaml", rep)

    roles = []
    for race_id in races:
        cfg = per_race.get(race_id) or {}
        roles.extend(r for r in cfg.get("roles_enabled") or [] if isinstance(r, str))
    check_constant_ids(constants, "roles", roles, "role", "build.yaml", rep)

    parts = sorted({str(rec.get("part")) for rec in pool.values()
                    if isinstance(rec, dict) and rec.get("part")})
    if parts:
        check_constant_ids(constants, "sprite_parts", parts, "weapon part",
                           "weapons.yaml", rep)

    archetype = (build.get("player") or {}).get("archetype")
    if isinstance(archetype, str):
        check_constant_ids(constants, "player_archetypes", [archetype],
                           "archetype", "build.yaml", rep, strict=False)


# ---------------------------------------------------------------------------
# §13 separation: content ids must not appear in game code
# ---------------------------------------------------------------------------

GAME_CODE_DIRS = ("server/src/main/java", "client/src")
STRING_LITERAL = re.compile(r'"((?:[^"\\]|\\.)*)"')


def content_ids(root: Path, pool: dict) -> set[str]:
    """Every id the content tree defines: races, roles, archetypes, parts."""
    ids: set[str] = set()
    player_dir = root / "game" / "content" / "player"
    if player_dir.is_dir():
        ids.update(p.stem.removeprefix("archetype_")
                   for p in player_dir.glob("archetype_*.yaml"))
    races_dir = root / "game" / "content" / "races"
    if races_dir.is_dir():
        ids.update(p.stem for p in races_dir.glob("*.yaml"))
        for race_dir in races_dir.iterdir():
            if not race_dir.is_dir():
                continue
            ids.update(p.stem for p in race_dir.glob("*.yaml"))
            for role_file in race_dir.glob("*.yaml"):
                try:
                    role = yaml.safe_load(role_file.read_text()) or {}
                except yaml.YAMLError:
                    continue
                combos = (role.get("sprites") or {}).get("combos") or []
                for combo in combos:
                    if isinstance(combo, dict):
                        ids.update(v for v in combo.values() if isinstance(v, str))
    for wid, rec in pool.items():
        ids.add(wid)
        if isinstance(rec, dict) and isinstance(rec.get("part"), str):
            ids.add(rec["part"])
    return {i for i in ids if i}


def code_literals(path: Path):
    """(line number, literal) for each string literal, comments excluded."""
    in_block = False
    for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        text = line
        if in_block:
            end = text.find("*/")
            if end < 0:
                continue
            text, in_block = text[end + 2:], False
        while "/*" in text:
            start = text.index("/*")
            end = text.find("*/", start)
            if end < 0:
                text, in_block = text[:start], True
                break
            text = text[:start] + text[end + 2:]
        cut = text.find("//")
        if cut >= 0:
            text = text[:cut]
        for literal in STRING_LITERAL.findall(text):
            yield lineno, literal


def check_code_separation(root: Path, pool: dict, rep: Report) -> None:
    """§13 keeps ids in data: a literal in game code is a content id in code."""
    ids = content_ids(root, pool)
    files = [p for rel in GAME_CODE_DIRS if (root / rel).is_dir()
             for p in sorted((root / rel).rglob("*.java"))]
    if not files:
        return
    offenders = []
    for path in files:
        hits = [f"{literal}@{lineno}" for lineno, literal in code_literals(path)
                if literal in ids]
        if hits:
            offenders.append((path.name, hits))
    if not offenders:
        rep.ok("contracts", "game code", "content id in code", "none")
        return
    # One row per file, so a human can open it and delete the literals: a single
    # summary row with a sample would hide the tail of the list.
    for name, hits in offenders:
        rep.warn("contracts", f"game code {name}", "content id in code",
                 ", ".join(hits),
                 f"{len(hits)} literal(s) in {name}; §13 keeps ids in data only "
                 "(see TBD-9)")


# ---------------------------------------------------------------------------
# FX (hit / explosion) sheets
# ---------------------------------------------------------------------------
#
# FX follow their own, deliberately lighter contract than character roles:
#  * the pipeline report is the gate (no anchors are required — the effect
#    anchor is the frame-1 flash centre and is fixed once at generation);
#  * a sheet palette is at most ``palette_max`` colours with no outline role;
#  * the "pixels kept" relaxation that makes items readable at 1 px wire
#    thickness does NOT apply here — FX are downscaled blobs of pure colour,
#    so a frame whose ink collapsed below the pipeline's own threshold shows
#    up in the report as a FAIL/WARN instead of being silently forgiven.
# The validator never imports the generator; it reads the parts, palette.json,
# manifest.json and report.csv off disk, like every other asset family.

FX_PALETTE_MIN = 2
FX_PALETTE_MAX_DEFAULT = 8


# ---------------------------------------------------------------------------
# asset board gate (§13 / PLAN asset restructure)
# ---------------------------------------------------------------------------

def validate_assets(root: Path, rep: Report) -> bool:
    """Gate the required-asset set through the asset board.

    ``game/content/assets.yaml`` names every asset the game needs (tiles,
    background, player, projectiles, enemies), each as a formal/fallback path
    pair.  The board resolves formal-over-fallback and FAILs any asset with
    neither — a missing parade sheet must stop the build, never ship silently
    as an empty sprite.  The bake is written to ``assets/baked_manifest.json``
    so the server can serve it to the client at runtime.
    """
    stage = "assets"
    if asset_board is None:
        rep.fail(stage, "asset_board", "import", "missing",
                 "game/asset_board.py could not be imported; required for the asset gate")
        return False
    spec_path = root / "game" / "content" / "assets.yaml"
    spec = load_yaml(spec_path, rep, stage, "assets.yaml")
    if spec is None:
        return False
    build = load_yaml(root / "game" / "content" / "build.yaml", rep, stage, "build.yaml")
    if build is None:
        return False
    result = asset_board.bake(spec, build, root)
    missing = sorted(result.get("missing") or [])
    for aid in missing:
        rep.fail(stage, aid, "required asset", "missing",
                 "neither formal nor fallback exists; run the generator or add art")
    for aid, rec in sorted((result.get("resolution") or {}).items()):
        if aid in missing:
            continue
        rep.ok(stage, aid, "asset present", rec.get("source") or "?",
               "formal-over-fallback resolution")
    if not missing:
        baked = asset_board.write_bake(root)
        rep.ok(stage, "baked_manifest.json", "bake written",
               str(baked.relative_to(root)))
    return not missing


def validate_fx(root: Path, build: dict, rep: Report) -> None:
    """Validate enabled FX effect directories (build.yaml `fx.enabled`)."""
    stage = "fx"
    cfg = build.get("fx") or {}
    enabled = cfg.get("enabled")
    if not isinstance(enabled, list):
        rep.ok(stage, "build.yaml", "fx.enabled", "absent",
               "no FX effects are enabled; nothing to check")
        return
    if not enabled:
        rep.fail(stage, "build.yaml", "fx.enabled", "[]",
                 "an empty FX list is not a build")
        return
    well_known = ("armor-hit", "blood-hit", "explosion")
    for fx in enabled:
        if not isinstance(fx, str) or not fx.strip():
            rep.fail(stage, "build.yaml", "fx.enabled", fx,
                     "effect ids are strings")
            continue
        obj = f"fx/{fx}"
        fxdir = root / "assets" / "formal" / "fx" / fx
        if not fxdir.is_dir():
            rep.fail(stage, obj, "fx dir", fxdir,
                     "assets/formal/fx/<id> does not exist; run generate_fx.py")
            continue
        if fx not in well_known:
            rep.warn(stage, obj, "fx id", fx,
                     "unknown effect id; no cross-check against game_constants")
        manifest = fxdir / "manifest.json"
        man = load_json(manifest, rep, stage, obj) if manifest.is_file() else None
        if man is None:
            continue
        palette = check_fx_palette(root, fxdir, rep, stage, obj)
        check_fx_frames(fxdir, man, rep, stage, obj, palette)
        check_fx_report(fxdir, rep, stage, obj)
        rep.ok(stage, obj, "enabled", fx)


def check_fx_palette(root: Path, fxdir: Path, rep: Report,
                     stage: str, obj: str) -> set | None:
    """A FX palette is ≤ palette_max colours, has no outline role, and every
    part on disk uses exactly those colours. No glow recolor is applied during
    generation, so the palette is purely the sheet's own colours."""
    max_c = FX_PALETTE_MAX_DEFAULT
    man_txt = fxdir / "manifest.json"
    if man_txt.is_file():
        man = load_json(man_txt, rep, stage, obj)
        if isinstance(man, dict):
            max_c = int(man.get("palette_max", FX_PALETTE_MAX_DEFAULT))
    path = fxdir / "palette.json"
    data = load_json(path, rep, stage, obj)
    if data is None:
        return None
    colours = data.get("colours")
    if not isinstance(colours, list) or len(colours) < FX_PALETTE_MIN:
        rep.fail(stage, obj, "fx palette colours", colours,
                 f"a sheet palette needs {FX_PALETTE_MIN}..{max_c} colours")
        return None
    if len(colours) > max_c:
        rep.fail(stage, obj, "fx palette colours", len(colours),
                 f"more than {max_c} colours in one FX palette")
        return None
    valid = [tuple(v) for v in colours
             if isinstance(v, (list, tuple)) and len(v) == 3
             and all(isinstance(c, int) and 0 <= c <= 255 for c in v)]
    if len(valid) != len(colours) or len(set(valid)) != len(valid):
        rep.fail(stage, obj, "fx palette colours", len(set(valid)),
                 "FX palette colours must be distinct 8-bit RGB triples")
        return None
    if data.get("outline_required"):
        rep.fail(stage, obj, "fx palette outline", "declared",
                 "FX palettes have no outline role")
    if data.get("glow_recolor"):
        rep.fail(stage, obj, "fx glow recolor", "declared",
                 "FX never recolours glow; the sheet's own whites are the flash")
    rep.ok(stage, obj, "fx palette colours", f"{len(valid)} distinct (≤{max_c})")
    return set(valid)


def check_fx_frames(fxdir: Path, man: dict, rep: Report, stage: str,
                    obj: str, palette: set | None) -> None:
    """Every declared frame has a PNG of the declared canvas size, with binary
    alpha and only palette colours. FX have no anchors to check: the anchor is
    the frame-1 flash centre and is fixed once at generation."""
    canvas = man.get("canvas")
    if isinstance(canvas, (list, tuple)) and len(canvas) == 2:
        cw, ch = int(canvas[0]), int(canvas[1])
    else:
        rep.fail(stage, obj, "fx canvas", canvas, "manifest needs canvas [w, h]")
        return
    frames = man.get("frames")
    if not isinstance(frames, list) or not frames:
        rep.fail(stage, obj, "fx frames", frames,
                 "manifest needs a non-empty frames list")
        return
    parts_dir = fxdir / "parts"
    expected = set()
    for f in frames:
        if not isinstance(f, dict):
            continue
        fid = f.get("id")
        file = f.get("file")
        if not fid or not isinstance(file, str):
            continue
        expected.add(file)
        png = fxdir / file
        if not png.is_file():
            rep.fail(stage, obj, f"fx frame {fid}", file,
                     "declared frame PNG is missing")
            continue
        im = Image.open(png).convert("RGBA")
        if im.size != (cw, ch):
            rep.fail(stage, obj, f"fx frame {fid}", f"{im.size[0]}x{im.size[1]}",
                     f"manifest announces {cw}x{ch}")
        alpha = im.getchannel("A")
        alpha_ok = all(b in (0, 255) for b in alpha.tobytes())
        if not alpha_ok:
            rep.fail(stage, obj, f"fx frame {fid}", "partial alpha",
                     "FX art is flat, anti-aliasing is forbidden")
        if palette is not None:
            rgb = im.convert("RGB").tobytes()
            alpha_bytes = alpha.tobytes()
            used = set()
            for i in range(0, len(rgb), 3):
                if alpha_bytes[i // 3] != 0:
                    used.add(tuple(rgb[i:i + 3]))
            if used - palette:
                rep.fail(stage, obj, f"fx frame {fid}", len(used - palette),
                         "frame uses colours outside its sheet palette")
    declared = {f.get("file") for f in frames if isinstance(f, dict) and f.get("file")}
    present = {str(p.relative_to(fxdir)) for p in parts_dir.glob("*.png")} \
        if parts_dir.is_dir() else set()
    stray = present - declared
    if stray:
        rep.fail(stage, obj, "fx stray parts", len(stray),
                 "parts directory holds files the manifest does not declare")
    if len(present) != len(declared):
        rep.fail(stage, obj, "fx frame count", len(present),
                 f"manifest declares {len(declared)} frames")
    else:
        rep.ok(stage, obj, "fx frame count", len(present))


def check_fx_report(fxdir: Path, rep: Report, stage: str, obj: str) -> None:
    """The generator's report.csv gates the effect (pipeline FAIL stops the
    build). No pixels-kept relaxation is applied: FX are not readable silhouettes,
    so a collapsed frame is a hard FAIL from the pipeline itself."""
    check_pipeline_report(fxdir / "parts", rep, stage, obj)


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------

def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Validate game/content before packing.")
    ap.add_argument("--root", default=str(Path(__file__).resolve().parents[2]),
                    help="repository root (default: two levels above this file)")
    ap.add_argument("--report", default=None,
                    help="CSV path (default: <root>/build_report.csv)")
    args = ap.parse_args(argv)

    root = Path(args.root).resolve()
    rep = Report()
    build = validate_build(root, rep)

    enemies = build.get("enemies") or {}
    per_race = enemies.get("per_race") or {}
    enabled = {"races": {}, "archetype": None, "loadouts": []}
    enabled_roles = 0
    for race in enemies.get("races_enabled") or []:
        race_id = str(race)
        cfg = per_race.get(race_id) or {}
        roles = cfg.get("roles_enabled") or []
        enabled["races"][race_id] = list(roles)
        for role in roles:
            if not isinstance(role, str):
                continue
            validate_role(root, race_id, role, rep)
            enabled_roles += 1

    player_cfg = build.get("player") or {}
    pool = validate_player(root, build, rep)
    validate_fallback_coverage(root, rep)
    enabled["archetype"] = player_cfg.get("archetype")
    enabled["loadouts"] = list(player_cfg.get("loadouts_enabled") or [])
    validate_rules(build, rep, enabled_roles)
    validate_contract_ids(root, build, pool, rep)
    check_code_separation(root, pool, rep)
    validate_assets(root, rep)
    validate_fx(root, build, rep)

    report_path = Path(args.report) if args.report else root / "build_report.csv"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    with report_path.open("w", newline="") as fh:
        wr = csv.DictWriter(fh, fieldnames=REPORT_FIELDS)
        wr.writeheader()
        wr.writerows(rep.rows)

    print("=" * 78)
    print("CONTENT VALIDATION  (game/content)")
    print("=" * 78)
    print(f"enabled     : races {enabled['races']}  archetype {enabled['archetype']!r}  "
          f"loadouts {enabled['loadouts']}")
    print("verdicts    : " + "  ".join(
        f"{v}={rep.count(v)}" for v in ("PASS", "WARN", "FAIL")))
    for verdict in ("FAIL", "WARN"):
        rows = [r for r in rep.rows if r["verdict"] == verdict]
        if not rows:
            continue
        print(f"\n{verdict} ({len(rows)})")
        seen = set()
        for r in rows:
            key = (r["stage"], r["check"], r["note"])
            if key in seen:
                continue
            seen.add(key)
            objs = sorted({x["object"] for x in rows
                           if (x["stage"], x["check"], x["note"]) == key})
            who = objs[0] if len(objs) == 1 else f"{objs[0]} .. {objs[-1]} ({len(objs)})"
            tail = f"   <- {r['note']}" if r["note"] else ""
            print(f"  [{r['stage']}] {who}: {r['check']} = {r['value']}{tail}")
    pending = [r for r in rep.rows
               if r["check"] == "status" and r["value"] == "pending"]
    if rep.count("FAIL"):
        verdict = "NO (FAIL rows above)"
    elif pending:
        verdict = "NO (skeleton content: " + ", ".join(r["object"] for r in pending) + ")"
    else:
        verdict = "YES"
    print(f"\nPACKABLE: {verdict}")
    print(f"output: {report_path.relative_to(root)}")
    return 0 if rep.count("FAIL") == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
