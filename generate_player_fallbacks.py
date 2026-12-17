#!/usr/bin/env python3
"""Geometric fallback player frames + parts (§12.3 stand-in art).

The desantnik archetype needs four A-D sheets that do not exist yet (TBD-10), so
until that sheet art lands the game can assemble the player from simple
geometric frames.  This generator produces exactly that fallback: 18 frame PNGs
in the 120x140 container, the six weapon-pool parts plus minimal
torso/helmet/backpack, a manifest with per-frame anchors and part knots, a
palette, a report and a preview.  A runtime loader uses it as the shipped player
art; the archetype stays ``status: pending`` and the validator keeps refusing
PACKABLE until real art lands (TBD-10).  The former formal/player tree is
removed, so this fallback set is the only player art until TBD-10.

    python3 generate_player_fallbacks.py

Owns ``assets/fallback/player/`` wholesale (deletes and rewrites it).  Every
frame is drawn as role indices and becomes RGBA only at save time, so the usual
rules hold: no anti-aliasing, at most 5 colours per frame, fully deterministic.
"""

from __future__ import annotations

import csv
import json
import shutil
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "assets" / "fallback" / "player"

TRANSPARENT, OUTLINE, SHADOW, MID, LIGHT, ACCENT = 0, 1, 2, 3, 4, 5
ROLE_KEYS = ("outline", "shadow", "base", "accent", "highlight")

PALETTE_ROLES = ("outline", "shadow", "mid", "light", "accent")

# Frames that intentionally leave the ground (no feet-on-row-120 check).
GROUNDED_EXEMPT = ("jump", "vault", "climb")

# The 18 frame slots the archetype declares (§12.3).
BODY_FRAMES = [
    "idle", "run_1", "run_2", "jump", "fall", "land", "crouch", "crouch_move",
    "vault", "climb", "hurt", "shoot_2H", "shoot_1H", "melee_1H", "melee_2H",
    "shoot_dual", "melee_dual", "bash",
]

# Container contract: feet rest on row 120, canvas is 120x140 (matches the
# historical player container in the removed formal/player tree).
CONTAINER_W, CONTAINER_H, GROUND_Y = 120, 140, 120

# Weapon pool part ids (weapons.yaml `part` -> these manifest ids).
PART_IDS = ["bolt_pistol", "sword", "shield", "lasgun", "bolter", "plasma_gun"]

REPORT: list[dict] = []


def note(stage, obj, check, value, verdict, text=""):
    REPORT.append(dict(stage=stage, object=obj, check=check, value=str(value),
                       verdict=verdict, note=text))


# ---------------------------------------------------------------------------
# Raster primitives on role masks
# ---------------------------------------------------------------------------


def box(rm, role, x0, y0, x1, y1):
    h, w = rm.shape
    x0, x1 = sorted((int(round(x0)), int(round(x1))))
    y0, y1 = sorted((int(round(y0)), int(round(y1))))
    x0, y0 = max(0, x0), max(0, y0)
    x1, y1 = min(w - 1, x1), min(h - 1, y1)
    if x0 <= x1 and y0 <= y1:
        rm[y0:y1 + 1, x0:x1 + 1] = role


def disc(rm, role, cx, cy, r):
    h, w = rm.shape
    for y in range(max(0, int(np.ceil(cy - r))), min(h, int(np.floor(cy + r)) + 1)):
        dy = y - cy
        radicand = r * r - dy * dy
        if radicand < 0:
            continue
        half = radicand ** 0.5
        x0 = max(0, int(np.ceil(cx - half)))
        x1 = min(w - 1, int(np.floor(cx + half)))
        if x0 <= x1:
            rm[y, x0:x1 + 1] = role


def ell(rm, role, cx, cy, rx, ry):
    h, w = rm.shape
    rx, ry = max(0.5, rx), max(0.5, ry)
    for y in range(max(0, int(np.floor(cy - ry))), min(h, int(np.ceil(cy + ry)) + 1)):
        dy = (y - cy) / ry
        for x in range(max(0, int(np.floor(cx - rx))), min(w, int(np.ceil(cx + rx)) + 1)):
            dx = (x - cx) / rx
            if dx * dx + dy * dy <= 1.0:
                rm[y, x] = role


def line(rm, role, x0, y0, x1, y1, width=1):
    x0, y0, x1, y1 = (int(round(v)) for v in (x0, y0, x1, y1))
    width = max(1, int(width))
    dx, dy = abs(x1 - x0), -abs(y1 - y0)
    sx, sy = (1 if x0 < x1 else -1), (1 if y0 < y1 else -1)
    err = dx + dy
    lo = -(width // 2)
    hi = width - 1 + lo
    while True:
        box(rm, role, x0 + lo, y0 + lo, x0 + hi, y0 + hi)
        if x0 == x1 and y0 == y1:
            break
        e2 = 2 * err
        if e2 >= dy:
            err += dy
            x0 += sx
        if e2 <= dx:
            err += dx
            y0 += sy


def outline_ring(rm, role=OUTLINE):
    body = rm > 0
    pad = np.zeros((rm.shape[0] + 2, rm.shape[1] + 2), dtype=bool)
    pad[1:-1, 1:-1] = body
    ring = ~body & (pad[:-2, 1:-1] | pad[2:, 1:-1] | pad[1:-1, :-2]
                    | pad[1:-1, 2:])
    rm[ring] = role


# ---------------------------------------------------------------------------
# Body frames: a standing humanoid in the 120x140 container, feet on row 120.
# Knees: neck + back + hand_r + hand_l, given so the fallback is assemblable.
# ---------------------------------------------------------------------------


def figure_head(rm, cx, cy):
    disc(rm, MID, cx, cy, 7)
    disc(rm, LIGHT, cx - 4, cy - 4, 2)
    box(rm, ACCENT, cx + 4, cy - 2, cx + 5, cy)


def figure_torso(rm, cx, top, bot):
    box(rm, MID, cx - 9, top, cx + 9, bot)
    box(rm, LIGHT, cx - 9, top, cx + 9, top + 1)
    box(rm, SHADOW, cx - 9, bot - 1, cx + 9, bot)


def figure_leg(rm, x0, x1, top, foot=GROUND_Y):
    # `foot` is the target bottom row: the ink is painted to foot - 1 and
    # outline_ring adds the 1 px bottom edge, so the visible silhouette rests
    # exactly on `foot` (default: the container ground row).
    box(rm, MID, x0, top, x1, foot - 1)
    box(rm, SHADOW, x0, foot - 3, x1, foot - 1)


def figure_arm(rm, x0, x1, top, bot, shoulder_raise=0):
    top += shoulder_raise
    box(rm, MID, x0, top, x1, bot)
    disc(rm, LIGHT, (x0 + x1) // 2, top - 1, 1)


# Knees layout for the standing pose.  All coordinates are container-space.
def stand_knees(cx, torso_top, torso_bot, shoulder_y, hip_y):
    return {
        "neck": (cx, torso_top),
        "back": (cx - 9, torso_top + 10),
        "hand_r": (cx + 10, shoulder_y),
        "hand_l": (cx - 10, shoulder_y),
        "hip": (cx, hip_y),
    }


def build_frame(name):
    """Return (role mask, knots) for one of the 18 body frames."""
    rm = np.zeros((CONTAINER_H, CONTAINER_W), dtype=np.int8)
    cx = CONTAINER_W // 2
    head_top = GROUND_Y - 92
    head_cy = head_top + 7
    torso_top = head_cy + 9
    torso_bot = head_cy + 30
    shoulder = torso_top + 8
    hip = torso_bot - 2

    if name == "idle":
        figure_head(rm, cx, head_cy)
        figure_torso(rm, cx, torso_top, torso_bot)
        figure_leg(rm, cx - 7, cx - 2, hip + 4)
        figure_leg(rm, cx + 2, cx + 7, hip + 4)
        figure_arm(rm, cx + 3, cx + 8, torso_top + 5, shoulder + 8)
        figure_arm(rm, cx - 8, cx - 3, torso_top + 5, shoulder + 8)
        knots = stand_knees(cx, torso_top, torso_bot, shoulder, hip)
        knots["hand_r"] = (cx + 10, shoulder + 8)
        knots["hand_l"] = (cx - 10, shoulder + 8)
    elif name in ("run_1", "run_2"):
        fwd = 3 if name == "run_1" else -3
        figure_head(rm, cx + fwd, head_cy)
        figure_torso(rm, cx + fwd // 2, torso_top, torso_bot)
        figure_leg(rm, cx - 7 + fwd, cx - 2 + fwd, hip + 4, GROUND_Y - 2)
        figure_leg(rm, cx + 2 - fwd, cx + 7 - fwd, hip + 2, GROUND_Y)
        figure_arm(rm, cx + 3, cx + 8, torso_top + 5, shoulder + 12 + fwd)
        figure_arm(rm, cx - 8, cx - 3, torso_top + 3, shoulder + 6 - fwd)
        knots = stand_knees(cx + fwd // 2, torso_top, torso_bot, shoulder, hip)
        knots["hand_r"] = (cx + 10, shoulder + 12 + fwd)
        knots["hand_l"] = (cx - 10, shoulder + 6 - fwd)
    elif name == "jump":
        lift = 16
        figure_head(rm, cx, head_cy - lift)
        figure_torso(rm, cx, torso_top - lift, torso_bot - lift)
        figure_leg(rm, cx - 7, cx - 2, hip + 4 - lift, GROUND_Y - 30 - lift // 2)
        figure_leg(rm, cx + 2, cx + 7, hip + 4 - lift, GROUND_Y - 26 - lift // 2)
        figure_arm(rm, cx + 3, cx + 9, torso_top + 4 - lift, torso_top + 10 - lift)
        figure_arm(rm, cx - 9, cx - 3, torso_top + 4 - lift, torso_top + 10 - lift)
        knots = stand_knees(cx, torso_top - lift, torso_bot - lift,
                            shoulder - lift, hip - lift)
        knots["hand_r"] = (cx + 10, torso_top + 8 - lift)
        knots["hand_l"] = (cx - 10, torso_top + 8 - lift)
    elif name in ("fall", "land"):
        squash = 4 if name == "land" else 0
        figure_head(rm, cx, head_cy + squash)
        figure_torso(rm, cx, torso_top + squash, torso_bot + squash)
        figure_leg(rm, cx - 7, cx - 2, hip + 4 + squash, GROUND_Y - 6)
        figure_leg(rm, cx + 2, cx + 7, hip + 4 + squash, GROUND_Y)
        figure_arm(rm, cx + 3, cx + 9, torso_top + 5 + squash, GROUND_Y - 8)
        figure_arm(rm, cx - 9, cx - 3, torso_top + 5 + squash, GROUND_Y - 8)
        knots = stand_knees(cx, torso_top + squash, torso_bot + squash,
                            shoulder + squash, hip + squash)
        knots["hand_r"] = (cx + 10, GROUND_Y - 10)
        knots["hand_l"] = (cx - 10, GROUND_Y - 10)
    elif name in ("crouch", "crouch_move"):
        dy = 20
        head_cy_c = GROUND_Y - 72
        torso_top_c = head_cy_c + 9
        torso_bot_c = head_cy_c + 27
        figure_head(rm, cx, head_cy_c)
        figure_torso(rm, cx, torso_top_c, torso_bot_c)
        figure_leg(rm, cx - 8, cx - 1, torso_bot_c - 2, GROUND_Y)
        figure_leg(rm, cx + 1, cx + 8, torso_bot_c - 2, GROUND_Y)
        figure_arm(rm, cx + 2, cx + 8, torso_top_c + 5, torso_bot_c)
        figure_arm(rm, cx - 8, cx - 2, torso_top_c + 5, torso_bot_c)
        fwd = 2 if name == "crouch_move" else 0
        knots = {
            "neck": (cx + fwd, torso_top_c),
            "back": (cx - 9 + fwd, torso_top_c + 8),
            "hand_r": (cx + 9 + fwd, torso_bot_c),
            "hand_l": (cx - 9 + fwd, torso_bot_c),
            "hip": (cx + fwd, torso_bot_c - 2),
        }
    elif name == "vault":
        figure_head(rm, cx, head_cy - 4)
        figure_torso(rm, cx, torso_top - 4, torso_bot - 4)
        figure_leg(rm, cx - 6, cx - 1, hip + 2, GROUND_Y - 10)
        figure_leg(rm, cx + 2, cx + 8, hip - 4, GROUND_Y - 2, )
        figure_arm(rm, cx + 3, cx + 10, torso_top + 2, torso_top + 12)
        figure_arm(rm, cx - 10, cx - 3, torso_top + 2, torso_top + 12)
        knots = stand_knees(cx, torso_top - 4, torso_bot - 4,
                            shoulder - 4, hip - 4)
        knots["hand_r"] = (cx + 11, torso_top + 10)
        knots["hand_l"] = (cx - 11, torso_top + 10)
    elif name == "climb":
        figure_head(rm, cx + 8, head_cy - 6)
        figure_torso(rm, cx + 8, torso_top - 6, torso_bot - 6)
        figure_leg(rm, cx + 1, cx + 6, hip - 4, GROUND_Y - 26)
        figure_leg(rm, cx + 9, cx + 14, hip - 2, GROUND_Y - 34)
        figure_arm(rm, cx + 12, cx + 18, torso_top - 10, torso_top - 2)
        figure_arm(rm, cx + 4, cx + 10, torso_top - 10, torso_top - 2)
        knots = {
            "neck": (cx + 8, torso_top - 6),
            "back": (cx - 1, torso_top + 4),
            "hand_r": (cx + 18, torso_top - 6),
            "hand_l": (cx + 9, torso_top - 6),
            "hip": (cx + 8, hip - 6),
        }
    elif name == "hurt":
        tilt = 3
        figure_head(rm, cx - 2, head_cy)
        figure_torso(rm, cx - 2, torso_top, torso_bot)
        figure_leg(rm, cx - 9, cx - 4, hip + 4, GROUND_Y)
        figure_leg(rm, cx + 3, cx + 8, hip + 4, GROUND_Y - 4)
        figure_arm(rm, cx - 1, cx + 5, torso_top + 4, shoulder + 10)
        figure_arm(rm, cx - 12, cx - 6, torso_top + 4, torso_top + 14)
        knots = stand_knees(cx - 2, torso_top, torso_bot, shoulder, hip)
        knots["hand_r"] = (cx + 6, shoulder + 10)
        knots["hand_l"] = (cx - 13, torso_top + 12)
    elif name in ("shoot_2H", "melee_2H"):
        figure_head(rm, cx + 1, head_cy)
        figure_torso(rm, cx + 1, torso_top, torso_bot)
        figure_leg(rm, cx - 7, cx - 2, hip + 4)
        figure_leg(rm, cx + 2, cx + 7, hip + 4)
        figure_arm(rm, cx + 3, cx + 10, torso_top + 5, shoulder + 6)
        figure_arm(rm, cx + 2, cx + 8, torso_top + 7, torso_top + 13)
        knots = stand_knees(cx + 1, torso_top, torso_bot, shoulder, hip)
        knots["hand_r"] = (cx + 11, shoulder + 6)
        knots["hand_l"] = (cx + 9, torso_top + 11)
    elif name in ("shoot_1H", "melee_1H"):
        figure_head(rm, cx, head_cy)
        figure_torso(rm, cx, torso_top, torso_bot)
        figure_leg(rm, cx - 7, cx - 2, hip + 4)
        figure_leg(rm, cx + 2, cx + 7, hip + 4)
        figure_arm(rm, cx + 3, cx + 12, torso_top + 5, shoulder + 4)
        figure_arm(rm, cx - 9, cx - 3, torso_top + 5, shoulder + 12)
        knots = stand_knees(cx, torso_top, torso_bot, shoulder, hip)
        knots["hand_r"] = (cx + 13, shoulder + 4)
        knots["hand_l"] = (cx - 9, shoulder + 12)
    elif name in ("shoot_dual", "melee_dual"):
        figure_head(rm, cx, head_cy)
        figure_torso(rm, cx, torso_top, torso_bot)
        figure_leg(rm, cx - 7, cx - 2, hip + 4)
        figure_leg(rm, cx + 2, cx + 7, hip + 4)
        figure_arm(rm, cx + 3, cx + 12, torso_top + 5, shoulder + 4)
        figure_arm(rm, cx - 12, cx - 3, torso_top + 5, shoulder + 4)
        knots = stand_knees(cx, torso_top, torso_bot, shoulder, hip)
        knots["hand_r"] = (cx + 13, shoulder + 4)
        knots["hand_l"] = (cx - 13, shoulder + 4)
    elif name == "bash":
        figure_head(rm, cx, head_cy)
        figure_torso(rm, cx, torso_top, torso_bot)
        figure_leg(rm, cx - 8, cx - 2, hip + 4)
        figure_leg(rm, cx + 2, cx + 8, hip + 4)
        figure_arm(rm, cx + 4, cx + 12, torso_top + 4, shoulder + 6)
        figure_arm(rm, cx + 1, cx + 7, torso_top + 6, torso_top + 14)
        knots = stand_knees(cx, torso_top, torso_bot, shoulder, hip)
        knots["hand_r"] = (cx + 13, shoulder + 6)
        knots["hand_l"] = (cx + 8, torso_top + 12)
    else:
        raise KeyError(name)

    outline_ring(rm)
    body = rm > 0
    rows = np.where(body.any(axis=1))[0]
    grounded = name not in GROUNDED_EXEMPT
    fail = False
    if rows.size:
        maxrow = rows.max()
        if (grounded and maxrow != GROUND_Y) or rows.min() < 3:
            fail = True
    note("player", name, "feet on ground",
         GROUND_Y if (rows.size and grounded) else ("exempt" if not grounded
                                                    else "empty"),
         "PASS" if not fail else "FAIL",
         "grounded frames rest on row 120; airborne frames keep enough margin")
    return rm, knots


# ---------------------------------------------------------------------------
# Part builders (weapon pool + minimal torso/helmet/backpack for assembly).
# ---------------------------------------------------------------------------


def build_part(pid):
    """Return (role mask, anchor, meta) for one part id."""
    if pid == "bolt_pistol":
        rm = np.zeros((24, 48), dtype=np.int8)
        box(rm, MID, 2, 8, 20, 12)
        box(rm, LIGHT, 2, 8, 20, 8)
        box(rm, SHADOW, 20, 9, 26, 11)
        box(rm, ACCENT, 6, 6, 9, 7)
        outline_ring(rm)
        return rm, (24, 24), {"muzzle": (26, 10), "knots": {"grip": (6, 10)}}
    if pid == "sword":
        rm = np.zeros((24, 48), dtype=np.int8)
        box(rm, MID, 4, 10, 8, 13)
        box(rm, SHADOW, 9, 8, 10, 16)
        rm[16:17, 8:16] = LIGHT
        rm[17:18, 8:18] = LIGHT
        rm[18:19, 8:16] = LIGHT
        outline_ring(rm)
        return rm, (24, 24), {"muzzle": (8, 4), "knots": {"grip": (6, 12)}}
    if pid == "shield":
        rm = np.zeros((60, 40), dtype=np.int8)
        ell(rm, MID, 20, 26, 16, 22)
        ell(rm, LIGHT, 20, 24, 12, 16)
        box(rm, SHADOW, 12, 44, 27, 48)
        outline_ring(rm)
        return rm, (20, 44), {"knots": {"grip": (20, 48)}}
    if pid == "lasgun":
        rm = np.zeros((24, 48), dtype=np.int8)
        box(rm, MID, 2, 7, 22, 12)
        box(rm, LIGHT, 2, 7, 22, 7)
        box(rm, SHADOW, 22, 8, 34, 11)
        box(rm, MID, 34, 8, 42, 10)
        box(rm, ACCENT, 6, 5, 9, 6)
        outline_ring(rm)
        return rm, (24, 24), {"muzzle": (42, 9), "knots": {"grip": (8, 10),
                                                          "fore": (30, 9)}}
    if pid == "bolter":
        rm = np.zeros((24, 48), dtype=np.int8)
        box(rm, MID, 2, 7, 24, 13)
        box(rm, LIGHT, 2, 7, 24, 7)
        box(rm, SHADOW, 24, 9, 34, 12)
        box(rm, MID, 34, 8, 44, 11)
        box(rm, ACCENT, 6, 5, 9, 7)
        outline_ring(rm)
        return rm, (24, 24), {"muzzle": (44, 9), "knots": {"grip": (8, 11),
                                                          "fore": (32, 10)}}
    if pid == "plasma_gun":
        rm = np.zeros((24, 48), dtype=np.int8)
        box(rm, MID, 2, 6, 20, 13)
        box(rm, LIGHT, 2, 6, 20, 6)
        disc(rm, MID, 26, 9, 6)
        disc(rm, ACCENT, 26, 7, 3)
        box(rm, SHADOW, 32, 9, 36, 10)
        outline_ring(rm)
        return rm, (24, 24), {"muzzle": (38, 8), "knots": {"grip": (7, 10)}}
    if pid == "helmet_closed":
        rm = np.zeros((28, 28), dtype=np.int8)
        ell(rm, MID, 14, 12, 10, 8)
        ell(rm, LIGHT, 13, 10, 8, 5)
        box(rm, SHADOW, 6, 18, 21, 20)
        outline_ring(rm)
        return rm, (14, 20), {}
    if pid == "backpack_pack":
        rm = np.zeros((40, 32), dtype=np.int8)
        box(rm, MID, 0, 4, 22, 30)
        box(rm, LIGHT, 0, 4, 22, 6)
        box(rm, SHADOW, 18, 22, 22, 30)
        outline_ring(rm)
        return rm, (22, 16), {}
    if pid == "torso_stand":
        rm = np.zeros((96, 48), dtype=np.int8)
        box(rm, MID, 12, 8, 36, 92)
        box(rm, LIGHT, 12, 8, 36, 12)
        box(rm, SHADOW, 30, 88, 36, 92)
        outline_ring(rm)
        knots = {
            "neck": (24, 10),
            "back": (12, 30),
            "hand_r": (38, 40),
            "hand_l": (12, 50),
        }
        return rm, (24, 10), {"knots": knots}
    if pid == "torso_crouch":
        rm = np.zeros((62, 48), dtype=np.int8)
        box(rm, MID, 12, 8, 36, 58)
        box(rm, LIGHT, 12, 8, 36, 12)
        box(rm, SHADOW, 30, 54, 36, 58)
        outline_ring(rm)
        knots = {
            "neck": (24, 10),
            "back": (12, 26),
            "hand_r": (38, 40),
            "hand_l": (12, 44),
        }
        return rm, (24, 10), {"knots": knots}
    if pid == "sword_2h_mode":
        rm = np.zeros((24, 48), dtype=np.int8)
        box(rm, MID, 4, 6, 8, 10)
        box(rm, SHADOW, 9, 6, 10, 14)
        rm[16:17, 6:20] = LIGHT
        rm[17:18, 6:22] = LIGHT
        rm[18:19, 6:20] = LIGHT
        outline_ring(rm)
        return rm, (24, 24), {"knots": {"grip": (7, 9), "fore": (7, 14)}}
    raise KeyError(pid)


# ---------------------------------------------------------------------------
# Output
# ---------------------------------------------------------------------------


def to_rgba(rm, roles):
    rgba = np.zeros(rm.shape + (4,), dtype=np.uint8)
    for role, key in ((OUTLINE, "outline"), (SHADOW, "shadow"), (MID, "mid"),
                      (LIGHT, "light"), (ACCENT, "accent")):
        rgba[rm == role] = (*roles[key], 255)
    return rgba


PALETTE = {
    "name": "urban",
    "outline": (28, 34, 40),
    "shadow": (48, 60, 72),
    "mid": (102, 122, 134),
    "light": (184, 196, 210),
    "accent": (96, 224, 255),
}


def json_dump(obj):
    return json.dumps(obj, indent=2) + "\n"


def write_frames(outdir):
    anchors = {}
    for name in BODY_FRAMES:
        rm, knots = build_frame(name)
        Image.fromarray(to_rgba(rm, PALETTE), "RGBA").save(
            outdir / "frames" / f"{name}.png")
        entry = {}
        for k, v in knots.items():
            entry[k] = {"x": v[0], "y": v[1]}
        anchors[name] = entry
    return anchors


def write_parts(outdir):
    records = []
    for pid in PART_IDS:
        rm, anchor, meta = build_part(pid)
        h, w = rm.shape
        subdir = "weapon1h" if pid in ("bolt_pistol", "sword", "shield") else \
            ("weapon2h" if pid in ("lasgun", "bolter", "plasma_gun")
             else "misc")
        d = outdir / "parts" / subdir
        d.mkdir(parents=True, exist_ok=True)
        Image.fromarray(to_rgba(rm, PALETTE), "RGBA").save(d / f"{pid}.png")
        rec = {
            "name": pid, "path": f"parts/{subdir}/{pid}.png", "type": subdir,
            "canvas": f"{w}x{h}", "anchor": {"x": anchor[0], "y": anchor[1]},
        }
        if "muzzle" in meta:
            mx, my = meta["muzzle"]
            rec["muzzle"] = {"dx": mx - anchor[0], "dy": my - anchor[1]}
        if "knots" in meta:
            rec["knots"] = {k: {"x": v[0], "y": v[1]}
                            for k, v in meta["knots"].items()}
        records.append(rec)

    # torso + helmet + backpack so the fallback is assemblable standalone.
    for pid, subdir in (("helmet_closed", "helmet"), ("backpack_pack", "backpack"),
                        ("torso_stand", "torso"), ("torso_crouch", "torso")):
        rm, anchor, meta = build_part(pid)
        h, w = rm.shape
        d = outdir / "parts" / subdir
        d.mkdir(parents=True, exist_ok=True)
        Image.fromarray(to_rgba(rm, PALETTE), "RGBA").save(d / f"{pid}.png")
        rec = {
            "name": pid, "path": f"parts/{subdir}/{pid}.png", "type": subdir,
            "canvas": f"{w}x{h}", "anchor": {"x": anchor[0], "y": anchor[1]},
        }
        if "knots" in meta:
            rec["knots"] = {k: {"x": v[0], "y": v[1]}
                            for k, v in meta["knots"].items()}
        records.append(rec)
    return records


def write_manifest(outdir, parts, frames):
    doc = {
        "source": "generate_player_fallbacks.py (geometric stand-in, TBD-10)",
        "atlas": "frames",  # fallback keeps per-frame PNGs, no atlas
        "part_count": len(parts),
        "parts": parts,
        "frames": frames,
    }
    (outdir / "manifest_fallback.json").write_text(json_dump(doc))


def write_palette(outdir):
    doc = {
        "roles": list(PALETTE_ROLES),
        "schemes": [{"name": PALETTE["name"],
                     **{k: "#%02x%02x%02x" % PALETTE[k]
                        for k in PALETTE_ROLES}}],
    }
    (outdir / "palette.json").write_text(json_dump(doc))


def write_report(outdir):
    rows = [dict(stage="player", object="fallback", check="art",
                 value="geometric", verdict="PASS",
                 note="stand-in for the missing A-D sheets (TBD-10)"),
            dict(stage="player", object="fallback", check="palette",
                 value="5 colours", verdict="PASS", note=""),
            dict(stage="player", object="fallback", check="frames",
                 value=str(len(BODY_FRAMES)), verdict="PASS", note="")]
    rows.extend(REPORT)
    with (outdir / "report.csv").open("w", newline="") as fh:
        wr = csv.DictWriter(fh, fieldnames=["stage", "object", "check", "value",
                                            "verdict", "note"])
        wr.writeheader()
        wr.writerows(rows)


def write_preview(outdir):
    cols = 6
    cell_h, cell_w = 150, 124
    rows = (len(BODY_FRAMES) + cols - 1) // cols
    canvas = Image.new("RGBA", (cols * cell_w, rows * cell_h), (0, 0, 0, 0))
    for i, name in enumerate(BODY_FRAMES):
        img = Image.open(outdir / "frames" / f"{name}.png")
        canvas.alpha_composite(img, ((i % cols) * cell_w, (i // cols) * cell_h))
    canvas.save(outdir / "preview.png")


def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)
    (OUT / "frames").mkdir()
    (OUT / "parts").mkdir()

    frames = write_frames(OUT)
    parts = write_parts(OUT)
    write_manifest(OUT, parts, frames)
    write_palette(OUT)
    write_report(OUT)
    write_preview(OUT)

    line = "=" * 70
    print(line)
    print("PLAYER FALLBACK REPORT")
    print(line)
    print(f"output            : {OUT}")
    print(f"frames            : {len(frames)} ({', '.join(BODY_FRAMES)})")
    print(f"parts             : {len(parts)}")
    print(f"palette           : {PALETTE['name']} ({len(PALETTE_ROLES)} roles)")
    print(line)
    fails = [r for r in REPORT if r["verdict"] == "FAIL"]
    print(f"report rows       : {len(REPORT)}  FAIL rows: {len(fails)}")
    if fails:
        for f in fails:
            print("  FAIL:", f["object"], f["check"], f["value"])
    print("RESULT            : " + ("FAIL" if fails else "PASS"))
    print(line)


if __name__ == "__main__":
    main()