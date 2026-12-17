#!/usr/bin/env python3
"""Procedural pixel-art sprite generator for a side-view 2D platformer.

All characters are drawn in profile facing right with asymmetric step-phase
limbs.  Shapes live on integer boolean masks and become RGBA only at the end,
so no antialiasing, gradients or half-tones can appear.

Dead frames are never redrawn: they are derived programmatically from the live
frame of the same variant (90 degree rotation, bottom alignment, bottom outline
dropped), and dark variants are derived from those.
"""

from __future__ import annotations

import json
import math
import random
import shutil
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent
ASSETS = ROOT / "assets" / "formal"

RACES = ["rebels", "swarm", "mech", "xenos", "undying"]
ROLES = ["runner", "melee", "shooter", "flyer", "shield", "heavy"]
VARIANTS = 4
MARGIN = 4

ROLE_CANVAS = {
    "runner": (32, 32),
    "melee": (32, 32),
    "shooter": (32, 32),
    "flyer": (32, 32),
    "shield": (64, 64),
    "heavy": (64, 64),
}
# Four hand-picked poses per role. They drive silhouette differences (height,
# lean, stance, weapon reach, wingspan, bulk) so variants read as distinct
# sprites instead of noise on one shape.
POSES = [
    {"scale": 0.90, "lean": 0, "stride": 0, "reach": 0, "wing": 0, "bulk": -1},
    {"scale": 0.97, "lean": 2, "stride": 2, "reach": 2, "wing": 2, "bulk": 1},
    {"scale": 1.00, "lean": 1, "stride": 1, "reach": 1, "wing": 1, "bulk": 0},
    {"scale": 0.93, "lean": 3, "stride": 3, "reach": 3, "wing": 3, "bulk": -1},
]

ROLE_OUTLINE = {"runner": 1, "melee": 1, "shooter": 1, "flyer": 1,
                "shield": 2, "heavy": 2}
ROLE_NAMES = ["outline", "shadow", "mid", "light", "accent"]
OUTLINE, SHADOW, MID, LIGHT, ACCENT = 1, 2, 3, 4, 5


# ---------------------------------------------------------------------------
# Palettes: 16 hue families x 4 tones = 64 colours; a palette takes 5 of them.
# ---------------------------------------------------------------------------

FAMILIES_HEX = {
    "olive":    ["#14180a", "#2e3614", "#6b7a2e", "#b8c46a"],
    "khaki":    ["#16140a", "#3a3418", "#857a3c", "#d6c884"],
    "moss":     ["#0e180e", "#1e3a1e", "#4a7a3c", "#8fc47a"],
    "red":      ["#1a0606", "#4a1010", "#a82a2a", "#ff6a5a"],
    "rust":     ["#180c06", "#4a2410", "#a85a28", "#e89a58"],
    "brown":    ["#140e08", "#3a2818", "#7a5a34", "#c49a64"],
    "orange":   ["#1a0e04", "#522410", "#c46a1e", "#ffb060"],
    "lime":     ["#0c1804", "#244a08", "#5aa814", "#b8ff50"],
    "steel":    ["#0e1216", "#2a343e", "#66727e", "#b8c4d0"],
    "bluegray": ["#0c1018", "#243044", "#566a86", "#a8bcd8"],
    "slate":    ["#101018", "#282a3a", "#5a5e78", "#a8aec8"],
    "cyan":     ["#04161a", "#0c3a44", "#1e8aa0", "#60e0ff"],
    "violet":   ["#120818", "#2e1640", "#6a3a9a", "#c08aff"],
    "purple":   ["#14061a", "#34104a", "#7a2ab0", "#d07aff"],
    "magenta":  ["#18061a", "#42103e", "#a02a8a", "#ff7ad0"],
    "bone":     ["#18140e", "#3e3428", "#9a8a6a", "#efe4c0"],
}


def hex_rgb(value: str):
    value = value.lstrip("#")
    return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))


COLOR_MAP = {name: [hex_rgb(c) for c in shades] for name, shades in FAMILIES_HEX.items()}
ALL_COLORS = [c for family in COLOR_MAP.values() for c in family]
assert len(ALL_COLORS) == 64 and len(set(ALL_COLORS)) == 64

PALETTE_SPECS = {
    "rebels": [("olive", "red"), ("khaki", "red"), ("moss", "orange")],
    "swarm": [("rust", "lime"), ("brown", "lime"), ("orange", "lime")],
    "mech": [("steel", "cyan"), ("bluegray", "cyan"), ("slate", "cyan")],
    "xenos": [("violet", "cyan"), ("purple", "magenta"), ("magenta", "cyan")],
    "undying": [("bone", "red"), ("red", "bone"), ("brown", "red")],
}


def make_scheme(race: str, index: int) -> dict:
    base_name, accent_name = PALETTE_SPECS[race][index]
    base = COLOR_MAP[base_name]
    accent = COLOR_MAP[accent_name]
    return {
        "name": f"{race}_{index}",
        "base": base_name,
        "accent_family": accent_name,
        "outline": base[0],
        "shadow": base[1],
        "mid": base[2],
        "light": base[3],
        "accent": accent[3],
    }


def darken(scheme: dict) -> dict:
    """Darker palette from the 64-colour map: body one shade down, tinted outline.

    Every role stays a distinct map colour, so dark frames keep a crisp contour
    and a readable highlight instead of collapsing into one flat tone.
    """
    base = COLOR_MAP[scheme["base"]]
    accent = COLOR_MAP[scheme["accent_family"]]
    out = dict(scheme)
    out["name"] = scheme["name"] + "_dark"
    out["outline"] = accent[0]
    out["shadow"] = base[0]
    out["mid"] = base[1]
    out["light"] = base[2]
    out["accent"] = accent[2]
    return out


SCHEMES = {race: [make_scheme(race, i) for i in range(3)] for race in RACES}
DARK_SCHEMES = {race: [darken(s) for s in SCHEMES[race]] for race in RACES}


def hex_of(rgb) -> str:
    return "#{:02x}{:02x}{:02x}".format(*rgb)


def scheme_for(race: str, role: str) -> dict:
    return SCHEMES[race][ROLES.index(role) % 3]


# ---------------------------------------------------------------------------
# Raster primitives on boolean masks
# ---------------------------------------------------------------------------


def _rect(mask, x0, y0, x1, y1):
    h, w = mask.shape
    ix0, ix1 = int(round(x0)), int(round(x1))
    iy0, iy1 = int(round(y0)), int(round(y1))
    if ix1 < ix0:
        ix0, ix1 = ix1, ix0
    if iy1 < iy0:
        iy0, iy1 = iy1, iy0
    ix0, ix1 = max(0, ix0), min(w - 1, ix1)
    iy0, iy1 = max(0, iy0), min(h - 1, iy1)
    if ix0 <= ix1 and iy0 <= iy1:
        mask[iy0:iy1 + 1, ix0:ix1 + 1] = True


def _ellipse(mask, cx, cy, rx, ry):
    h, w = mask.shape
    rx, ry = max(0.5, rx), max(0.5, ry)
    x0, x1 = max(0, int(math.floor(cx - rx))), min(w - 1, int(math.ceil(cx + rx)))
    y0, y1 = max(0, int(math.floor(cy - ry))), min(h - 1, int(math.ceil(cy + ry)))
    if x0 > x1 or y0 > y1:
        return
    yy, xx = np.mgrid[y0:y1 + 1, x0:x1 + 1]
    mask[y0:y1 + 1, x0:x1 + 1] |= ((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2 <= 1.0


def _poly(mask, points):
    if len(points) < 3:
        return
    h, w = mask.shape
    ys = [p[1] for p in points]
    y0, y1 = max(0, int(math.floor(min(ys)))), min(h - 1, int(math.ceil(max(ys))))
    n = len(points)
    for y in range(y0, y1 + 1):
        yc = y + 0.5
        xs = []
        for i in range(n):
            xa, ya = points[i]
            xb, yb = points[(i + 1) % n]
            if (ya <= yc < yb) or (yb <= yc < ya):
                xs.append(xa + (yc - ya) * (xb - xa) / (yb - ya))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            left = max(0, int(math.ceil(xs[i] - 0.5)))
            right = min(w - 1, int(math.floor(xs[i + 1] - 0.5)))
            if left <= right:
                mask[y, left:right + 1] = True


def _line(mask, x0, y0, x1, y1, width=1):
    x0, y0, x1, y1 = (int(round(v)) for v in (x0, y0, x1, y1))
    width = max(1, int(width))
    dx, dy = abs(x1 - x0), -abs(y1 - y0)
    sx, sy = (1 if x0 < x1 else -1), (1 if y0 < y1 else -1)
    err = dx + dy
    lo = -(width // 2)
    hi = width - 1 + lo
    while True:
        _rect(mask, x0 + lo, y0 + lo, x0 + hi, y0 + hi)
        if x0 == x1 and y0 == y1:
            break
        e2 = 2 * err
        if e2 >= dy:
            err += dy
            x0 += sx
        if e2 <= dx:
            err += dx
            y0 += sy


def _dilate(mask, radius):
    out = mask.copy()
    for _ in range(max(0, radius)):
        grown = out.copy()
        grown[1:, :] |= out[:-1, :]
        grown[:-1, :] |= out[1:, :]
        grown[:, 1:] |= out[:, :-1]
        grown[:, :-1] |= out[:, 1:]
        out = grown
    return out


def _remove_specks(mask, rounds=2):
    """Drop 1px noise so no detail ends up smaller than 2x2."""
    for _ in range(rounds):
        n = np.zeros_like(mask, dtype=np.int8)
        n[1:, :] += mask[:-1, :]
        n[:-1, :] += mask[1:, :]
        n[:, 1:] += mask[:, :-1]
        n[:, :-1] += mask[:, 1:]
        mask &= ~((n <= 1) & mask)


def span(cx, w):
    w = max(1, int(round(w)))
    x0 = int(math.floor(cx - w / 2.0 + 0.5))
    return x0, x0 + w - 1


# ---------------------------------------------------------------------------
# Sprite canvas
# ---------------------------------------------------------------------------


class Sprite:
    def __init__(self, width, height, outline=1):
        self.W, self.H = width, height
        self.r = outline
        self.body = np.zeros((height, width), dtype=bool)
        self.light_layer = np.zeros((height, width), dtype=bool)
        self.shadow_layer = np.zeros((height, width), dtype=bool)
        self.accent = np.zeros((height, width), dtype=bool)
        self.dark = np.zeros((height, width), dtype=bool)
        self.ground_shadow = np.zeros((height, width), dtype=bool)
        self.cx = (width - 1) / 2.0
        self.safe_x0 = MARGIN + outline
        self.safe_x1 = width - 1 - MARGIN - outline
        self.safe_y0 = MARGIN + outline
        self.safe_y1 = height - 1 - MARGIN - outline
        self.ground = self.safe_y1
        self.pose = {"scale": 1.0, "lean": 0, "stride": 1,
                     "reach": 0, "wing": 1, "bulk": 0}
        self.max_body_w = (self.safe_x1 - self.safe_x0 + 1) - 2 * outline

    # primitives --------------------------------------------------------
    def box(self, x0, y0, x1, y1):
        _rect(self.body, x0, y0, x1, y1)

    def ellipse(self, cx, cy, rx, ry):
        _ellipse(self.body, cx, cy, rx, ry)

    def poly(self, points):
        _poly(self.body, points)

    def line(self, x0, y0, x1, y1, width=1):
        _line(self.body, x0, y0, x1, y1, width)

    def light(self, x0, y0, x1, y1):
        _rect(self.light_layer, x0, y0, x1, y1)

    def shadow(self, x0, y0, x1, y1):
        _rect(self.shadow_layer, x0, y0, x1, y1)

    def acc(self, x0, y0, x1, y1):
        _rect(self.accent, x0, y0, x1, y1)

    def seam(self, x0, y0, x1, y1):
        _rect(self.dark, x0, y0, x1, y1)

    def ground_ellipse(self, cx, cy, rx, ry):
        _ellipse(self.ground_shadow, cx, cy, rx, ry)

    # transforms --------------------------------------------------------
    def shear(self, y_top, y_bottom, amount):
        if abs(amount) < 0.5:
            return
        y0 = max(0, int(math.floor(y_top)))
        y1 = min(self.H - 1, int(math.ceil(y_bottom)))
        if y1 <= y0:
            return
        for y in range(y0, y1 + 1):
            shift = int(round(amount * (y1 - y) / float(y1 - y0)))
            if shift == 0:
                continue
            for mask in (self.body, self.light_layer, self.shadow_layer,
                         self.accent, self.dark):
                row = mask[y].copy()
                mask[y] = False
                if shift > 0:
                    mask[y, shift:] = row[:-shift]
                else:
                    mask[y, :shift] = row[-shift:]

    def shift(self, dy):
        """Move every body layer by dy rows; positive dy lifts the sprite."""
        if not dy:
            return
        for mask in (self.body, self.light_layer, self.shadow_layer,
                     self.accent, self.dark):
            moved = np.zeros_like(mask)
            if dy > 0:
                moved[:-dy] = mask[dy:]
            else:
                moved[-dy:] = mask[:dy]
            mask[:] = moved

    def clip(self):
        for mask in (self.body, self.light_layer, self.shadow_layer,
                     self.accent, self.dark):
            mask[: self.safe_y0, :] = False
            mask[self.safe_y1 + 1:, :] = False
            mask[:, : self.safe_x0] = False
            mask[:, self.safe_x1 + 1:] = False

    # render ------------------------------------------------------------
    def render(self):
        _remove_specks(self.body)
        self.clip()
        body = self.body
        role = np.zeros((self.H, self.W), dtype=np.int8)

        empty = ~body
        up = np.zeros_like(empty)
        up[1:, :] = empty[:-1, :]
        down = np.zeros_like(empty)
        down[:-1, :] = empty[1:, :]
        left = np.zeros_like(empty)
        left[:, 1:] = empty[:, :-1]
        right = np.zeros_like(empty)
        right[:, :-1] = empty[:, 1:]

        # light from the top-left
        role[body] = MID
        role[body & (down | right)] = SHADOW
        role[body & (up | left)] = LIGHT
        role[self.shadow_layer & body] = SHADOW
        role[self.light_layer & body] = LIGHT
        role[self.accent & body] = ACCENT
        role[self.dark & body] = OUTLINE
        role[_dilate(body, self.r) & ~body] = OUTLINE
        role[self.ground_shadow & (role == 0)] = SHADOW
        return role


def role_to_rgba(role, scheme):
    rgba = np.zeros(role.shape + (4,), dtype=np.uint8)
    for idx, name in enumerate(ROLE_NAMES, start=1):
        rgb = scheme[name]
        rgba[role == idx] = (rgb[0], rgb[1], rgb[2], 255)
    return rgba


# ---------------------------------------------------------------------------
# Shared shape helpers
# ---------------------------------------------------------------------------


def block(sp, cx, y0, y1, w, chamfer=1):
    y0, y1, w = int(round(y0)), int(round(y1)), int(round(w))
    if y1 < y0:
        return
    ch = min(max(0, int(chamfer)), max(0, (y1 - y0) // 2), max(0, w // 2 - 1))
    for y in range(y0, y1 + 1):
        inset = 0
        if ch:
            if y - y0 < ch:
                inset = ch - (y - y0)
            elif y1 - y < ch:
                inset = ch - (y1 - y)
        x0, x1 = span(cx, w - 2 * inset)
        sp.box(x0, y, x1, y)


def clamp_w(sp, w):
    return max(4, min(int(round(w)), sp.max_body_w))


def lean_profile(sp, cx, y0, y1, points, lean):
    """Profile whose centre drifts by `lean` px toward the top."""
    y0, y1 = int(round(y0)), int(round(y1))
    if y1 < y0:
        y0, y1 = y1, y0
    for y in range(y0, y1 + 1):
        t = 0.0 if y1 == y0 else (y - y0) / float(y1 - y0)
        c = cx + lean * (1.0 - t)
        w = points[-1][1]
        for (t0, v0), (t1, v1) in zip(points, points[1:]):
            if t <= t1:
                f = 0.0 if t1 == t0 else (t - t0) / (t1 - t0)
                w = v0 + (v1 - v0) * f
                break
        x0, x1 = span(c, w)
        sp.box(x0, y, x1, y)


def metrics(sp, role, rng):
    """Anchors for a standing figure, scaled to the canvas it is drawn on."""
    heavy = role == "heavy"
    pose = sp.pose
    ground = sp.ground
    avail = ground - sp.safe_y0 + 1
    # a flyer keeps a compact body so the wings own the upper half of the frame
    frac = 0.54 if role == "flyer" else (0.96 if heavy else 0.90)
    fh = int(round(avail * frac * pose["scale"]))
    small = sp.W <= 32

    # The part minimums below must add up to less than the space a flyer has:
    # its floor is raised and its body is the shortest, so standing-figure
    # minimums would push the head above the canvas and clip the eye off.
    if role == "flyer":
        head_h = max(4, int(round(fh * 0.30)))
        torso_h = max(4, int(round(fh * 0.40)))
    elif heavy:
        head_h = max(6, int(round(fh * 0.20)))
        torso_h = max(10, int(round(fh * 0.50)))
    elif small:
        head_h = max(6, int(round(fh * 0.30)))
        torso_h = max(6, int(round(fh * 0.38)))
    else:
        head_h = max(8, int(round(fh * 0.24)))
        torso_h = max(10, int(round(fh * 0.42)))
    leg_h = max(3 if role == "flyer" else 5, fh - head_h - torso_h)

    def w(frac):
        return clamp_w(sp, fh * frac * (1.0 + 0.09 * pose["bulk"])
                       * rng.uniform(0.97, 1.03))

    if heavy:
        shoulder, chest, waist, hips = w(0.86), w(0.84), w(0.78), w(0.84)
        head_w = w(0.40)
        arm_w = max(5, int(round(fh * 0.15)))
        leg_w = max(6, int(round(fh * 0.18)))
        gap = max(2, int(round(fh * 0.06)))
    elif small:
        shoulder, chest, waist, hips = w(0.30), w(0.28), w(0.22), w(0.28)
        head_w = w(0.28)
        arm_w = 2
        leg_w = 3
        gap = 2
    else:
        shoulder, chest, waist, hips = w(0.46), w(0.42), w(0.32), w(0.38)
        head_w = w(0.34)
        arm_w = max(3, int(round(fh * 0.09)))
        leg_w = max(4, int(round(fh * 0.12)))
        gap = max(3, int(round(fh * 0.08)))

    hip_y = ground - leg_h
    torso_top = hip_y - torso_h
    head_top = torso_top - head_h
    return dict(fh=fh, ground=ground, head_h=head_h, torso_h=torso_h, leg_h=leg_h,
                shoulder=shoulder, chest=chest, waist=waist, hips=hips,
                head_w=head_w, arm_w=arm_w, leg_w=leg_w, gap=gap,
                hip_y=hip_y, torso_top=torso_top, head_top=head_top,
                shw=shoulder, shoulder_y=torso_top, head_bottom=torso_top,
                small=small, heavy=heavy)


def biped_legs(sp, m, rng, wide=False):
    """Two legs in step phase: knee bend, forward foot, clear gap between them."""
    cx = sp.cx
    hip_y, ground = m["hip_y"], m["ground"]
    lw, gap, fh = m["leg_w"], m["gap"], m["fh"]
    foot_h = max(2, int(round(fh * 0.055)))
    knee_y = hip_y + max(2, int(round((ground - hip_y) * rng.uniform(0.45, 0.68))))
    swing = max(1, int(round(fh * (0.02 if wide else 0.04)
                             * (0.6 + 0.5 * sp.pose["stride"]))))
    toe_l = rng.randint(1, 3)
    toe_r = rng.randint(2, 4)

    for s, kdx, fdx, toe in ((-1, -swing, -swing - 1, toe_l), (1, swing, swing + 2, toe_r)):
        x0, x1 = span(cx + s * (gap / 2.0 + lw / 2.0), lw)
        c = (x0 + x1) / 2.0
        sp.line(c, hip_y - 1, c + kdx, knee_y, width=lw)
        sp.line(c + kdx, knee_y, c + fdx, ground - foot_h, width=lw)
        fx = int(round(c + fdx))
        sp.box(fx - lw // 2, ground - foot_h + 1, fx + lw // 2 + toe, ground)
        sp.light(x0, knee_y, x1, knee_y)


def draw_torso(sp, m, style, lean=0):
    """Shoulders -> chest -> waist -> hips with a clear taper."""
    cx = sp.cx
    top, hy = m["torso_top"], m["hip_y"]
    shoulder, chest, waist, hips = m["shoulder"], m["chest"], m["waist"], m["hips"]
    if style == "mech":
        for y in range(top, hy + 1):
            t = (y - top) / float(max(1, hy - top))
            width = shoulder if t < 0.45 else (waist if t < 0.82 else hips)
            x0, x1 = span(cx + lean * (1 - t), width)
            sp.box(x0, y, x1, y)
    else:
        lean_profile(sp, cx, top, hy, [(0.0, shoulder * 0.92), (0.10, shoulder),
                                       (0.38, chest), (0.70, waist),
                                       (1.0, hips)], lean)

    # shoulder caps, 1px proud, one row tall
    cap = max(3, int(round(shoulder * 0.24)))
    for s in (-1, 1):
        x0, x1 = span(cx + s * (shoulder / 2.0) + lean, cap)
        sp.box(x0, top, x1, top + max(1, int(round(m["torso_h"] * 0.10))))

    lx0, lx1 = span(cx - chest * 0.16 + lean, max(2, chest * 0.36))
    sp.light(lx0, top + 3, lx1, top + 3)
    bx0, bx1 = span(cx, max(2, hips * 0.70))
    sp.shadow(bx0, hy - 2, bx1, hy - 1)


def draw_arms(sp, m, rng, rea=0, front=True):
    """Arms outside the torso silhouette, separated by the outline in the gap."""
    cx = sp.cx
    lean = m.get("lean", 0)
    fh = m["fh"]
    aw = m["arm_w"]
    sh = m["shoulder"]
    top = m["torso_top"] + max(1, int(round(m["torso_h"] * 0.12)))
    bot = m["hip_y"] - max(1, int(round(m["torso_h"] * 0.08)))
    hand_h = max(2, int(round(fh * 0.07)))
    t_l = int(round(cx - sh / 2.0 + lean))
    t_r = int(round(cx + sh / 2.0 + lean))

    # trailing arm, one pixel clear of the body
    x1 = t_l - 2
    sp.box(x1 - aw + 1, top, x1, bot - hand_h)
    sp.box(x1 - aw, bot - hand_h + 1, x1, bot)

    # leading arm
    if not front:
        return (x1 + 1, bot - hand_h // 2)
    x0 = t_r + 2
    x1 = x0 + aw - 1
    if rea > 0:
        y = top + max(2, int(round(m["torso_h"] * 0.24)))
        hx = min(sp.safe_x1 - 4, x1 + rea)
        sp.box(x0, y - aw // 2, hx, y + aw - aw // 2 - 1)
        sp.box(hx + 1, y - aw // 2 - 1, min(sp.safe_x1 - 1, hx + 2), y + aw - aw // 2)
        return (min(sp.safe_x1 - 1, hx + 2), y)
    sp.box(x0, top, x1, bot - hand_h)
    sp.box(x0, bot - hand_h + 1, x1 + 1, bot)
    return (x1 + 1, bot - hand_h // 2)


biped_arms = draw_arms


def draw_head(sp, m, style, lean=0, rng=None):
    cx = sp.cx + lean
    rng = rng or random.Random(0)
    hw, ht = m["head_w"], m["head_top"]
    hb = m["torso_top"]
    if style == "mech":
        block(sp, cx, ht, hb, hw, chamfer=2)
        sp.box(cx - 1, ht - 2, cx, ht - 1)          # antenna
    else:
        crest = max(1, int(round(m["head_h"] * rng.uniform(0.10, 0.28))))
        kx0, kx1 = span(cx, max(2, hw * 0.44))
        sp.box(kx0, ht, kx1, ht + crest - 1)
        block(sp, cx, ht + crest, hb, hw, chamfer=1)
        jx0, jx1 = span(cx, max(2, hw * 0.76))
        sp.box(jx0, hb - 1, jx1, hb)
    nx0, nx1 = span(cx, max(2, hw * 0.52))
    sp.box(nx0, hb, nx1, m["torso_top"])


def add_visor(sp, m, lean=0):
    cx = sp.cx + lean
    hw, ht, hh = m["head_w"], m["head_top"], m["head_h"]
    w = max(2, int(round(hw * 0.46)))
    y0 = ht + max(2, int(round(hh * 0.46)))
    h = max(2, int(round(hh * 0.18)))
    x1 = int(round(cx + hw / 2.0)) - 1
    sp.acc(x1 - w + 1, y0, x1, y0 + h - 1)


def add_eye(sp, cx, top, hh, hw):
    eye = max(2, int(round(hh * 0.26)))
    ex = int(round(cx + hw * 0.04))
    ey = int(round(top + hh * 0.34))
    sp.acc(ex, ey, ex + eye - 1, ey + eye - 1)


def add_weapon(sp, hand, m, rng=None):
    """Forward-held gun: forearm out of the shoulder, then a taller gun body.

    The gun always reaches the right safe edge.  A forward lean moves the
    shoulder right, so a fixed gun length would shrink to nothing on the most
    leaning variant and the shooter would lose its only read; instead the
    forearm is what gets shortened.
    """
    lean = m.get("lean", 0)
    fh = m["fh"]
    x_tip = sp.safe_x1
    t_r = int(round(sp.cx + m["shoulder"] / 2.0 + lean))
    y = int(round(m["torso_top"] + m["torso_h"] * (0.30 + 0.04 * sp.pose["reach"])))
    arm = max(2, int(round(fh * 0.09)))
    gun_w = max(3, min(5, max(3, x_tip - t_r) // 2))
    wrist = max(t_r + 1, x_tip - gun_w)
    if wrist - 1 >= t_r:
        sp.box(t_r - 1, y, wrist - 1, y + arm - 1)   # forearm from the shoulder
    sp.box(wrist, y - 1, x_tip, y + arm)         # gun body, taller than the arm
    sp.box(wrist + 1, y + arm + 1, wrist + 2, y + arm + 2)    # grip
    sp.box(x_tip - 1, y - 2, x_tip, y - 2)                   # front sight
    sp.acc(x_tip, y, x_tip, y + arm - 1)                     # muzzle heat


def add_claw_arm(sp, m, rng=None):
    """Oversized pincer: thick upper jaw, shorter lower jaw, open bite."""
    lean = m.get("lean", 0)
    fh = m["fh"]
    x_tip = sp.safe_x1
    t_r = int(round(sp.cx + m["shoulder"] / 2.0 + lean))
    mid = int(round(m["torso_top"] + m["torso_h"] * (0.44 + 0.04 * sp.pose["reach"])))
    reach = x_tip - t_r
    if reach < 4:
        return
    jaw = max(2, min(int(round(fh * 0.11)), max(2, (reach - 1) // 2)))
    sp.box(t_r - 1, mid - jaw, t_r + 1, mid + jaw)           # wrist from the shoulder
    sp.box(t_r + 1, mid - jaw, x_tip, mid - 1)               # long upper jaw
    sp.box(t_r + 1, mid + 1, x_tip - 1, mid + jaw - 1)       # short lower jaw
    sp.acc(x_tip - 1, mid - jaw, x_tip, mid - 1)
    sp.acc(x_tip - 2, mid + 1, x_tip - 1, mid + jaw - 1)


def add_shield(sp, m):
    """Wide flat plate on the left, in front of the body."""
    cx = sp.cx
    fh = m["fh"]
    sw = max(11, int(round(fh * (0.30 + 0.02 * sp.pose["bulk"]))))
    sh = int(round(fh * (0.52 + 0.03 * sp.pose["scale"])))
    torso_left = int(round(cx - m.get("shoulder", m.get("shw")) / 2.0))
    # leave one clear column so the plate reads as separate from the body
    x_right = torso_left - 1
    x_left = max(sp.safe_x0 + 1, x_right - sw)
    y_top = m.get("torso_top", m.get("shoulder_y")) - max(1, int(round(fh * 0.04)))
    y_bot = min(sp.ground - 2, y_top + sh)
    ch = max(1, int(round((x_right - x_left) * 0.20)))
    sp.poly([(x_left + ch, y_top), (x_right - ch, y_top), (x_right, y_top + ch),
             (x_right, y_bot - ch), (x_right - ch, y_bot), (x_left + ch, y_bot),
             (x_left, y_bot - ch), (x_left, y_top + ch)])
    bx, by = (x_left + x_right) // 2, (y_top + y_bot) // 2
    r = max(1, int(round(fh * 0.035)))
    sp.acc(bx - r, by - r, bx + r, by + r)
    sp.light(x_left + 1, y_top + ch, x_left + 1, y_bot - ch - 1)


def add_wings(sp, m, style, rng=None):
    """Fan-shaped wings: narrow at the shoulder, broad near the frame top."""
    rng = rng or random.Random(0)
    cx = sp.cx
    sy = m.get("torso_top", m.get("shoulder_y"))
    avail = sp.safe_y1 - sp.safe_y0
    top = max(sp.safe_y0, int(round(sy - avail * (0.56 + 0.04 * sp.pose["wing"]))))
    rows = max(6, int(round(sy)) + 2 - top)
    span = max(6.0, sp.W * 0.34 + 1.5 * sp.pose["wing"])
    notch = {"panel": 0, "feather": 1, "tattered": 2, "membrane": 1}[style]

    # Symmetric span, but each root is measured on its own side: an asymmetric
    # torso (undying) would otherwise leave one wing hanging in the air.
    cols = np.flatnonzero(sp.body[min(int(sy) + 1, sp.H - 1)])
    if len(cols):
        edges = {1: abs(cols.max() - cx), -1: abs(cols.min() - cx)}
        half = max(edges.values())
    else:
        edges = {1: m.get("shw", 4) * 0.5, -1: m.get("shw", 4) * 0.5}
        half = m.get("shw", 4) * 0.5

    for side in (-1, 1):
        for i in range(rows):
            y = top + i
            if y > sp.safe_y1:
                break
            frac = 1.0 - i / float(rows - 1)          # 1 at the tip row
            inner = edges[side] + 0.5
            width = 2.0 + span * (frac ** 1.35)
            if i >= rows - 2:
                inner = 0.0        # bridge the last rows into the torso
            if notch and 2 <= i <= rows - 3 and i % (notch + 1) == 0:
                width *= 0.72
            a = cx + side * inner
            b = cx + side * (inner + width)
            x0 = max(sp.safe_x0, int(round(min(a, b))))
            x1 = min(sp.safe_x1, int(round(max(a, b))))
            if x1 - x0 < 1:
                continue
            sp.box(x0, y, x1, y)
            if i == 0:
                sp.light(x0, y, x1, y)
            elif i == rows - 2:
                sp.shadow(x0, y, x1, y)

def add_ground_shadow(sp):
    """Dim ellipse on the floor under a hovering flyer.

    A true ellipse collapses to a single row at these radii, so the shape is
    drawn as a wide bottom row plus one narrower row above it.  That two-row
    profile is the smallest thing that still reads as an ellipse rather than a
    ruled line, and it leaves clear air between the shadow and the body.
    """
    rx = max(6.0, sp.W * 0.24)
    rows = [(sp.ground, rx), (sp.ground - 1, rx * 0.78)]
    if sp.H >= 64:
        rows = [(sp.ground, rx), (sp.ground - 1, rx), (sp.ground - 2, rx * 0.74)]
    for y, half in rows:
        x0 = int(round(sp.cx - half))
        x1 = int(round(sp.cx + half))
        sp.ground_ellipse((x0 + x1) / 2.0, y, max(0.5, (x1 - x0) / 2.0), 0.5)

# ---------------------------------------------------------------------------
# rebels
# ---------------------------------------------------------------------------


def build_rebels(sp, role, rng):
    if role == "runner":
        return build_runner_dog(sp, rng)
    m = metrics(sp, role, rng)
    cx = sp.cx
    lean = sp.pose["lean"] if role in ("melee", "shooter", "runner") else 0
    m["lean"] = lean
    heavy = role == "heavy"

    biped_legs(sp, m, rng, wide=heavy)
    draw_torso(sp, m, "human", lean)
    draw_head(sp, m, "human", lean, rng)
    add_visor(sp, m, lean)

    if heavy:
        draw_heavy_arms(sp, m)
    else:
        # melee and shooter replace the front arm with a weapon limb
        draw_arms(sp, m, rng, 0, front=role not in ("melee", "shooter"))

    if role == "melee":
        add_claw_arm(sp, m, rng)
    elif role == "shooter":
        add_weapon(sp, None, m, rng)
    elif role == "shield":
        add_shield(sp, m)
    elif role == "flyer":
        add_wings(sp, m, "feather", rng)
        add_ground_shadow(sp)
    elif role == "heavy":
        for s in (-1, 1):
            x0, x1 = span(cx + s * (m["shoulder"] / 2.0), max(4, int(round(m["shoulder"] * 0.24))))
            sp.box(x0, m["torso_top"] - 2, x1,
                   m["torso_top"] + max(2, int(round(m["torso_h"] * 0.12))))
        lx0, lx1 = span(cx - m["chest"] * 0.18, max(2, m["chest"] * 0.34))
        sp.light(lx0, m["torso_top"] + 3, lx1, m["torso_top"] + 3)


def draw_heavy_arms(sp, m):
    """Heavy arms are thick slabs welded to the hull, split by a seam."""
    cx = sp.cx
    aw = max(6, int(round(m["fh"] * 0.16)))
    top = m["torso_top"] + max(3, int(round(m["torso_h"] * 0.20)))
    bot = m["hip_y"] - max(1, int(round(m["torso_h"] * 0.06)))
    for s in (-1, 1):
        x0, x1 = span(cx + s * (m["shoulder"] / 2.0 - aw * 0.20), aw)
        sp.box(x0, top, x1, bot)
        sp.shadow(x0 if s < 0 else x1, top, x0 if s < 0 else x1, bot - 1)
        # seam where the slab meets the hull, so the silhouette stays readable
        seam_x = x1 if s < 0 else x0
        sp.seam(seam_x, top, seam_x, bot)
        # elbow block, wider than the forearm
        ex0, ex1 = span(cx + s * (m["shoulder"] / 2.0 - aw * 0.20), aw + 2)
        sp.box(ex0, bot - max(2, aw // 2), ex1, bot)


# ---------------------------------------------------------------------------
# Runner class (1 tile, 32x32): the lightest swarm unit, race-specific
# ---------------------------------------------------------------------------


def build_runner_dog(sp, rng):
    """rebels runner: a light humanoid scout, leaning forward, thin limbs."""
    m = metrics(sp, "runner", rng)
    lean = 2
    m["lean"] = lean
    biped_legs(sp, m, rng)
    draw_torso(sp, m, "human", lean)
    draw_head(sp, m, "human", lean, rng)
    add_visor(sp, m, lean)
    draw_arms(sp, m, rng, 0)

def build_runner_nymph(sp, rng):
    """swarm runner: teardrop nymph with six short legs and mandibles."""
    cx = sp.cx
    pose = sp.pose
    lift = rng.uniform(-1.0, 1.0) - 1.0 * pose["stride"]
    stretch = 0.86 + 0.07 * pose["bulk"] + 0.05 * pose["wing"]
    # abdomen droplet
    sp.ellipse(cx - 1, 19.5 + lift, 4.4 * stretch, 5.6)
    sp.ellipse(cx - 1, 14.0 + lift, 3.4 * stretch, 3.2)
    sp.ellipse(cx, 10.5 + lift, 2.8, 2.6)         # head
    # segment bands
    sp.shadow(int(cx - 4), int(17 + lift), int(cx + 3), int(17 + lift))
    sp.shadow(int(cx - 3), int(21 + lift), int(cx + 2), int(21 + lift))
    # mandibles
    mand = 1.6 + 0.4 * pose["reach"]
    sp.box(17, int(10 + lift), 17 + int(mand), int(11 + lift))
    sp.box(17, int(12 + lift), 17 + int(mand * 0.8), int(13 + lift))
    sp.acc(18, int(10 + lift), 19, int(11 + lift))
    # antennae, splayed by seed
    sp.line(16, int(8 + lift), 14 - rng.randint(0, 1), int(5 + lift), 1)
    sp.line(17, int(8 + lift), 18 + rng.randint(0, 1), int(5 + lift), 1)
    # six short legs
    for y, x0 in ((15, 13), (18, 12), (21, 12)):
        y = int(y + lift)
        sp.line(x0, y, x0 - 3, y + 3, 2)
        sp.line(x0 - 3, y + 3, x0 - 3, 25, 2)
        sp.line(x0, y, x0 + 2, y + 3, 2)
        sp.line(x0 + 2, y + 3, x0 + 2, 25, 2)
    sp.acc(16, int(10 + lift), 17, int(11 + lift))   # eye


def build_runner_drone(sp, rng):
    """mech runner: a small forward-leaning chassis on thin jointed legs."""
    cx = sp.cx
    lean = rng.choice([1, 1, 2])
    ground = sp.ground
    foot_h = 2
    knee_y = ground - rng.randint(5, 6)
    hip_y = knee_y - rng.randint(5, 6)
    top = hip_y - rng.randint(10, 12)
    w = rng.choice([9, 10, 11])
    block(sp, cx + lean, top, hip_y, w, chamfer=rng.choice([1, 2]))
    sp.light(int(cx - w // 2 + 1), top + 2, int(cx - w // 2 + 1), hip_y - 2)
    sp.shadow(int(cx + w // 2 - 1), top + 3, int(cx + w // 2 - 1), hip_y - 1)
    sp.acc(int(cx + lean + 1), top + 3, int(cx + lean + 2), top + 4)   # eye
    sp.box(int(cx + lean - 2), top - 2, int(cx + lean), top - 1)       # antenna

    # Thin legs, alternating fore/aft so the silhouette reads as a stride.
    for s, kx, fx in ((-1, -2, -3), (1, 2, 3)):
        hx = int(cx + lean * 0.5 + s * 2)
        sp.line(hx, hip_y, hx + kx, knee_y, width=2)
        sp.line(hx + kx, knee_y, hx + fx, ground - foot_h, width=2)
        sp.box(hx + fx - 1, ground - foot_h + 1, hx + fx + 1, ground)

    # Thin arms, the leading one bent forward.
    ay = top + 3
    left = int(cx + lean - w // 2)
    right = int(cx + lean + w // 2)
    # trailing arm: hangs straight down, one pixel clear of the hull
    sp.box(left - 3, ay, left - 2, ay + 4)
    sp.box(left - 4, ay + 5, left - 2, ay + 6)
    # leading arm: elbow out, forearm angled forward
    sp.box(right + 2, ay, right + 3, ay + 2)
    sp.box(right + 2, ay + 3, right + 5, ay + 4)
    sp.box(right + 5, ay + 2, right + 6, ay + 4)

def build_runner_tentacle(sp, rng):
    """xenos runner: sharp droplet with two or three trailing tentacles."""
    cx = sp.cx
    lean = rng.randint(-1, 1)
    top = 7 + rng.randint(-1, 1)
    wide = 4 + rng.choice([-1, 0, 0, 1])
    sp.poly([(cx + lean, top), (cx + wide, 13), (cx + wide - 1, 19), (cx + lean, 21),
             (cx - wide + 1, 19), (cx - wide, 13)])
    sp.poly([(cx + lean, 12), (cx + wide + 1, 16), (cx + 2, 19), (cx, 19),
             (cx - 2, 19), (cx - wide - 1, 16)])
    sp.light(int(cx - 2), top + 4, int(cx - 1), 16)
    # tentacles
    sp.line(cx - 2, 19, cx - 3 - rng.randint(0, 2), 25, 2)
    sp.line(cx, 20, cx + rng.randint(-1, 1), 26, 2)
    sp.line(cx + 2, 19, cx + 3 + rng.randint(0, 2), 24, 2)
    sp.acc(int(cx - 1), top + 4, int(cx + 1), top + 6)


def build_runner_crawler(sp, rng):
    """undying runner: a flattened crawler dragging its limbs."""
    skew = rng.randint(-1, 1)
    hump = rng.randint(0, 1)
    sp.poly([(5, 18), (10, 15 - hump), (20, 15), (25 + skew, 17), (24, 21),
             (16, 22), (7, 21)])
    sp.ellipse(22 + skew, 17, 3.0, 2.6)          # skull
    sp.box(24 + skew, 17, 26 + skew, 18)         # jaw
    # trailing limbs, deliberately uneven
    sp.line(9, 21, 6, 25, 2)
    sp.line(12, 21, 11 + rng.randint(-1, 1), 26, 2)
    sp.line(18, 21, 19, 25, 2)
    sp.line(20, 20, 23, 24 + rng.randint(-1, 1), 2)
    # torn growths on the back
    sp.poly([(10, 15), (11, 11 - rng.randint(0, 2)), (13, 15)])
    sp.poly([(15, 15), (16, 12), (17, 15)])
    sp.acc(23 + skew, 16, 24 + skew, 17)


RUNNER_BUILDERS = {
    "rebels": build_runner_dog,
    "swarm": build_runner_nymph,
    "mech": build_runner_drone,
    "xenos": build_runner_tentacle,
    "undying": build_runner_crawler,
}


# ---------------------------------------------------------------------------
# swarm: segmented insect carapace, jaw limbs, antennae
# ---------------------------------------------------------------------------


def build_swarm(sp, role, rng):
    """Insect: teardrop carapace, six thin legs, heavy jaws on melee.

    Everything is mirrored about the centre column.  Legs are the load-bearing
    feature of the silhouette, so they get a fixed share of the canvas width and
    are drawn last, over the carapace edge, where the outline pass can separate
    them from each other.
    """
    if role == "runner":
        return RUNNER_BUILDERS["swarm"](sp, rng)

    cx = sp.cx
    ground = sp.ground
    heavy = role == "heavy"
    pose = sp.pose
    fh = int(round((ground - sp.safe_y0 + 1) * (0.94 if heavy else 0.86)
                   * pose["scale"]))
    top = ground - fh + 1

    head_r = max(3.0, fh * (0.125 if heavy else 0.105) * rng.uniform(0.88, 1.12))
    head_cy = top + head_r
    thorax_cy = top + fh * rng.uniform(0.27, 0.33)
    abdomen_cy = top + fh * rng.uniform(0.52, 0.60)

    abd_rx = max(3.5, fh * (0.28 if heavy else 0.175) * (1.0 + 0.10 * pose["bulk"])
                 * rng.uniform(0.85, 1.15))
    abd_ry = fh * (0.19 if heavy else 0.15) * rng.uniform(0.88, 1.12)

    # Teardrop: widest at the abdomen, narrowing through the thorax to the head.
    sp.ellipse(cx, abdomen_cy + abd_ry * 0.55, abd_rx * 0.72, abd_ry * 0.62)
    sp.ellipse(cx, abdomen_cy, abd_rx, abd_ry)
    sp.ellipse(cx, abdomen_cy - abd_ry * 0.78, abd_rx * 0.62, abd_ry * 0.62)
    sp.ellipse(cx, thorax_cy, abd_rx * 0.44, fh * 0.078)
    sp.ellipse(cx, head_cy, head_r, head_r * 0.95)

    # Two shadow bands read as three abdominal plates.
    for ty in (abdomen_cy - abd_ry * 0.30, abdomen_cy + abd_ry * 0.32):
        sp.shadow(int(cx - abd_rx * 0.7), int(ty), int(cx + abd_rx * 0.7), int(ty))

    # Antennae: two pixels wide, mirrored, or they read as scratches.
    for sg in (-1, 1):
        sp.line(cx + sg * 2, head_cy - head_r + 1,
                cx + sg * (fh * 0.10), top + 1, width=2)

    # Six legs, three mirrored pairs.  Each leg is a straight 2px stroke from
    # the carapace edge to its own foot position, and the feet are spread over
    # the usable half-width so the three per side land on separate ground
    # columns instead of fusing into one slab.
    leg_w = 2
    room = max(4.0, sp.safe_x1 - cx - leg_w) * rng.uniform(0.94, 1.06)
    # The shield plate hangs in front of the body, so legs may not poke out past
    # its left edge - they would read as spurs growing out of the shield.
    left_room = room
    if role == "shield":
        shw = abd_rx * 1.9
        sw = max(11, int(round(fh * (0.30 + 0.02 * pose["bulk"]))))
        x_right = int(round(cx - shw / 2.0)) - 1
        x_left = max(sp.safe_x0 + 1, x_right - sw)
        left_room = max(3.0, cx - x_left - 2)
    hip_y = top + fh * rng.uniform(0.46, 0.54)
    for i, f in enumerate((0.34, 0.67, 1.00)):
        hip_x = cx + abd_rx * 0.55
        sp.line(hip_x, hip_y, cx + f * room, ground, width=leg_w)
        sp.line(2 * cx - hip_x, hip_y, cx - f * left_room, ground, width=leg_w)

    # Eyes as a mirrored pair keeps the face symmetric.
    for sg in (-1, 1):
        ex = int(cx + sg * head_r * 0.42)
        sp.acc(ex, int(head_cy - 1), ex + 1, int(head_cy))

    if role == "melee":
        # Mandibles are the role's read: a long upper jaw and a shorter lower
        # one, separated by a clear two-row bite so they do not fuse into a
        # muzzle.  They start past the head and reach for the right edge.
        cy = int(head_cy)
        start = int(cx + head_r)
        reach = int(min(fh * (0.42 + 0.05 * pose["reach"]), sp.safe_x1 - start))
        if reach >= 4:
            sp.box(start, cy - 3, start + reach, cy - 2)            # upper jaw
            sp.box(start, cy + 2, start + reach - 2, cy + 3)        # lower jaw
            sp.acc(start + reach - 2, cy - 3, start + reach, cy - 2)
            sp.acc(start + reach - 3, cy + 2, start + reach - 2, cy + 3)
    elif role == "shooter":
        # The gun barrel is the role's read: it has to clear the legs and the
        # carapace, so it is drawn to the safe edge rather than to a fraction
        # of the body height.
        y = int(thorax_cy)
        x0 = int(cx + abd_rx * 0.6)
        length = sp.safe_x1 - 1 - x0
        if length >= 2:
            sp.box(x0, y - 1, x0 + length, y + 1)
            sp.acc(x0 + length - 2, y, x0 + length, y + 1)
    elif role == "shield":
        add_shield(sp, dict(fh=fh, shw=abd_rx * 1.9, shoulder_y=thorax_cy,
                            torso_h=fh * 0.22))
    elif role == "flyer":
        add_wings(sp, dict(fh=fh, shw=abd_rx * 1.9, shoulder_y=thorax_cy,
                           torso_h=fh * 0.22), "membrane", rng)
        add_ground_shadow(sp)
    elif role == "heavy":
        # Wide horned carapace; on the 64px canvas it must span at least 48px.
        half_w = max(abd_rx * 1.5, 25.5)
        sp.poly([(cx - half_w, thorax_cy + fh * 0.10),
                 (cx - half_w * 0.45, thorax_cy - fh * 0.16),
                 (cx + half_w * 0.45, thorax_cy - fh * 0.16),
                 (cx + half_w, thorax_cy + fh * 0.10)])
        sp.light(int(cx - half_w * 0.6), int(thorax_cy - fh * 0.10),
                 int(cx + half_w * 0.2), int(thorax_cy - fh * 0.10))

# ---------------------------------------------------------------------------
# mech: boxy hulls, thick limbs, one glowing eye
# ---------------------------------------------------------------------------


def build_mech(sp, role, rng):
    if role == "runner":
        return RUNNER_BUILDERS["mech"](sp, rng)
    m = metrics(sp, role, rng)
    cx = sp.cx
    lean = sp.pose["lean"] if role in ("melee", "shooter") else 0
    m["lean"] = lean
    heavy = role == "heavy"

    biped_legs(sp, m, rng, wide=heavy)
    # boxy hull: no taper, chamfered corners
    sy, hy = m["shoulder_y"], m["hip_y"]
    block(sp, cx + lean, sy, hy, m["shw"], chamfer=2)
    # chest plate + eye slit
    px0, px1 = span(cx + lean, m["shw"] * 0.62)
    sp.light(px0, sy + 2, px1, sy + 2)
    sp.shadow(px0, hy - 2, px1, hy - 2)
    # shoulder blocks
    for s in (-1, 1):
        x0, x1 = span(cx + s * (m["shw"] / 2.0) + lean, max(3, m["shw"] * 0.26))
        sp.box(x0, sy - 2, x1, sy + max(2, int(round(m["torso_h"] * 0.24))))

    draw_head(sp, m, "mech", lean, rng)

    if role == "melee":
        add_claw_arm(sp, m, rng)
    elif role == "shooter":
        add_weapon(sp, biped_arms(sp, m, rng, int(m["fh"] * 0.16)), m, rng)
    elif role == "shield":
        biped_arms(sp, m, rng)
        add_shield(sp, m)
    elif role == "flyer":
        add_wings(sp, m, "panel", rng)
        biped_arms(sp, m, rng)
        add_ground_shadow(sp)
    else:
        biped_arms(sp, m, rng)
        if heavy:
            for s in (-1, 1):
                x0, x1 = span(cx + s * (m["shw"] / 2.0), max(4, int(round(m["shw"] * 0.34))))
                sp.box(x0, m["shoulder_y"] - 3, x1,
                       m["shoulder_y"] + max(3, int(round(m["torso_h"] * 0.28))))
            lx0, lx1 = span(cx, m["shw"] * 0.7)
            sp.light(lx0, m["shoulder_y"] + 4, lx1, m["shoulder_y"] + 5)

    # The eye is stamped last: wings and shoulder armour are drawn over the
    # head area and would otherwise paint the single accent pixel out.
    add_eye(sp, cx + lean, m["head_top"], m["head_h"], m["head_w"])


# ---------------------------------------------------------------------------
# xenos: octahedral bodies narrowing upward, tentacles
# ---------------------------------------------------------------------------


def build_xenos(sp, role, rng):
    if role == "runner":
        return RUNNER_BUILDERS["xenos"](sp, rng)
    cx = sp.cx
    ground = sp.ground
    heavy = role == "heavy"
    pose = sp.pose
    fh = int(round((ground - sp.safe_y0 + 1) * (0.98 if heavy else 0.92)
                   * pose["scale"]))
    top = ground - fh + 1
    body_w = fh * (0.42 if heavy else 0.27) * (1.0 + 0.10 * pose["bulk"])
    if heavy:
        body_w = max(body_w, 24.5)
    mid_y = top + fh * 0.44 * rng.uniform(0.88, 1.12)

    # pointed crown
    crown = rng.uniform(0.88, 1.12)
    sp.poly([(cx, top), (cx + body_w * 0.42 * crown, top + fh * 0.16),
             (cx + body_w, mid_y), (cx, top + fh * 0.30)])
    sp.poly([(cx, top), (cx - body_w * 0.42 * crown, top + fh * 0.16),
             (cx - body_w, mid_y), (cx, top + fh * 0.30)])
    # octahedral thorax
    sp.poly([(cx - body_w, mid_y), (cx, mid_y - fh * 0.14),
             (cx + body_w, mid_y), (cx, mid_y + fh * 0.16)])
    # abdomen wedge
    sp.poly([(cx - body_w * 0.86, mid_y), (cx, mid_y + fh * 0.16),
             (cx + body_w * 0.86, mid_y), (cx, ground - fh * 0.20)])
    sp.light(int(cx - body_w * 0.5), int(top + fh * 0.16), int(cx - body_w * 0.2), int(mid_y))

    # tentacles: uneven lengths, trailing back
    tent = max(2, int(round(fh * 0.045)))
    tips = [(-0.8, rng.uniform(0.85, 1.0)), (-0.4, rng.uniform(0.88, 1.0)),
            (0.15, rng.uniform(0.8, 1.0)), (0.6, rng.uniform(0.7, 0.95))]
    for k, (dx, dl) in enumerate(tips):
        x0 = cx + dx * body_w
        y0 = mid_y + fh * 0.10
        sp.line(x0, y0, x0 + dx * body_w * 0.3, ground - fh * 0.05 * (k + 1), tent)
        sp.line(x0 + dx * body_w * 0.3, ground - fh * 0.05 * (k + 1),
                x0 + dx * body_w * 0.5, ground - fh * 0.02, tent)

    add_eye(sp, cx, top + fh * 0.10, fh * 0.14, body_w)

    if role == "melee":
        for s in (-1, 1):
            sp.line(cx + s * body_w * 0.5, mid_y, cx + body_w * 0.9 + s * 2, mid_y + fh * 0.14, 2)
        sp.acc(int(cx + body_w * 0.8), int(mid_y + fh * 0.12), int(cx + body_w * 0.95), int(mid_y + fh * 0.16))
    elif role == "shooter":
        # A tapered barrel: the read is "long thin thing pointing right", so it
        # runs all the way to the safe edge instead of a fraction of the body.
        y = int(mid_y)
        x0 = int(cx + body_w * 0.7)
        x1 = sp.safe_x1
        sp.box(x0, y - 1, x1, y + 1)
        sp.box(x0, y - 2, x1 - 2, y - 2)
        sp.acc(x1 - 2, y, x1, y + 1)
    elif role == "shield":
        add_shield(sp, dict(fh=fh, shw=body_w * 1.8, shoulder_y=mid_y - fh * 0.12, torso_h=fh * 0.2))
    elif role == "flyer":
        add_wings(sp, dict(fh=fh, shw=body_w * 1.8, shoulder_y=mid_y - fh * 0.10, torso_h=fh * 0.18),
                  "membrane", rng)
        add_ground_shadow(sp)
    elif role == "heavy":
        sp.poly([(cx - body_w * 1.3, mid_y - fh * 0.04), (cx, mid_y - fh * 0.20),
                 (cx + body_w * 1.3, mid_y - fh * 0.04), (cx, mid_y + fh * 0.20)])
        # highlight rides the upper-left facet instead of a flat slab
        for i in range(4):
            t = 0.18 + 0.16 * i
            lx = cx - body_w * (1.05 - 1.35 * t)
            sp.light(int(lx), int(mid_y - fh * 0.18 + fh * 0.22 * t),
                     int(lx) + 2, int(mid_y - fh * 0.18 + fh * 0.22 * t))


# ---------------------------------------------------------------------------
# undying: asymmetric, hanging growths, torn contours
# ---------------------------------------------------------------------------


def build_undying(sp, role, rng):
    if role == "runner":
        return RUNNER_BUILDERS["undying"](sp, rng)
    cx = sp.cx
    ground = sp.ground
    heavy = role == "heavy"
    pose = sp.pose
    fh = int(round((ground - sp.safe_y0 + 1) * (0.98 if heavy else 0.92)
                   * pose["scale"]))
    top = ground - fh + 1
    unit = 1 if sp.W < 48 else 2

    # broken axis: each band is offset differently
    d_head = (1 + 0.5 * pose["lean"]) * rng.choice([-1, 1]) * unit
    d_torso = (2 + 0.5 * pose["lean"]) * rng.choice([-1, 1]) * unit
    d_hip = (1 + 0.4 * pose["stride"]) * rng.choice([-1, 1]) * unit

    body_w = fh * (0.34 if heavy else 0.24) * (1.0 + 0.10 * pose["bulk"])
    if heavy:
        body_w = max(body_w, 16.5)
    head_r = fh * (0.13 if heavy else 0.11) * rng.uniform(0.88, 1.12)
    head_cy = top + head_r
    torso_top = head_cy + head_r * 0.7
    torso_bot = ground - fh * rng.uniform(0.30, 0.38)
    hip_y = ground - fh * rng.uniform(0.17, 0.23)

    # hunched hip mass
    sp.ellipse(cx + d_hip, hip_y, body_w * 1.15, fh * 0.11)
    # kinked torso slab
    sp.poly([(cx + d_torso - body_w, torso_top), (cx + d_torso + body_w * 0.86, torso_top - fh * 0.04),
             (cx + d_torso + body_w * 0.7, torso_bot), (cx + d_torso - body_w * 0.7, torso_bot + fh * 0.03)])
    # crooked neck and offset skull
    sp.line(cx + d_head, head_cy + head_r * 0.5, cx + d_torso, torso_top, max(2, int(fh * 0.05)))
    sp.ellipse(cx + d_head, head_cy, head_r, head_r * 0.92)
    sp.box(int(cx + d_head + head_r * 0.6), int(head_cy), int(cx + d_head + head_r * 1.3), int(head_cy + 1))

    # legs: one straight, one bent
    lw = max(2, int(round(fh * (0.06 if heavy else 0.045))))
    lx1 = cx + d_hip - body_w * 0.5
    lx2 = cx + d_hip + body_w * 0.6
    sp.line(lx1, hip_y, lx1 - fh * 0.01, ground, lw)
    sp.line(lx2, hip_y, lx2 + fh * 0.05, ground - fh * 0.10, lw)
    sp.line(lx2 + fh * 0.05, ground - fh * 0.10, lx2 + fh * 0.02, ground, lw)
    for lx in (lx1, lx2 + fh * 0.02):
        sp.box(int(lx) - lw, ground - 1, int(lx) + lw + 2, ground)

    # arms, both trailing low
    sp.line(cx + d_torso - body_w, torso_top + fh * 0.06, cx + d_torso - body_w * 1.4, torso_bot + fh * 0.10, lw)
    sp.line(cx + d_torso + body_w * 0.8, torso_top + fh * 0.08, cx + d_torso + body_w * 1.2, torso_bot, lw)

    # hanging growths on the left flank
    for i in range(rng.randint(1, 3)):
        gx = cx + d_torso - body_w * (0.7 + 0.25 * i)
        gy = torso_bot - fh * (0.02 + 0.05 * i)
        glen = fh * rng.uniform(0.10, 0.18)
        gw = max(2, int(round(fh * 0.045)))
        sp.line(gx, gy, gx - gw * 0.5, gy + glen, gw)
        sp.ellipse(gx - gw * 0.5, gy + glen, gw * 0.9, gw * 1.1)
        tip_x, tip_y = int(gx - gw * 0.5), int(gy + glen + gw * 0.6)
        sp.acc(tip_x, tip_y, tip_x + 1, tip_y)

    # torn spikes on the right silhouette
    for _ in range(rng.randint(1, 3)):
        sx = cx + d_torso + body_w * rng.uniform(0.75, 1.05)
        sy = torso_top + (torso_bot - torso_top) * rng.uniform(0.15, 0.75)
        sp.poly([(sx, sy), (sx + fh * rng.uniform(0.05, 0.09), sy - fh * 0.03),
                 (sx, sy + fh * rng.uniform(0.04, 0.07))])

    # sunken eye
    eye = max(2, int(round(fh * 0.05)))
    sp.acc(int(cx + d_head + head_r * 0.2), int(head_cy - eye * 0.5),
           int(cx + d_head + head_r * 0.2) + eye, int(head_cy - eye * 0.5) + eye)

    if role == "melee":
        tip_x = cx + d_torso + body_w * 1.9
        sp.line(cx + d_torso + body_w * 0.9, torso_top + fh * 0.12,
                tip_x, torso_top + fh * 0.22, max(3, lw + 1))
        sp.acc(int(tip_x) - 1, int(torso_top + fh * 0.20),
               int(tip_x), int(torso_top + fh * 0.23))
    elif role == "shooter":
        # A grafted limb-weapon: it must clear the torso, so it runs to the
        # safe edge rather than stopping at a fraction of the body height.
        y = int(torso_top + fh * 0.14)
        x0 = int(cx + d_torso + body_w * 0.9)
        x1 = sp.safe_x1
        sp.box(x0, y - 1, x1, y + 1)
        sp.box(x0 + 1, y + 2, x1 - 1, y + 2)
        sp.acc(x1 - 1, y - 1, x1, y + 1)
    elif role == "shield":
        add_shield(sp, dict(fh=fh, shw=body_w * 2.0, shoulder_y=torso_top + fh * 0.04,
                            torso_h=fh * 0.2))
    elif role == "flyer":
        add_wings(sp, dict(fh=fh, shw=body_w * 2.0, shoulder_y=torso_top + fh * 0.02,
                           torso_h=fh * 0.2), "tattered")
        add_ground_shadow(sp)
    elif role == "heavy":
        sp.poly([(cx + d_torso - body_w * 1.5, torso_top + fh * 0.10),
                 (cx + d_torso + body_w * 1.2, torso_top + fh * 0.04),
                 (cx + d_torso + body_w * 1.0, torso_bot), (cx + d_torso - body_w * 1.2, torso_bot)])
        sp.light(int(cx + d_torso - body_w), int(torso_top + fh * 0.10),
                 int(cx + d_torso + body_w * 0.4), int(torso_top + fh * 0.12))


# ---------------------------------------------------------------------------
# rebels crouch (32x32, only rebels): a hunched human, head tucked down
# ---------------------------------------------------------------------------


def build_crouch(sp, rng):
    cx = sp.cx
    ground = sp.ground
    # tucked legs: thighs horizontal, shins vertical
    sp.box(int(cx - 5), ground - 7, int(cx + 1), ground - 5)
    sp.box(int(cx - 5), ground - 5, int(cx - 3), ground)
    sp.box(int(cx + 1), ground - 6, int(cx + 4), ground)
    # compact torso, pitched forward
    sp.poly([(cx - 4, ground - 13), (cx + 3, ground - 15), (cx + 6, ground - 12),
             (cx + 5, ground - 7), (cx - 4, ground - 7)])
    # head tucked between the shoulders
    sp.ellipse(cx + 3, ground - 16.5, 3.0, 2.6)
    sp.box(int(cx + 5), int(ground - 17), int(cx + 7), int(ground - 16))
    # arms braced forward on the knee
    sp.line(cx + 4, ground - 12, cx + 7, ground - 9, 2)
    sp.line(cx - 3, ground - 12, cx - 5, ground - 8, 2)
    # accent visor
    sp.acc(int(cx + 4), int(ground - 17), int(cx + 6), int(ground - 16))
# ---------------------------------------------------------------------------
# Dead-frame derivation.  Never redrawn: the live frame is rotated 90 degrees,
# bottom-aligned inside a canvas with swapped dimensions, and the outline along
# the new bottom edge is dropped so the body rests on the ground.
# ---------------------------------------------------------------------------


def rotate_role(role):
    """Rotate the role map 90 degrees so the character lies on its back."""
    return np.rot90(role, k=1)


def drop_bottom_outline(role):
    """Drop the contour along the new bottom edge of a rotated frame.

    Peels consecutive outline rows from the bottom of each column (heavy roles
    carry a 2px contour, and a diagonal edge stacks several rows in one column).
    """
    out = role.copy()
    h, w = out.shape
    body = (out != 0)
    for x in range(w):
        col = np.where(body[:, x])[0]
        while len(col) and out[col[-1], x] == OUTLINE and \
                (out[col, x] != OUTLINE).sum() > 1:
            out[col[-1], x] = 0
            col = col[:-1]
    return out

def drop_thin_outline(role):
    """Remove 1px-wide contour slivers left over from the rotation.

    A column of pure outline with empty pixels on both sides is a fragment of the
    old contour, not a silhouette edge: it violates the >=2x2 detail rule and
    would float as debris next to the corpse.
    """
    out = role.copy()
    for _ in range(2):
        pad = np.zeros((out.shape[0], out.shape[1] + 2), dtype=out.dtype)
        pad[:, 1:-1] = out
        lone = (out == OUTLINE) & (pad[:, :-2] == 0) & (pad[:, 2:] == 0)
        if not lone.any():
            break
        out[lone] = 0
    return out

def derive_dead(role, live_w, live_h, scheme):
    """Rotate, bottom-align, drop the bottom outline, and colour."""
    rot = rotate_role(role)                      # shape (live_w, live_h)
    dead_h, dead_w = rot.shape
    rot = drop_bottom_outline(rot)
    rot = drop_thin_outline(rot)

    body = rot != 0
    rows = np.where(body.any(axis=1))[0]
    cols = np.where(body.any(axis=0))[0]
    if len(rows) == 0:
        return rot, role_to_rgba(rot, scheme)

    # Bottom-align to the live floor line (h-1-MARGIN). The contour under the
    # body was peeled, so the body paint itself now sits where the live outline
    # used to end and the corpse rests on the same ground plane.
    canvas = np.zeros_like(rot)
    shift_y = (dead_h - 1 - MARGIN) - rows[-1]
    shift_x = int(round((dead_w - 1) / 2.0 - (cols[0] + cols[-1]) / 2.0))
    ys, xs = np.where(body)
    ys2 = ys + shift_y
    xs2 = xs + shift_x
    keep = (ys2 >= 0) & (ys2 < dead_h) & (xs2 >= 0) & (xs2 < dead_w)
    canvas[ys2[keep], xs2[keep]] = rot[ys[keep], xs[keep]]
    return canvas, role_to_rgba(canvas, scheme)


def settle_corpse(role):
    """Re-seat a degraded corpse on its body paint and drop leftover specks.

    `degrade` eats pixels from random clusters, so a torn edge can leave a
    column of pure outline as the lowest thing in the frame - the corpse then
    visually floats on a one-pixel spike.  Peel those outline rows, remove the
    1px slivers that nibbling produces, and bottom-align to the floor again.
    """
    out = drop_bottom_outline(role)
    out = drop_thin_outline(out)
    body = out != 0
    for _ in range(2):
        n = np.zeros_like(body, dtype=np.int8)
        n[1:, :] += body[:-1, :]
        n[:-1, :] += body[1:, :]
        n[:, 1:] += body[:, :-1]
        n[:, :-1] += body[:, 1:]
        lone = body & (n == 0)
        if not lone.any():
            break
        out[lone] = 0
        body = out != 0
    rows = np.where(body.any(axis=1))[0]
    if not len(rows):
        return out
    shift = (out.shape[0] - 1 - MARGIN) - rows[-1]
    if shift:
        moved = np.zeros_like(out)
        ys, xs = np.where(body)
        ys2 = ys + shift
        keep = (ys2 >= 0) & (ys2 < out.shape[0])
        moved[ys2[keep], xs[keep]] = out[ys[keep], xs[keep]]
        out = moved
    return out

def degrade(role, rng, stage):
    """Eat random pixel clusters; stage 2 nibbles, stage 3 tears it apart."""
    out = role.copy()
    total = int((role != 0).sum())
    if total == 0:
        return out
    budget = int(total * (0.10 if stage == 2 else 0.22))
    eaten = 0
    guard = 0
    while eaten < budget and guard < 4000:
        guard += 1
        body = np.where(out != 0)
        if len(body[0]) == 0:
            break
        idx = rng.randrange(len(body[0]))
        cy, cx = int(body[0][idx]), int(body[1][idx])
        rad = rng.randint(1, 2)
        for dy in range(-rad, rad + 1):
            for dx in range(-rad, rad + 1):
                if abs(dy) + abs(dx) > rad + 1:
                    continue
                y, x = cy + dy, cx + dx
                if 0 <= y < out.shape[0] and 0 <= x < out.shape[1] and out[y, x] != 0:
                    out[y, x] = 0
                    eaten += 1
    return out


def fade_role(role, rng, amount):
    """Palette-preserving fade: light->mid, some mid->shadow, accent->mid."""
    out = role.copy()
    if amount <= 0:
        return out
    out[role == LIGHT] = MID
    noise = np.random.default_rng(rng.getrandbits(32)).random(role.shape)
    pick = (role == MID) & (noise < amount)
    out[pick] = SHADOW
    out[role == ACCENT] = MID
    return out


# ---------------------------------------------------------------------------
# Frame generation
# ---------------------------------------------------------------------------


BUILDERS = {
    "rebels": build_rebels,
    "swarm": build_swarm,
    "mech": build_mech,
    "xenos": build_xenos,
    "undying": build_undying,
}


def build_live(race, role, variant):
    w, h = ROLE_CANVAS[role]
    sp = Sprite(w, h, outline=ROLE_OUTLINE[role])
    rng = random.Random(f"{race}:{role}:{variant}")
    sp.pose = dict(POSES[variant % len(POSES)])
    if role == "flyer":
        # A flyer hovers.  Raising the floor before drawing keeps every builder
        # working in its own coordinates and, unlike shifting the finished
        # sprite up, cannot clip the head (and with it the accent eye) off the
        # top of the canvas.
        sp.ground = sp.safe_y1 - (5 + variant)
    BUILDERS[race](sp, role, rng)
    if role == "flyer":
        sp.ground = sp.safe_y1
        sp.ground_shadow[:] = False
        add_ground_shadow(sp)
    return sp, sp.render()


def save_frame(path, rgba):
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(rgba, mode="RGBA").save(path)


def generate_all():
    # Only clear what this generator owns.  This is the legacy procedural atlas
    # producer: its outputs live under assets/sprites/ (the old procedural tree,
    # now removed from the shipped asset set).  It is imported only for its
    # shared SCHEMES/ROLES constants by generate_enemy_fallbacks.py, not run.
    if (ASSETS / "sprites").exists():
        shutil.rmtree(ASSETS / "sprites")
    for stale in ("atlas.png", "manifest.json", "palettes.json"):
        (ASSETS / stale).unlink(missing_ok=True)
    ASSETS.mkdir(parents=True, exist_ok=True)

    frames = []

    def add(rel, role_map, scheme, tags):
        rgba = role_to_rgba(role_map, scheme)
        save_frame(ASSETS / rel, rgba)
        frames.append({"path": rel, "w": role_map.shape[1],
                       "h": role_map.shape[0], "tags": tags})

    for race in RACES:
        for role in ROLES:
            w, h = ROLE_CANVAS[role]
            for variant in range(VARIANTS):
                sp, role_map = build_live(race, role, variant)
                scheme = scheme_for(race, role)
                base = f"sprites/{race}/{role}/{variant}"

                add(f"{base}.png", role_map, scheme,
                    {"race": race, "role": role, "size": f"{w}x{h}", "canvas": f"{w}x{h}", "dead": False})

                # The hover shadow is a ground decal, not part of the corpse:
                # rotating it would turn the ellipse into a vertical stripe.
                corpse_src = role_map.copy()
                corpse_src[sp.ground_shadow] = 0

                # Dead frames: always derived from the live frame, never redrawn.
                # The undying corpse decays through three stages (only the first
                # stage gets a dark pass); its runner is already a prone crawler,
                # so it leaves no corpse frame.
                if race == "undying":
                    if role == "runner":
                        continue
                    rng = random.Random(f"dead:{race}:{role}:{variant}")
                    stage1, _ = derive_dead(corpse_src, w, h, scheme)
                    add(f"{base}_dead1.png", stage1, scheme,
                        {"race": race, "role": role, "size": f"{h}x{w}", "canvas": f"{h}x{w}", "dead": True})
                    add(f"{base}_dead1_dark.png", stage1, darken(scheme),
                        {"race": race, "role": role, "size": f"{h}x{w}", "canvas": f"{h}x{w}", "dead": True})
                    prev = stage1
                    for stage in (2, 3):
                        prev = settle_corpse(degrade(prev, rng, stage))
                        add(f"{base}_dead{stage}.png", fade_role(prev, rng, 0.35), scheme,
                            {"race": race, "role": role, "size": f"{h}x{w}", "canvas": f"{h}x{w}", "dead": True})
                else:
                    dead, _ = derive_dead(corpse_src, w, h, scheme)
                    add(f"{base}_dead.png", dead, scheme,
                        {"race": race, "role": role, "size": f"{h}x{w}", "canvas": f"{h}x{w}", "dead": True})
                    add(f"{base}_dead_dark.png", dead, darken(scheme),
                        {"race": race, "role": role, "size": f"{h}x{w}", "canvas": f"{h}x{w}", "dead": True})

        # rebels crouch (32x32)
        if race == "rebels":
            for variant in range(8):
                sp = Sprite(32, 32, outline=1)
                rng = random.Random(f"crouch:{variant}")
                build_crouch(sp, rng)
                add(f"sprites/rebels/runner/{variant}_crouch.png", sp.render(),
                    scheme_for("rebels", "runner"),
                    {"race": "rebels", "role": "runner", "size": "32x32",
                     "canvas": "32x32", "dead": False, "crouch": True})

    return frames


# ---------------------------------------------------------------------------
# Atlas
# ---------------------------------------------------------------------------


def pack_atlas(frames, padding=2, width=512):
    order = sorted(frames, key=lambda f: (-f["h"], -f["w"], f["path"]))
    x = y = row_h = 0
    placements = {}
    for f in order:
        if x + f["w"] > width and x > 0:
            y += row_h + padding
            x = row_h = 0
        placements[f["path"]] = (x, y)
        x += f["w"] + padding
        row_h = max(row_h, f["h"])
    atlas_w = max(px + f["w"] for f in order for px, _ in [placements[f["path"]]])
    atlas_h = y + row_h
    atlas = np.zeros((atlas_h, atlas_w, 4), dtype=np.uint8)
    for f in order:
        px, py = placements[f["path"]]
        img = np.array(Image.open(ASSETS / f["path"]).convert("RGBA"))
        atlas[py:py + f["h"], px:px + f["w"]] = img
        f["atlas"] = {"x": px, "y": py, "w": f["w"], "h": f["h"]}
    return Image.fromarray(atlas, mode="RGBA"), frames


def write_manifest(frames):
    out = {"atlas": "atlas.png", "padding": 2, "frame_count": len(frames), "frames": []}
    for f in frames:
        a = f["atlas"]
        out["frames"].append({
            "path": f["path"], "x": a["x"], "y": a["y"], "w": a["w"], "h": a["h"],
            "anchor": {"x": a["w"] / 2.0, "y": float(a["h"])},
            "tags": f["tags"],
        })
    (ASSETS / "manifest.json").write_text(json.dumps(out, indent=2), encoding="utf-8")


def write_palettes():
    out = {"master_map_size": 64,
           "master_map": {n: [hex_of(c) for c in s] for n, s in COLOR_MAP.items()},
           "races": {}}
    def dump(schemes):
        return [{"name": p["name"], "base_family": p["base"],
                 "accent_family": p["accent_family"],
                 "outline": hex_of(p["outline"]), "shadow": hex_of(p["shadow"]),
                 "mid": hex_of(p["mid"]), "light": hex_of(p["light"]),
                 "accent": hex_of(p["accent"])} for p in schemes]

    for race in RACES:
        # `schemes` is the canonical three; `dark_schemes` are the same five
        # roles shifted one step down the master map, used by *_dark frames.
        out["races"][race] = {"schemes": dump(SCHEMES[race]),
                              "dark_schemes": dump(DARK_SCHEMES[race])}
    (ASSETS / "palettes.json").write_text(json.dumps(out, indent=2), encoding="utf-8")


# ---------------------------------------------------------------------------
# Verification
# ---------------------------------------------------------------------------


def verify(frames):
    r = {"errors": [], "alpha_ok": True, "size_ok": True, "palette_ok": True,
         "dead_ok": True, "heavy_ok": True, "crouch_ok": True,
         "margin_ok": True, "atlas_ok": True, "manifest_ok": True,
         "variant_ok": True, "variety_ok": True, "shadow_ok": True,
         "accent_ok": True, "eye_ok": True, "silhouette_ok": True,
         "asymmetry_ok": True, "count": len(frames)}

    def fail(key, msg):
        r[key] = False
        r["errors"].append(msg)

    # Palette purity is checked against the 64-colour master map itself, so a
    # derived dark tint can never sneak in an off-map RGB triple.
    allowed = set(ALL_COLORS)
    scheme_colors = set()
    for race in RACES:
        for s in SCHEMES[race] + DARK_SCHEMES[race]:
            scheme_colors |= {s[n] for n in ROLE_NAMES}
    if not scheme_colors <= allowed:
        fail("palette_ok", f"scheme colours outside master map: {scheme_colors - allowed}")

    live_sizes = {}
    dead_sizes = {}
    for f in frames:
        img = Image.open(ASSETS / f["path"])
        arr = np.array(img.convert("RGBA"))
        if img.mode != "RGBA":
            fail("alpha_ok", f"{f['path']}: mode {img.mode}")
        alpha = arr[:, :, 3]
        if not np.all((alpha == 0) | (alpha == 255)):
            fail("alpha_ok", f"{f['path']}: partial alpha")
        if alpha[0].sum() or alpha[-1].sum() or alpha[:, 0].sum() or alpha[:, -1].sum():
            fail("alpha_ok", f"{f['path']}: border not empty")

        cw, ch = f["tags"]["canvas"].split("x")
        if arr.shape[:2] != (int(ch), int(cw)):
            fail("size_ok", f"{f['path']}: {arr.shape[1]}x{arr.shape[0]} != {cw}x{ch}")

        opaque = alpha == 255
        colors = {tuple(c) for c in arr[opaque][:, :3]}
        if not colors <= allowed:
            fail("palette_ok", f"{f['path']}: off-palette {colors - allowed}")

        if f["tags"]["dead"]:
            if opaque.sum() < 20:
                fail("dead_ok", f"{f['path']}: too few opaque px ({opaque.sum()})")
            ys, xs = np.where(opaque)
            if len(xs) and (xs.min() < 0 or ys.min() < 0 or xs.max() >= arr.shape[1]
                            or ys.max() >= arr.shape[0]):
                fail("dead_ok", f"{f['path']}: out of canvas")
            # bottom-aligned check
            if len(ys) and ys.max() > arr.shape[0] - MARGIN - 1:
                fail("dead_ok", f"{f['path']}: not bottom aligned ({ys.max()})")

    # dead canvas must be the swapped live canvas
    for f in frames:
        key = (f["tags"]["race"], f["tags"]["role"], f["path"])
        if not f["tags"]["dead"] and "crouch" not in f["path"]:
            live_sizes[(f["tags"]["race"], f["tags"]["role"], Path(f["path"]).stem)] = (
                f["tags"]["canvas"])
    for f in frames:
        if not f["tags"]["dead"]:
            continue
        stem = Path(f["path"]).name.split("_dead")[0]
        lk = (f["tags"]["race"], f["tags"]["role"], stem)
        if lk in live_sizes:
            lw, lh = live_sizes[lk].split("x")
            if f["tags"]["canvas"] != f"{lh}x{lw}":
                fail("dead_ok", f"{f['path']}: canvas {f['tags']['canvas']} != {lh}x{lw}")

    # 4px border must stay clear on live frames (dead frames sit on the floor)
    for f in frames:
        if f["tags"]["dead"]:
            continue
        arr = np.array(Image.open(ASSETS / f["path"]).convert("RGBA"))
        alpha = arr[:, :, 3] == 255
        if not alpha.any():
            fail("margin_ok", f"{f['path']}: empty frame")
            continue
        ys, xs = np.where(alpha)
        if (xs.min() < MARGIN or ys.min() < MARGIN
                or xs.max() > arr.shape[1] - 1 - MARGIN
                or ys.max() > arr.shape[0] - 1 - MARGIN):
            fail("margin_ok", f"{f['path']}: margin < {MARGIN}px")

    # heavy width and crouch height
    for f in frames:
        if f["tags"]["role"] != "heavy" or f["tags"]["dead"] or "crouch" in f["path"]:
            continue
        arr = np.array(Image.open(ASSETS / f["path"]).convert("RGBA"))
        ys, xs = np.where(arr[:, :, 3] == 255)
        if len(xs) and (xs.max() - xs.min() + 1) < 48:
            fail("heavy_ok", f"{f['path']}: heavy width {xs.max() - xs.min() + 1} < 48")
    for f in frames:
        if "crouch" not in f["path"]:
            continue
        arr = np.array(Image.open(ASSETS / f["path"]).convert("RGBA"))
        ys, xs = np.where(arr[:, :, 3] == 255)
        if len(ys) and (ys.max() - ys.min() + 1) > 40:
            fail("crouch_ok", f"{f['path']}: crouch height {ys.max() - ys.min() + 1} > 40")

    # every race/role pair must expose exactly VARIANTS live frames
    seen = {}
    for f in frames:
        if f["tags"]["dead"] or f["tags"].get("crouch"):
            continue
        key = (f["tags"]["race"], f["tags"]["role"])
        seen[key] = seen.get(key, 0) + 1
    for race in RACES:
        for role in ROLES:
            n = seen.get((race, role), 0)
            if n != VARIANTS:
                fail("variant_ok", f"{race}/{role}: {n} variants != {VARIANTS}")

    # every frame must use colours from one single scheme, so a palette swap
    # repaints a whole role without touching its shapes
    for f in frames:
        arr = np.array(Image.open(ASSETS / f["path"]).convert("RGBA"))
        colors = {tuple(c) for c in arr[arr[:, :, 3] == 255][:, :3]}
        ok = any(colors <= {sc[n] for n in ROLE_NAMES}
                 for race in RACES for sc in SCHEMES[race] + DARK_SCHEMES[race])
        if not ok:
            fail("palette_ok", f"{f['path']}: mixes more than one scheme")

    # variants of one role must differ in silhouette, not by a pixel or two
    by_role = {}
    for f in frames:
        if f["tags"]["dead"] or f["tags"].get("crouch"):
            continue
        by_role.setdefault((f["tags"]["race"], f["tags"]["role"]), []).append(f["path"])
    for (race, role), paths in by_role.items():
        imgs = [np.array(Image.open(ASSETS / p).convert("RGBA")) for p in paths]
        for i in range(len(imgs)):
            for j in range(i + 1, len(imgs)):
                diff = float((imgs[i] != imgs[j]).mean())
                if diff < 0.015:
                    fail("variety_ok",
                         f"{race}/{role}: variants {i} and {j} only {diff:.1%} apart")

    # flyers hover: a dim ellipse of shadow sits on the floor under the body.
    # The ellipse must be two rows, wider at the floor than above, with a clear
    # row of air between it and the body - a one-row shadow reads as a ruler
    # line and a cone reads as a second body.
    for f in frames:
        if f["tags"]["role"] != "flyer" or f["tags"]["dead"]:
            continue
        arr = np.array(Image.open(ASSETS / f["path"]).convert("RGBA"))
        alpha = arr[:, :, 3] == 255
        ys, xs = np.where(alpha)
        floor = ys.max()
        rows = [int(alpha[y].sum()) for y in range(max(0, floor - 3), floor + 1)]
        if rows[-2] == 0 or rows[-1] <= rows[-2]:
            fail("shadow_ok", f"{f['path']}: flyer shadow is not a flat ellipse ({rows})")
        if rows[0] != 0 and rows[1] != 0:
            fail("shadow_ok", f"{f['path']}: no air between flyer body and shadow")

    live = [f for f in frames if not f["tags"]["dead"] and not f["tags"].get("crouch")]

    # A frame whose eye is clipped by the canvas edge has no accent pixel left.
    # This catches any builder that draws past the top of the sprite.
    for f in live:
        arr = np.array(Image.open(ASSETS / f["path"]).convert("RGBA"))
        scheme = scheme_for(f["tags"]["race"], f["tags"]["role"])
        accent = np.array(scheme["accent"], dtype=np.uint8)
        mask = (arr[:, :, 3] == 255) & np.all(arr[:, :, :3] == accent, axis=2)
        if not mask.any():
            fail("accent_ok", f"{f['path']}: no accent pixel (eye lost)")

    # mech has exactly one glowing eye: the topmost accent blob is small and
    # sits on the body axis.  Later accents (muzzle, claw tip, shield boss) are
    # allowed by the palette rules but must not be the topmost one.
    def blobs(mask):
        seen = np.zeros_like(mask)
        found = []
        h, w = mask.shape
        for y in range(h):
            for x in range(w):
                if mask[y, x] and not seen[y, x]:
                    stack = [(y, x)]
                    seen[y, x] = True
                    px = []
                    while stack:
                        cy, cx = stack.pop()
                        px.append((cy, cx))
                        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                            ny, nx = cy + dy, cx + dx
                            if 0 <= ny < h and 0 <= nx < w and mask[ny, nx] and not seen[ny, nx]:
                                seen[ny, nx] = True
                                stack.append((ny, nx))
                    found.append(px)
        return found

    for f in live:
        if f["tags"]["race"] != "mech":
            continue
        arr = np.array(Image.open(ASSETS / f["path"]).convert("RGBA"))
        scheme = scheme_for("mech", f["tags"]["role"])
        accent = np.array(scheme["accent"], dtype=np.uint8)
        mask = (arr[:, :, 3] == 255) & np.all(arr[:, :, :3] == accent, axis=2)
        groups = blobs(mask)
        if not groups:
            continue                     # already reported by accent_ok
        alpha = arr[:, :, 3] == 255
        ys, _ = np.where(alpha)
        head_band = ys.min() + max(3, int((ys.max() - ys.min() + 1) * 0.34))
        in_head = [g for g in groups if min(y for y, _ in g) <= head_band]
        # The head may lean with the body, so the eye is checked against the
        # head silhouette rather than the canvas centre column.
        if len(in_head) != 1:
            fail("eye_ok", f"{f['path']}: {len(in_head)} accent blobs in the head")
            continue
        eye = in_head[0]
        ex = [x for _, x in eye]
        head_row = alpha[min(y for y, _ in eye)]
        hx = np.where(head_row)[0]
        if len(eye) > 9 or min(ex) < hx.min() or max(ex) > hx.max():
            fail("eye_ok", f"{f['path']}: mech eye is not a small blob inside the head")

    # Shooter silhouette: the muzzle is the accent at the far right, so it has
    # to sit on the silhouette's right edge and above the legs.  Comparing the
    # bounding box to the torso width does not work - the feet already spread
    # as wide as the gun, so a correct sprite measures as "no protrusion".
    for f in live:
        arr = np.array(Image.open(ASSETS / f["path"]).convert("RGBA"))
        alpha = arr[:, :, 3] == 255
        ys, xs = np.where(alpha)
        if not len(ys):
            continue
        role = f["tags"]["role"]
        if role == "shooter":
            scheme = scheme_for(f["tags"]["race"], "shooter")
            accent = np.array(scheme["accent"], dtype=np.uint8)
            muzzle = alpha & np.all(arr[:, :, :3] == accent, axis=2)
            my, mx = np.where(muzzle)
            if not len(mx):
                fail("silhouette_ok", f"{f['path']}: shooter has no muzzle accent")
                continue
            if xs.max() - mx.max() > 2:
                fail("silhouette_ok",
                     f"{f['path']}: muzzle {xs.max() - mx.max()}px short of the edge")
            y0, y1 = ys.min(), ys.max()
            if mx[mx.argmax()] >= 0 and my[mx.argmax()] > y0 + int((y1 - y0) * 0.7):
                fail("silhouette_ok", f"{f['path']}: muzzle is at leg height")
        elif role == "heavy":
            width = int(xs.max() - xs.min() + 1)
            if width < 48:
                fail("silhouette_ok", f"{f['path']}: heavy only {width}px wide")
            scheme = scheme_for(f["tags"]["race"], "heavy")
            outline = np.array(scheme["outline"], dtype=np.uint8)
            om = alpha & np.all(arr[:, :, :3] == outline, axis=2)
            col = int(xs[len(xs) // 2])
            run = 0
            for y in range(arr.shape[0]):
                if om[y, col]:
                    run += 1
                elif run:
                    break
            if run < 2:
                fail("silhouette_ok", f"{f['path']}: heavy outline is {run}px, want 2")

    # Only undying may be asymmetric.  Measure the body core (everything above
    # the widest row, which is where the legs and weapons start) against the
    # canvas centre column, and skip the roles whose silhouette is one-sided by
    # design: the shield carries a plate on the left, the shooter a gun on the
    # right.  Limbs in a step cycle are asymmetric for every race and are not
    # part of this test.
    def core_mismatch(arr):
        alpha = arr[:, :, 3] == 255
        ys, _ = np.where(alpha)
        widths = alpha.sum(axis=1)
        cut = int(np.argmax(widths >= 0.9 * widths.max()))
        band = alpha[ys.min():max(ys.min() + 2, cut)]
        mirrored = band[:, ::-1]
        if arr.shape[1] % 2 == 0:
            mirrored = np.roll(mirrored, 1, axis=1)
        return float((band ^ mirrored).sum()) / max(1, band.sum())

    per_race = {}
    for f in live:
        if f["tags"]["role"] in ("shield", "shooter"):
            continue
        arr = np.array(Image.open(ASSETS / f["path"]).convert("RGBA"))
        per_race.setdefault(f["tags"]["race"], []).append(core_mismatch(arr))
    means = {race: float(np.mean(v)) for race, v in per_race.items()}
    ranked = sorted(means, key=means.get, reverse=True)
    r["asymmetry"] = ranked
    if ranked[0] != "undying":
        fail("asymmetry_ok", f"{ranked[0]} is more asymmetric than undying")
    # A clear gap, not just a ranking: undying must read as the broken one.
    for race, value in means.items():
        if race != "undying" and value > means["undying"] - 0.10:
            fail("asymmetry_ok",
                 f"{race} core asymmetry {value:.2f} too close to undying "
                 f"{means['undying']:.2f}")

    # atlas
    atlas_img = Image.open(ASSETS / "atlas.png")
    atlas = np.array(atlas_img.convert("RGBA"))
    if atlas_img.mode != "RGBA":
        fail("atlas_ok", "atlas not RGBA")
    a_alpha = atlas[:, :, 3]
    if not np.all((a_alpha == 0) | (a_alpha == 255)):
        fail("atlas_ok", "atlas partial alpha")
    if not {tuple(c) for c in atlas[a_alpha == 255][:, :3]} <= allowed:
        fail("atlas_ok", "atlas off-palette")

    rects = []
    for f in frames:
        a = f["atlas"]
        rects.append((f["path"], a["x"], a["y"], a["w"], a["h"]))
        if a["x"] + a["w"] > atlas.shape[1] or a["y"] + a["h"] > atlas.shape[0]:
            fail("atlas_ok", f"{f['path']}: rect out of atlas")
            continue
        src = np.array(Image.open(ASSETS / f["path"]).convert("RGBA"))
        if not np.array_equal(atlas[a["y"]:a["y"] + a["h"], a["x"]:a["x"] + a["w"]], src):
            fail("manifest_ok", f"{f['path']}: atlas crop mismatch")

    for i in range(len(rects)):
        p1, x1, y1, w1, h1 = rects[i]
        for j in range(i + 1, len(rects)):
            p2, x2, y2, w2, h2 = rects[j]
            if min(x1 + w1, x2 + w2) - max(x1, x2) > 0 and min(y1 + h1, y2 + h2) - max(y1, y2) > 0:
                fail("atlas_ok", f"overlap {p1} vs {p2}")
            gap = max(x2 - (x1 + w1), x1 - (x2 + w2), y2 - (y1 + h1), y1 - (y2 + h2))
            if 0 <= gap < 2:
                fail("atlas_ok", f"padding<2 {p1} vs {p2}")

    r["atlas_size"] = f"{atlas.shape[1]}x{atlas.shape[0]}"
    r["atlas_frames"] = len(rects)
    r["live"] = sum(1 for f in frames if not f["tags"]["dead"] and "crouch" not in f["path"])
    r["crouch"] = sum(1 for f in frames if "crouch" in f["path"])
    r["dead"] = sum(1 for f in frames if f["tags"]["dead"])
    return r


def main():
    frames = generate_all()
    atlas, frames = pack_atlas(frames, padding=2, width=512)
    atlas.save(ASSETS / "atlas.png")
    write_manifest(frames)
    write_palettes()
    r = verify(frames)

    # 4 plain races: one corpse + one dark corpse per variant.
    # undying: no runner corpse, but three decay stages (dark only on stage 1).
    plain = sum(1 for race in RACES if race != "undying") * len(ROLES) * VARIANTS * 2
    undying = (len(ROLES) - 1) * VARIANTS * 4
    expected_dead = plain + undying

    line = "=" * 68
    print(line)
    print("SPRITE GENERATION REPORT")
    print(line)
    print(f"output           : {ASSETS}")
    print(f"total frames     : {r['count']}")
    print(f"  live           : {r['live']}  (expected {len(RACES) * len(ROLES) * VARIANTS})")
    print(f"  crouch         : {r['crouch']}  (expected 8)")
    print(f"  dead + dark    : {r['dead']}  (expected {expected_dead})")
    print(f"atlas            : {r['atlas_size']}, {r['atlas_frames']} rects, padding 2px")
    print(line)
    print(f"alpha/background : {'OK' if r['alpha_ok'] else 'FAIL'}")
    print(f"canvas sizes     : {'OK' if r['size_ok'] else 'FAIL'}  (32x32 small, 64x64 large)")
    print(f"palette purity   : {'OK' if r['palette_ok'] else 'FAIL'}  (64-colour master map)")
    print(f"dead frames      : {'OK' if r['dead_ok'] else 'FAIL'}  (rotated, bottom-aligned)")
    print(f"heavy width>=48  : {'OK' if r['heavy_ok'] else 'FAIL'}")
    print(f"crouch height<=40: {'OK' if r['crouch_ok'] else 'FAIL'}")
    print(f"4px margin       : {'OK' if r['margin_ok'] else 'FAIL'}")
    print(f"atlas/padding    : {'OK' if r['atlas_ok'] else 'FAIL'}")
    print(f"manifest vs atlas: {'OK' if r['manifest_ok'] else 'FAIL'}")
    print(f"variants per role: {'OK' if r['variant_ok'] else 'FAIL'}")
    print(f"variant variety  : {'OK' if r['variety_ok'] else 'FAIL'}  (silhouettes differ)")
    print(f"flyer shadow     : {'OK' if r['shadow_ok'] else 'FAIL'}  (dim ellipse on floor)")
    print(f"accent present   : {'OK' if r['accent_ok'] else 'FAIL'}  (eye never clipped)")
    print(f"mech single eye  : {'OK' if r['eye_ok'] else 'FAIL'}")
    print(f"role silhouette  : {'OK' if r['silhouette_ok'] else 'FAIL'}  (gun out, heavy 2px)")
    print(f"undying only asym: {'OK' if r['asymmetry_ok'] else 'FAIL'}  "
          f"({' > '.join(r['asymmetry'])})")
    print(line)
    print("live frames per race/role:")
    counts = {}
    for f in frames:
        if f["tags"]["dead"] or f["tags"].get("crouch"):
            continue
        counts[(f["tags"]["race"], f["tags"]["role"])] = \
            counts.get((f["tags"]["race"], f["tags"]["role"]), 0) + 1
    header = "  " + "role".ljust(10) + "".join(race.ljust(9) for race in RACES)
    print(header)
    for role in ROLES:
        row = "  " + role.ljust(10) + "".join(
            str(counts.get((race, role), 0)).ljust(9) for race in RACES)
        print(row)
    print(line)
    if r["errors"]:
        print("ERRORS:")
        for e in r["errors"][:30]:
            print("  -", e)
    else:
        print("All checks passed.")
    print(line)


if __name__ == "__main__":
    main()
