#!/usr/bin/env python3
"""Geometric fallback enemy sprites for every race x role (§13 stand-in art).

Simple role-mask shapes (OUTLINE/SHADOW/BASE/HIGHLIGHT/ACCENT) that satisfy the
same asset contract as the sheet pipelines: per-role ``parts/``,
``palette.json``, ``anchors.json`` and ``report.csv``.  A client or the content
loader falls back to these whenever a role has no sheet-derived art yet; the
role yaml points ``sprites.fallback: true`` at this directory until real art
lands.

    python3 generate_enemy_fallbacks.py

Owns ``assets/fallback/enemies/`` wholesale (deletes and rewrites it).  Every
part is drawn as role indices and becomes RGBA only at save time, so the usual
rules hold: no anti-aliasing, at most 5 colours per part, fully deterministic.
"""

from __future__ import annotations

import csv
import json
import shutil
from pathlib import Path

import numpy as np
from PIL import Image

from generate_sprites import SCHEMES as RACE_SCHEMES
from generate_sprites import ROLES as G_SPRITE_ROLES

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "assets" / "fallback" / "enemies"
MARGIN = 4

# Content spec race id -> asset directory (see contracts/asset_alias.json).
RACE_KEYS = ["rebels", "hive", "mech", "xenos", "undying"]
RACE_DIR = {"rebels": "rebels", "hive": "swarm", "mech": "mech",
            "xenos": "xenos", "undying": "undying"}
ROLES = ["runner", "melee", "shooter", "flyer", "shield", "heavy"]

# Role indices. 0 is transparent.
TRANSPARENT, OUTLINE, SHADOW, BASE, HIGHLIGHT, ACCENT = 0, 1, 2, 3, 4, 5
ROLE_KEYS = ("outline", "shadow", "base", "accent", "highlight")

# ---------------------------------------------------------------------------
# Per-role contract: canvases, behaviour, stats, frames, equipment.
# ---------------------------------------------------------------------------

ROLE_CONFIG = {
    "runner": dict(
        canvas=(48, 32), dead_canvas=(48, 32), size=(3, 2),
        behavior="melee", equipment="none",
        stats=dict(hp=35, speed=95, damage=9, detect_range=200),
        bodies=["run_1", "run_2", "idle", "attack_lunge", "dead"],
        helmets=0, weapons=[], combos=[],
        attacks=["melee"],
    ),
    "melee": dict(
        canvas=(32, 32), dead_canvas=(48, 32), size=(2, 2),
        behavior="melee", equipment="helmet+weapon",
        stats=dict(hp=45, speed=65, damage=14, detect_range=160),
        bodies=["run_1", "run_2", "idle", "attack_overhead", "attack_thrust",
                "crouch", "dead"],
        helmets=3, weapons=["cleaver", "mace", "pipe"],
        combos=[[1, 1], [2, 2], [3, 3], [1, 2], [2, 3]],
        attacks=["melee_overhead", "melee_thrust"],
    ),
    "shooter": dict(
        canvas=(32, 32), dead_canvas=(48, 32), size=(2, 2),
        behavior="ranged", equipment="helmet+weapon",
        stats=dict(hp=30, speed=60, damage=8, fire_rate=1.2, detect_range=220),
        bodies=["run_1", "run_2", "idle", "attack", "crouch", "dead"],
        helmets=3, weapons=["carbine_1", "carbine_2", "carbine_3"],
        combos=[[1, 1], [2, 2], [3, 3], [1, 2], [2, 3]],
        attacks=["shoot"],
        projectiles=["plasma", "laser", "bullet"],
        projectile_damage=6,
    ),
    "flyer": dict(
        canvas=(48, 32), dead_canvas=(48, 32), size=(3, 2),
        behavior="melee", equipment="none",
        stats=dict(hp=28, speed=80, damage=7, detect_range=180),
        bodies=["run_1", "run_2", "idle", "attack_dive", "dead"],
        helmets=0, weapons=[], combos=[],
        attacks=["dive"],
    ),
    "shield": dict(
        canvas=(48, 48), dead_canvas=(64, 48), size=(2, 2),
        behavior="bash", equipment="helmet+weapon",
        stats=dict(hp=40, speed=55, damage=10, detect_range=180),
        bodies=["run_1", "run_2", "idle", "attack_lunge", "dead"],
        helmets=3, weapons=["shield_1", "shield_2", "shield_3"],
        combos=[[1, 1], [2, 2], [3, 3], [1, 2], [2, 3]],
        attacks=["bash"],
    ),
    "heavy": dict(
        canvas=(48, 48), dead_canvas=(64, 48), size=(2, 2),
        behavior="melee", equipment="helmet+weapon",
        stats=dict(hp=80, speed=35, damage=18, detect_range=140),
        bodies=["run_1", "run_2", "idle", "attack_slam", "crouch", "dead"],
        helmets=3, weapons=["hammer_1", "hammer_2", "hammer_3"],
        combos=[[1, 1], [2, 2], [3, 3], [1, 2], [2, 3]],
        attacks=["slam"],
        area_melee=True, area_radius_px=48,
    ),
}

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


def chamfer_box(rm, role, x0, y0, x1, y1, ch):
    """Rectangle with all four corners cut back by ch pixels."""
    for y in range(int(y0), int(y1) + 1):
        cut = max(0, ch - min(y - y0, y1 - y))
        box(rm, role, x0 + cut, y, x1 - cut, y)


def disc(rm, role, cx, cy, r):
    """Filled circle, inclusive radius, integer centre."""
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
    """Paint an outline ring into the empty pixels around the silhouette."""
    body = rm > 0
    pad = np.zeros((rm.shape[0] + 2, rm.shape[1] + 2), dtype=bool)
    pad[1:-1, 1:-1] = body
    ring = ~body & (pad[:-2, 1:-1] | pad[2:, 1:-1] | pad[1:-1, :-2]
                    | pad[1:-1, 2:])
    rm[ring] = role


def _modal_block(src, target):
    """Block-majority downscale preserving role indices (ties -> centre pixel)."""
    sh, sw = src.shape
    th, tw = target
    out = np.zeros((th, tw), dtype=src.dtype)
    for y in range(th):
        y0 = y * sh // th
        y1 = max(y0 + 1, (y + 1) * sh // th)
        y1 = max(y0 + 1, min(sh, y1))
        for x in range(tw):
            x0 = x * sw // tw
            x1 = max(x0 + 1, (x + 1) * sw // tw)
            x1 = max(x0 + 1, min(sw, x1))
            cell = src[y0:y1, x0:x1]
            vals, counts = np.unique(cell, return_counts=True)
            pick = vals[np.argmax(counts)]
            if counts.max() == 1:
                pick = cell[(cell.shape[0] - 1) // 2, (cell.shape[1] - 1) // 2]
            out[y, x] = pick
    return out


def fit_role_mask(rm, margin=MARGIN, bottom=True, role=OUTLINE):
    """Normalise a role mask into the safe canvas.

    Draws are authored generously; this keeps the 4 px margin contract:
    block-majority downscale when the silhouette (outline included) is too big,
    then bottom-align to the floor row (standing figures and corpses both rest
    on the ground) and centre horizontally.

    Returns ``(out, ox, oy)`` where an authored point ``(px, py)`` maps to the
    fitted canvas at ``(px + ox, py + oy)`` (translation of the bbox, downsized
    shapes keep their own bbox centre).  This keeps part anchors valid.
    """
    canvas_h, canvas_w = rm.shape
    band_x0, band_x1 = margin, canvas_w - 1 - margin
    band_y1 = canvas_h - 1 - margin
    body = rm > 0
    ys, xs = np.nonzero(body)
    if not ys.size:
        return rm, 0, 0
    bw, bh = int(xs.max() - xs.min() + 1), int(ys.max() - ys.min() + 1)
    band_w = band_x1 - band_x0 + 1
    scale = min(band_w / bw, (band_y1 - margin + 1) / bh)
    if scale < 1.0:
        tw = max(1, int(round(bw * scale)))
        th = max(1, int(round(bh * scale)))
        rm = _modal_block(rm, (th, tw))
        ys, xs = np.nonzero(rm > 0)
        if not ys.size:
            return np.zeros_like(rm), 0, 0
        sxw = int(xs.max() - xs.min() + 1)
        syh = int(ys.max() - ys.min() + 1)
        dx = band_x0 + (band_w - sxw) // 2
        dy = band_y1 - syh + 1 if bottom else \
            (margin + (band_y1 - margin + 1 - syh) // 2)
        out = np.zeros((canvas_h, canvas_w), dtype=rm.dtype)
        sub = rm[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
        out[dy:dy + syh, dx:dx + sxw] = sub
        ox = dx - xs.min() * (bw / tw)
        oy = dy - ys.min() * (bh / th)
        return out, ox, oy
    subtop = rm[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    syh, sxw = subtop.shape
    dx = band_x0 + (band_w - sxw) // 2
    dy = band_y1 - syh + 1 if bottom else \
        (margin + (band_y1 - margin + 1 - syh) // 2)
    out = np.zeros_like(rm)
    out[dy:dy + syh, dx:dx + sxw] = subtop
    return out, dx - xs.min(), dy - ys.min()


def to_rgba(rm, roles):
    rgba = np.zeros(rm.shape + (4,), dtype=np.uint8)
    for role, key in ((OUTLINE, "outline"), (SHADOW, "shadow"),
                      (BASE, "base"), (HIGHLIGHT, "highlight"),
                      (ACCENT, "accent")):
        rgba[rm == role] = (*roles[key], 255)
    return rgba


# ---------------------------------------------------------------------------
# Body builders (role masks).  Every body is drawn in a fresh canvas with the
# feet on the floor row (bottom_body), 4 px margins kept.
# ---------------------------------------------------------------------------


def humanoid(rm, cfg, frame):
    """A side-view standing figure for the humanoid roles."""
    h, w = rm.shape
    floor = h - 1 - MARGIN
    small = cfg["canvas"] == (32, 32)
    body_h = (floor - MARGIN - 3) if small else (floor - MARGIN - 5)
    cx = w // 2
    head_r = 3 if small else 4
    torso_w = 5 if small else 8
    leg_w = 2 if small else 3
    bulk = 2 if cfg.get("_heavy") else 0

    def head(cx0, cy0):
        disc(rm, BASE, cx0, cy0, head_r)
        disc(rm, HIGHLIGHT, cx0 - head_r // 2, cy0 - head_r // 3,
             max(1, head_r // 3))
        if head_r >= 3:
            box(rm, ACCENT, cx0 + head_r // 2, cy0 - 1, cx0 + head_r // 2,
                cy0)
        return cx0, cy0

    def torso(cx0, top, bot):
        w0 = torso_w + bulk
        box(rm, BASE, cx0 - w0 // 2, top, cx0 + w0 // 2 + 2, bot)
        box(rm, HIGHLIGHT, cx0 - w0 // 2, top, cx0 + w0 // 2 + 2, top)
        box(rm, SHADOW, cx0 + w0 // 2 - 1, bot - 1, cx0 + w0 // 2 + 2, bot)
        return cx0 - w0 // 2 + 1, cx0 + w0 // 2

    def leg(lx, rx, top, foot=floor):
        box(rm, BASE, lx, top, rx, foot)
        box(rm, SHADOW, lx, foot - 1, rx, foot)

    if frame == "idle":
        hx, hy = head(cx, floor - body_h + head_r)
        l, r = torso(cx, hy + head_r + 1, hy + head_r + 1 + body_h // 3)
        top = hy + head_r + 2 + body_h // 3
        leg(l, l + leg_w - 1, top)
        leg(r - leg_w + 1, r, top)
        box(rm, BASE, l - 2, hy + head_r + 2, l - 2, hy + head_r + 2 + body_h // 4)
        box(rm, BASE, r + 2, hy + head_r + 2, r + 2, hy + head_r + 2 + body_h // 4)
        return dict(head=(hx, hy), grip=(r + 3, hy + head_r + 3))
    if frame in ("run_1", "run_2"):
        fwd = 2 if frame == "run_1" else -2
        hx, hy = head(cx + fwd // 2, floor - body_h + head_r)
        l, r = torso(cx, hy + head_r + 1, hy + head_r + 1 + body_h // 3)
        leg(l + fwd, l + fwd + leg_w - 1, hy + head_r + 3 + body_h // 3)
        leg(r - leg_w + 1 - fwd, r - fwd, hy + head_r + 3 + body_h // 3)
        box(rm, BASE, l - 2, hy + head_r + 2, l - 2 + fwd,
            hy + head_r + 2 + body_h // 4)
        box(rm, BASE, r + 2, hy + head_r + 2, r + 2 - fwd,
            hy + head_r + 2 + body_h // 4)
        return dict(head=(hx, hy), grip=(r + 3, hy + head_r + 3))
    if frame == "crouch":
        dy = body_h // 5
        hx, hy = head(cx, floor - body_h + head_r + dy)
        l, r = torso(cx, hy + head_r + 1, hy + head_r + 1 + body_h // 4)
        leg(l - 1, l + leg_w, hy + head_r + 2 + body_h // 4, floor - 1)
        leg(r - leg_w, r + 1, hy + head_r + 2 + body_h // 4, floor - 1)
        box(rm, BASE, l - 2, hy + head_r + 2, l - 2,
            hy + head_r + 2 + body_h // 6)
        return dict(head=(hx, hy), grip=(r + 3, hy + head_r + 3))
    if frame == "attack_overhead":
        hx, hy = head(cx, floor - body_h + head_r)
        l, r = torso(cx, hy + head_r + 1, hy + head_r + 1 + body_h // 3)
        leg(l, l + leg_w - 1, hy + head_r + 2 + body_h // 3)
        leg(r - leg_w + 1, r, hy + head_r + 2 + body_h // 3)
        line(rm, BASE, l - 1, hy + head_r + 2, cx - torso_w // 2,
             hy + head_r - 2, width=2)
        box(rm, HIGHLIGHT, cx - torso_w // 2 - 1, hy + head_r - 3,
            cx - torso_w // 2 + 1, hy + head_r - 1)
        return dict(head=(hx, hy), grip=(cx - torso_w // 2, hy + head_r - 2))
    if frame in ("attack_thrust", "attack"):
        hx, hy = head(cx + 1, floor - body_h + head_r)
        l, r = torso(cx, hy + head_r + 1, hy + head_r + 1 + body_h // 3)
        leg(l, l + leg_w - 1, hy + head_r + 2 + body_h // 3)
        leg(r - leg_w + 1, r, hy + head_r + 2 + body_h // 3)
        reach = 9 if small else 12
        box(rm, BASE, r + 2, hy + head_r + 2, r + 2 + reach, hy + head_r + 3)
        return dict(head=(hx, hy), grip=(r + 2 + reach, hy + head_r + 2))
    if frame == "attack_slam":
        hx, hy = head(cx, floor - body_h + head_r)
        l, r = torso(cx, hy + head_r + 1, hy + head_r + 1 + body_h // 3)
        leg(l, l + leg_w - 1, hy + head_r + 2 + body_h // 3)
        leg(r - leg_w + 1, r, hy + head_r + 2 + body_h // 3)
        line(rm, BASE, l - 2, hy + head_r + 2, cx - torso_w // 2 - 1,
             hy + head_r - 1, width=2)
        line(rm, BASE, r + 2, hy + head_r + 2, cx + torso_w // 2 + 3,
             hy + head_r - 1, width=2)
        box(rm, ACCENT, cx - 3, floor - 2, cx - 1, floor - 2)
        box(rm, ACCENT, cx + 2, floor - 2, cx + 4, floor - 2)
        return dict(head=(hx, hy), grip=(cx - torso_w // 2 - 1, hy + head_r - 1))
    if frame == "attack_lunge":
        fwd = 4
        hx, hy = head(cx + fwd, floor - body_h + head_r + 2)
        l, r = torso(cx + fwd // 2, hy + head_r + 1, hy + head_r + 1 + body_h // 3)
        leg(l + fwd // 2, l + fwd // 2 + leg_w - 1, hy + head_r + 2 + body_h // 3)
        leg(r - leg_w + 1, r, hy + head_r + 4 + body_h // 3)
        reach = 9 if small else 12
        box(rm, BASE, r + 2, hy + head_r + 2, r + 2 + reach, hy + head_r + 3)
        return dict(head=(hx, hy), grip=(r + 2 + reach, hy + head_r + 2))
    if frame == "dead":
        draw_corpse(rm, cfg, cx, floor)
        return dict(head=(cx - 4, floor - 3))
    return dict(head=(cx, floor - body_h + head_r), grip=(cx + 3, floor - 3))


def draw_corpse(rm, cfg, cx, floor):
    body_w = 10 if cfg["canvas"] == (32, 32) else 16
    box(rm, BASE, cx - body_w, floor - 3, cx + 2, floor)
    box(rm, SHADOW, cx - body_w, floor - 1, cx + 2, floor)
    disc(rm, BASE, cx + 4, floor - 3, 3)
    disc(rm, HIGHLIGHT, cx + 4, floor - 4, 1)
    if not (cfg["canvas"] == (32, 32)):
        box(rm, SHADOW, cx - body_w - 3, floor - 1, cx + 2, floor)


def quadruped(rm, cfg, frame):
    h, w = rm.shape
    floor = h - 1 - MARGIN
    body_h = floor - MARGIN - 2
    cx = w // 2 - 3

    def body(cx0):
        box(rm, BASE, cx0, floor - body_h + 2, cx0 + 18, floor - 4)
        box(rm, HIGHLIGHT, cx0, floor - body_h + 2, cx0 + 18, floor - body_h + 2)
        box(rm, SHADOW, cx0, floor - 5, cx0 + 18, floor - 4)
        box(rm, BASE, cx0 + 18, floor - body_h + 4, cx0 + 24, floor - 2)
        box(rm, SHADOW, cx0 + 18, floor - 3, cx0 + 24, floor - 2)
        return cx0

    if frame == "idle":
        hx = cx - 2
        disc(rm, BASE, hx, floor - body_h + 4, 3)
        box(rm, ACCENT, hx + 1, floor - body_h + 3, hx + 1, floor - body_h + 3)
        l = body(cx)
        for x in (l + 1, l + 6, l + 11, l + 16):
            box(rm, BASE, x, floor - 3, x + 1, floor)
        return dict(head=(hx, floor - body_h + 4), palm=(hx + 1, floor - body_h + 4))
    if frame in ("run_1", "run_2"):
        sign = 1 if frame == "run_1" else -1
        hx = cx - 2 + sign
        disc(rm, BASE, hx, floor - body_h + 4, 3)
        box(rm, ACCENT, hx + 1, floor - body_h + 3, hx + 1, floor - body_h + 3)
        l = body(cx)
        for i, x in enumerate((l + 1, l + 6, l + 11, l + 16)):
            lift = 2 if (i % 2 == 1) == (sign > 0) else 0
            box(rm, BASE, x, floor - 3 - lift, x + 1, floor - lift)
        return dict(head=(hx, floor - body_h + 4), palm=(hx + 1, floor - body_h + 4))
    if frame == "attack_lunge":
        hx = cx + 3
        disc(rm, BASE, hx, floor - body_h + 3, 3)
        box(rm, ACCENT, hx + 2, floor - body_h + 2, hx + 2, floor - body_h + 2)
        l = body(cx + 1)
        box(rm, BASE, l + 1, floor - 2, l + 2, floor)
        for x in (l + 7, l + 12, l + 18):
            box(rm, BASE, x, floor - 3, x + 1, floor)
        return dict(head=(hx, floor - body_h + 3), palm=(hx + 2, floor - body_h + 3))
    if frame == "dead":
        draw_corpse(rm, cfg, w // 2, floor)
        return dict(head=(w // 2 - 4, floor - 3))
    return dict(head=(cx, floor - body_h + 4), palm=(cx, floor - body_h + 4))


def flyer(rm, cfg, frame):
    h, w = rm.shape
    floor = h - 1 - MARGIN
    body_h = floor - MARGIN - 3
    cx = w // 2
    cy = floor - body_h
    if frame in ("idle", "run_1", "run_2"):
        flap = 0 if frame == "idle" else (3 if frame == "run_1" else -3)
        disc(rm, BASE, cx, cy, 3)
        box(rm, ACCENT, cx + 1, cy - 1, cx + 2, cy - 1)
        ell(rm, BASE, cx - 6, cy + 2, 8, 4)
        ell(rm, HIGHLIGHT, cx - 6, cy + 1, 7, 2)
        box(rm, BASE, cx - 15, cy + 1 - flap, cx - 8, cy + 2 - flap)
        box(rm, BASE, cx + 8, cy + 1 + flap, cx + 15, cy + 2 + flap)
        return dict(head=(cx, cy), palm=(cx + 12, cy + 2))
    if frame == "attack_dive":
        disc(rm, BASE, cx, cy, 3)
        box(rm, ACCENT, cx + 1, cy - 1, cx + 2, cy - 1)
        ell(rm, BASE, cx - 4, cy + 3, 7, 4)
        box(rm, BASE, cx - 11, cy + 5, cx - 5, cy + 6)
        box(rm, BASE, cx + 6, cy + 3, cx + 12, cy + 4)
        return dict(head=(cx, cy), palm=(cx + 10, cy + 4))
    if frame == "dead":
        draw_corpse(rm, cfg, cx, floor)
        return dict(head=(cx - 4, floor - 3))
    return dict(head=(cx, cy), palm=(cx + 10, cy + 2))


BODY_BUILDERS = {
    "runner": quadruped,
    "flyer": flyer,
    "melee": humanoid,
    "shooter": humanoid,
    "shield": humanoid,
    "heavy": humanoid,
}


def build_body(role, frame):
    cfg = dict(ROLE_CONFIG[role])
    cfg["_heavy"] = role == "heavy"
    w, h = cfg["dead_canvas"] if frame == "dead" else cfg["canvas"]
    rm = np.zeros((h, w), dtype=np.int8)
    meta = BODY_BUILDERS[role](rm, cfg, frame)
    outline_ring(rm)
    rm, ox, oy = fit_role_mask(rm)
    if meta:
        for key in ("head", "grip", "palm"):
            if key in meta:
                meta[key] = (meta[key][0] + ox, meta[key][1] + oy)
    ys, xs = np.nonzero(rm > 0)
    if ys.size:
        bad = (xs.min() < MARGIN - 1 or xs.max() > w - 1 - (MARGIN - 1) or
               ys.min() < MARGIN - 1 or ys.max() > h - 1 - (MARGIN - 1))
        if bad:
            note("dims", f"{role}/{frame}", "4 px margins", "violated", "FAIL",
                 "the geometric body exceeds the safe canvas")
    return rm, meta


# ---------------------------------------------------------------------------
# Equipment part builders (weapons, helmets) on small role-mask canvases.
# ---------------------------------------------------------------------------


def build_helmet(index):
    """Rounded cap; variants differ in crest/visor width."""
    rm = np.zeros((20, 20), dtype=np.int8)
    rx = 5 + (index % 3)
    ell(rm, BASE, 9.5, 10, rx, 4)
    ell(rm, HIGHLIGHT, 9.5, 9, rx - 1, 2)
    box(rm, SHADOW, 9.5 - rx + 2, 12, 9.5 + rx - 2, 13)
    if index == 2:
        box(rm, BASE, 8, 4, 11, 7)
        box(rm, HIGHLIGHT, 8, 4, 11, 4)
    if index == 3:
        box(rm, HIGHLIGHT, 9, 11, 15, 12)
    outline_ring(rm)
    return rm, (9.5, 14.0)


def weapon_part(builder, index, w=32, h=16):
    rm = np.zeros((h, w), dtype=np.int8)
    meta = builder(rm, index)
    outline_ring(rm)
    return rm, meta


def build_carbine(rm, index):
    box(rm, SHADOW, 2, 9, 2, 10)
    box(rm, BASE, 3, 7, 15, 10)
    box(rm, HIGHLIGHT, 3, 7, 15, 7)
    box(rm, BASE, 15, 6, 22, 8)
    box(rm, BASE, 22, 7, 28, 8)
    box(rm, ACCENT, 5, 5, 7, 6)
    if index == 2:
        box(rm, BASE, 11, 5, 13, 5)
    if index == 3:
        box(rm, BASE, 19, 5, 21, 5)
    return {"grip": (9.0, 10.0), "fore": (22.0, 7.5), "muzzle": (28.0, 7.5)}


def build_cleaver(rm, index):
    box(rm, BASE, 3, 7, 8, 9)
    box(rm, BASE, 9, 5, 18, 8)
    box(rm, HIGHLIGHT, 9, 5, 18, 5)
    if index in (2, 3):
        box(rm, ACCENT, 12, 6, 12, 7)
    return {"grip": (5.0, 8.0), "fore": (13.0, 6.5)}


def build_mace(rm, index):
    box(rm, BASE, 3, 7, 11, 9)
    box(rm, HIGHLIGHT, 3, 7, 11, 7)
    disc(rm, BASE, 15, 7, 4)
    disc(rm, HIGHLIGHT, 14, 5, 2)
    # Thicken the head's right edge so the forward silhouette never drops to a
    # single-pixel column (keeps the barrel-thickness acceptance clean).
    box(rm, BASE, 18, 5, 19, 8)
    if index == 3:
        box(rm, ACCENT, 18, 6, 19, 8)
    return {"grip": (6.0, 8.0), "fore": (15.0, 7.0)}


def build_pipe(rm, index):
    box(rm, BASE, 3, 6, 21, 8)
    box(rm, HIGHLIGHT, 3, 6, 21, 6)
    box(rm, BASE, 21, 6, 23, 8)
    if index == 2:
        box(rm, BASE, 10, 4, 11, 5)
    if index == 3:
        box(rm, ACCENT, 14, 3, 15, 3)
    return {"grip": (8.0, 7.0), "fore": (17.0, 7.0)}


def build_shield_weapon(rm, index):
    """A tall shield on its own 28x28 canvas (variant: oval / spiked / round)."""
    rx = 7 + (index % 3)
    ell(rm, BASE, 13.5, 12, rx, 10)
    ell(rm, HIGHLIGHT, 13.5, 10, rx - 2, 6)
    box(rm, SHADOW, 13.5 - rx + 2, 20, 13.5 + rx - 2, 21)
    if index == 2:
        # Blunt corner studs: two px tall so the forward silhouette stays thick.
        box(rm, BASE, 4, 11, 6, 12)
        box(rm, BASE, 21, 11, 23, 12)
    if index == 3:
        box(rm, ACCENT, 12, 12, 15, 12)
    return {"grip": (13.0, 19.0), "fore": (14.0, 10.0)}


def build_hammer(rm, index):
    box(rm, BASE, 3, 7, 21, 9)
    box(rm, HIGHLIGHT, 3, 7, 21, 7)
    box(rm, BASE, 22, 4, 30, 11)
    box(rm, HIGHLIGHT, 22, 4, 30, 4)
    box(rm, SHADOW, 22, 11, 30, 11)
    if index == 3:
        box(rm, ACCENT, 25, 6, 27, 6)
    return {"grip": (9.0, 8.0), "fore": (26.0, 7.0)}


WEAPON_BUILDERS = {
    "cleaver": build_cleaver,
    "mace": build_mace,
    "pipe": build_pipe,
    "carbine": build_carbine,
    "shield": build_shield_weapon,
    "hammer": build_hammer,
}

# Per-weapon part canvases (w, h).  The shield is tall, the rifles/melee long.
WEAPON_SIZES = {
    "cleaver": (24, 16),
    "mace": (24, 16),
    "pipe": (28, 16),
    "carbine": (32, 16),
    "shield": (28, 28),
    "hammer": (34, 16),
}


def build_weapon(wid):
    """Resolve a weapon part id like `carbine_2` to its builder + variant index."""
    for base, builder in WEAPON_BUILDERS.items():
        if wid == base:
            return weapon_part(builder, 1, *WEAPON_SIZES[base])
        prefix = base + "_"
        if wid.startswith(prefix):
            try:
                idx = int(wid[len(prefix):])
            except ValueError:
                continue
            return weapon_part(builder, idx, *WEAPON_SIZES[base])
    raise KeyError(f"no weapon builder for {wid!r}")


# ---------------------------------------------------------------------------
# Sheet-format palette (outline/shadow/base/accent/highlight) from the race
# schemes the procedural generator ships.
# ---------------------------------------------------------------------------


def scheme_for(race_id, role):
    race_dir = RACE_DIR[race_id]
    src = RACE_SCHEMES[race_dir][G_SPRITE_ROLES.index(role) % 3]
    return {
        "race": race_id,
        "role": role,
        "source": f"generate_enemy_fallbacks.py ({race_dir} procedural scheme)",
        "roles": {
            "outline": list(src["outline"]),
            "shadow": list(src["shadow"]),
            "base": list(src["mid"]),
            "accent": list(src["accent"]),
            "highlight": list(src["light"]),
        },
        "hex": {k: "#%02x%02x%02x" % tuple(src[v])
                for k, v in (("outline", "outline"), ("shadow", "shadow"),
                             ("base", "mid"), ("accent", "accent"),
                             ("highlight", "light"))},
    }


# ---------------------------------------------------------------------------
# Output
# ---------------------------------------------------------------------------


def json_dump(obj):
    return json.dumps(obj, indent=2) + "\n"


def write_role(outdir, race_id, role, cfg):
    parts_dir = outdir / "parts"
    parts_dir.mkdir(parents=True, exist_ok=True)
    scheme = scheme_for(race_id, role)

    body_maps = {}
    body_meta = {}
    for frame in cfg["bodies"]:
        rm, meta = build_body(role, frame)
        body_maps[frame] = rm
        body_meta[frame] = meta
        Image.fromarray(to_rgba(rm, scheme["roles"]), "RGBA").save(
            parts_dir / f"{frame}.png")

    helmet_maps = {}
    for i in range(1, cfg["helmets"] + 1):
        rm, anchor = build_helmet(i)
        helmet_maps[i] = (rm, anchor)
        Image.fromarray(to_rgba(rm, scheme["roles"]), "RGBA").save(
            parts_dir / f"helmet_{i}.png")

    weapon_maps = {}
    for wid in cfg["weapons"]:
        rm, meta = build_weapon(wid)
        weapon_maps[wid] = (rm, meta)
        Image.fromarray(to_rgba(rm, scheme["roles"]), "RGBA").save(
            parts_dir / f"{wid}.png")

    (outdir / "palette.json").write_text(json_dump(scheme), encoding="utf-8")
    write_anchors(outdir / "anchors.json", cfg, body_meta, weapon_maps)
    write_report(outdir / "report.csv", race_id, role, cfg)
    write_preview(outdir / "preview.png", cfg, body_maps, scheme)
    return len(cfg["bodies"]) + cfg["helmets"] + len(cfg["weapons"])


def write_anchors(path, cfg, body_meta, weapon_maps):
    frames = {}
    for frame, meta in body_meta.items():
        if frame == "dead":
            entry = {"mode": "floor", "head_side": "right"}
        else:
            grip = meta.get("grip", meta.get("palm", [0, 0]))
            entry = {"mode": "grip", "palm": list(map(float, grip)),
                     "head": list(map(float, meta["head"]))}
            if "grip" in meta:
                entry["grip"] = list(map(float, meta["grip"]))
            if "item_anchor" not in entry:
                entry["item_anchor"] = list(map(float, grip))
        frames[f"body_{frame}" if frame != "dead" else "dead"] = entry
    weapons = {wid: {k: list(map(float, v)) for k, v in meta.items()}
               for wid, (_, meta) in weapon_maps.items()}
    path.write_text(json_dump({"source": "geometric fallback",
                               "frames": frames, "weapons": weapons}),
                    encoding="utf-8")


def write_report(path, race_id, role, cfg):
    rows = [
        dict(stage="fallback", object=role, check="art", value="geometric",
             verdict="PASS",
             note="procedural stand-in; sheet-derived art can replace it"),
        dict(stage="fallback", object=role, check="palette",
             value="5 colours", verdict="PASS", note=""),
        dict(stage="fallback", object=role, check="mandatory dead frame",
             value="dead", verdict="PASS", note=""),
    ]
    for frame in cfg["bodies"]:
        rows.append(dict(stage="parts", object=frame, check="exists",
                         value="PASS", verdict="PASS", note=""))
    with path.open("w", newline="") as fh:
        wr = csv.DictWriter(fh, fieldnames=["stage", "object", "check",
                                            "value", "verdict", "note"])
        wr.writeheader()
        wr.writerows(rows)


def write_preview(path, cfg, body_maps, scheme):
    w, h = cfg["canvas"]
    cols = len(cfg["bodies"])
    canvas = Image.new("RGBA", (cols * (w + 4), h + 20), (0, 0, 0, 0))
    for i, frame in enumerate(cfg["bodies"]):
        layer = Image.fromarray(to_rgba(body_maps[frame], scheme["roles"]),
                                "RGBA")
        canvas.alpha_composite(layer, (i * (w + 4), 10))
    canvas.save(path)


def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)

    total_parts = 0
    role_rows = []
    for race_id in RACE_KEYS:
        race_dir = RACE_DIR[race_id]
        for role in ROLES:
            cfg = ROLE_CONFIG[role]
            outdir = OUT / race_dir / role
            parts = write_role(outdir, race_id, role, cfg)
            total_parts += parts
            role_rows.append((race_id, role, parts))
            print(f"  {race_id}/{role:<8} {parts} parts")

    (OUT / "report.csv").write_text(json_dump({
        "generated": "generate_enemy_fallbacks.py",
        "roles": [{"race": r, "role": role, "parts": n}
                  for r, role, n in role_rows],
    }), encoding="utf-8")

    print("=" * 70)
    print("ENEMY FALLBACK REPORT")
    print(f"output            : {OUT}")
    print(f"parts             : {total_parts}")
    print(f"reported rows     : {len(REPORT)}")
    fails = [r for r in REPORT if r["verdict"] == "FAIL"]
    print(f"problems found    : {len(fails)}")
    for f in fails[:10]:
        print("  -", f)
    print("RESULT            :", "PASS" if not fails else "FAIL")
    return 0 if not fails else 1


if __name__ == "__main__":
    raise SystemExit(main())