#!/usr/bin/env python3
"""Minimal geometric placeholder sprites for projectile types (prototype art).

Temporary stand-in for the full sprite art described in CONTRACTS.md
"Projectiles (ranged ammunition)".  Each art-needing type gets a small
procedural shape drawn as role indices (OUTLINE/SHADOW/MID/LIGHT/ACCENT) and
coloured through a palette scheme at save time, so the same rules hold as for
the real generators: no anti-aliasing, at most 5 colours per part, fully
deterministic.

What this builds under ``assets/fallback/projectiles/``:
  parts/                    per-part PNGs, grouped by type
  atlas_projectiles.png     packed atlas
  manifest_projectiles.json per-part rects, frames, anchors and scheme
  palettes_projectiles.json schemes for every projectile type
  preview_projectiles.png   a labelled grid so the placeholders are eyeballable

Types with no sprite (bullet, pellet) are skipped: they render as client-side
tracers.  Laser has no beam sprite either — only a 4-frame impact flash.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "assets" / "fallback" / "projectiles"

# Role indices. 0 is transparent.
TRANSPARENT, OUTLINE, SHADOW, MID, LIGHT, ACCENT = 0, 1, 2, 3, 4, 5
ROLE_KEYS = ("outline", "shadow", "mid", "light", "accent")

# ---------------------------------------------------------------------------
# Palettes: the shared 16 hue families, one scheme per projectile type so a
# prototype reads cleanly at game scale.
# ---------------------------------------------------------------------------

FAMILIES = {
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

# (scheme name, base family, accent family).  Accent is the lightest tone of
# the accent family, so a plasma ball reads cyan/glowing and a rocket rust/orange.
SCHEME_SPECS = [
    ("plasma",  "cyan",   "lime"),
    ("laser",   "red",    "bone"),
    ("rocket",  "rust",   "orange"),
    ("grenade", "olive",  "orange"),
    ("fire",    "orange", "red"),
]


def hex_rgb(h: str) -> tuple:
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def build_scheme(name: str, base: str, accent: str) -> dict:
    fam = [hex_rgb(c) for c in FAMILIES[base]]
    acc = [hex_rgb(c) for c in FAMILIES[accent]]
    return {
        "name": name,
        "base_family": base,
        "accent_family": accent,
        "outline": fam[0],
        "shadow": fam[1],
        "mid": fam[2],
        "light": fam[3],
        "accent": acc[3],
    }


SCHEMES = [build_scheme(*spec) for spec in SCHEME_SPECS]
SCHEME_BY_NAME = {s["name"]: s for s in SCHEMES}


def to_rgba(rm: np.ndarray, scheme: dict) -> np.ndarray:
    lut = np.zeros((6, 3), dtype=np.uint8)
    for role, key in ((OUTLINE, "outline"), (SHADOW, "shadow"), (MID, "mid"),
                      (LIGHT, "light"), (ACCENT, "accent")):
        lut[role] = scheme[key]
    rgba = np.zeros(rm.shape + (4,), dtype=np.uint8)
    body = rm > 0
    rgba[..., :3] = lut[rm]
    rgba[..., 3] = np.where(body, 255, 0).astype(np.uint8)
    return rgba


# ---------------------------------------------------------------------------
# Raster primitives on role masks
# ---------------------------------------------------------------------------


def box(rm, role, x0, y0, x1, y1):
    h, w = rm.shape
    x0, x1 = sorted((int(round(x0)), int(round(x1))))
    y0, y1 = sorted((int(round(y0)), int(round(y1))))
    x0, y0 = max(0, x0), max(0, y0)
    x1, y1 = min(w - 1, x1), min(h - 1, y1)
    if x0 > x1 or y0 > y1:
        return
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


def diamond(rm, role, cx, cy, r):
    """45-degree rotated square: |dx| + |dy| <= r."""
    h, w = rm.shape
    for y in range(max(0, int(cy - r)), min(h, int(cy + r) + 1)):
        dy = abs(y - cy)
        half = r - dy
        if half < 0:
            continue
        x0 = max(0, int(np.ceil(cx - half)))
        x1 = min(w - 1, int(np.floor(cx + half)))
        if x0 <= x1:
            rm[y, x0:x1 + 1] = role


def outline_ring(rm, role=OUTLINE):
    """Paint an outline ring into the empty pixels around the silhouette."""
    body = rm > 0
    pad = np.zeros((rm.shape[0] + 2, rm.shape[1] + 2), dtype=bool)
    pad[1:-1, 1:-1] = body
    ring = ~body & (pad[:-2, 1:-1] | pad[2:, 1:-1] | pad[1:-1, :-2]
                    | pad[1:-1, 2:])
    rm[ring] = role


# ---------------------------------------------------------------------------
# Part builders.  Each builds a role mask; every part is anchored at its
# visual centre so the client can place it on the entity position.
# ---------------------------------------------------------------------------

PARTS = {}


def add_part(name, rm, part_type, scheme, projectile, frame=0, frames=1,
             loop=True):
    h, w = rm.shape
    PARTS[name] = {
        "rm": rm,
        "path": f"parts/{part_type}/{name}.png",
        "type": part_type,
        "scheme": scheme,
        "projectile": projectile,
        "frame": frame,
        "frames": frames,
        "loop": loop,
        "canvas": f"{w}x{h}",
        "anchor": (w // 2, h // 2),
    }


def build_plasma_ball(frame: int):
    """Pulsing glowing ball. Frames vary the radius, so a loop reads as a
    swelling energy sphere: outline rim, mid body, light highlight shifted
    up-left, bright accent core."""
    R = (3, 4, 5, 4)[frame]
    rm = np.zeros((16, 16), dtype=np.int8)
    cx, cy = 7.5, 7.5
    disc(rm, OUTLINE, cx, cy, R)
    disc(rm, MID, cx, cy, R - 1)
    disc(rm, LIGHT, cx - 1, cy - 1, max(0, R - 2))
    disc(rm, ACCENT, cx - 0.5, cy - 0.5, max(0, R - 3))
    add_part(f"plasma_ball_{frame}", rm, "plasma_ball", "plasma", "plasma",
             frame=frame, frames=4)


def build_impact_flash(frame: int):
    """Compact starburst used for laser and plasma impacts. Axis arms are the
    accent core, diagonal diamonds the light rays."""
    rm = np.zeros((16, 16), dtype=np.int8)
    R = (2, 3, 4, 3)[frame]
    cx, cy = 7.5, 7.5
    diamond(rm, LIGHT, cx + 0.5, cy + 0.5, R)
    box(rm, ACCENT, cx - R, cy, cx + R, cy)
    box(rm, ACCENT, cx, cy - R, cx, cy + R)
    disc(rm, LIGHT, cx, cy, 1)
    add_part(f"impact_flash_{frame}", rm, "impact_flash", "laser", "laser",
             frame=frame, frames=4, loop=False)


def build_rocket(frame: int):
    """Small missile facing right (+x). Body capsule, light top rim, and an
    afterburner flicker at the tail whose length varies per frame."""
    rm = np.zeros((24, 12), dtype=np.int8)
    chamfer_box(rm, MID, 3, 3, 18, 8, 2)          # body
    box(rm, MID, 18, 3, 22, 8)                    # nose block
    box(rm, MID, 22, 4, 22, 7)                    # nose tip
    box(rm, LIGHT, 3, 3, 18, 3)                   # top rim
    outline_ring(rm)
    flame = (2, 3, 4, 3)[frame]                   # tail flicker
    box(rm, ACCENT, 1, 5, 1 + flame, 6)
    box(rm, LIGHT, 2, 5, 1 + flame, 5)
    add_part(f"rocket_{frame}", rm, "rocket", "rocket", "rocket",
             frame=frame, frames=4)


def build_grenade():
    """Static 8 px rounded capsule with a fuse stub on top."""
    rm = np.zeros((12, 10), dtype=np.int8)
    chamfer_box(rm, MID, 2, 3, 9, 7, 2)           # capsule body
    box(rm, LIGHT, 3, 3, 8, 3)
    box(rm, SHADOW, 3, 7, 8, 7)
    box(rm, ACCENT, 5, 1, 6, 2)                   # fuse stub
    outline_ring(rm)
    add_part("grenade", rm, "grenade", "grenade", "grenade", frame=0, frames=1)


def build_explosion_flash(frame: int):
    """Large detonation starburst for rocket/grenade: bright diamond rays, an
    accent core, and a dark outline so it reads against any background."""
    rm = np.zeros((24, 24), dtype=np.int8)
    R = (3, 5, 7, 5)[frame]
    cx, cy = 11.5, 11.5
    diamond(rm, LIGHT, cx, cy, R)
    diamond(rm, ACCENT, cx, cy, max(1, R - 2))
    box(rm, ACCENT, cx - R, cy - 1, cx + R, cy + 1)
    box(rm, ACCENT, cx - 1, cy - R, cx + 1, cy + R)
    outline_ring(rm)
    add_part(f"explosion_flash_{frame}", rm, "explosion_flash", "fire",
             "grenade", frame=frame, frames=4, loop=False)


def build_droplet():
    """Tiny teardrop: a 3 px round head over a pointed tail."""
    rm = np.zeros((8, 8), dtype=np.int8)
    box(rm, MID, 3, 3, 4, 4)
    rm[3, 2] = LIGHT
    box(rm, SHADOW, 4, 4, 4, 5)
    outline_ring(rm)
    add_part("droplet", rm, "droplet", "fire", "droplet", frame=0, frames=1)


def build_droplet_ember(frame: int):
    """Landing ember that shrinks and cools across four frames."""
    rm = np.zeros((8, 8), dtype=np.int8)
    size = (2, 2, 1, 1)[frame]
    role = (ACCENT, LIGHT, LIGHT, MID)[frame]
    box(rm, role, 3, 3, 3 + size - 1, 3)
    box(rm, role, 3, 3, 3, 3 + size - 1)
    add_part(f"droplet_ember_{frame}", rm, "droplet_ember", "fire", "droplet",
             frame=frame, frames=4, loop=False)


def build_all():
    for f in range(4):
        build_plasma_ball(f)
        build_impact_flash(f)
        build_rocket(f)
        build_explosion_flash(f)
        build_droplet_ember(f)
    build_grenade()
    build_droplet()


# ---------------------------------------------------------------------------
# Output: parts, atlas, manifest, palettes
# ---------------------------------------------------------------------------


def save_parts():
    paths = {}
    for name, p in PARTS.items():
        path = OUT / p["path"]
        path.parent.mkdir(parents=True, exist_ok=True)
        scheme = SCHEME_BY_NAME[p["scheme"]]
        Image.fromarray(to_rgba(p["rm"], scheme), "RGBA").save(path)
        paths[name] = p["path"]
    return paths


def pack_atlas(padding=2, width=256):
    names = sorted(PARTS, key=lambda n: (-PARTS[n]["rm"].shape[0],
                                         -PARTS[n]["rm"].shape[1], n))
    coords = {}
    x = y = 0
    shelf = 0
    used_w = 0
    for n in names:
        h, w = PARTS[n]["rm"].shape
        if x + w > width:
            x = 0
            y += shelf + padding
            shelf = 0
        coords[n] = (x, y)
        used_w = max(used_w, x + w)
        x += w + padding
        shelf = max(shelf, h)
    height = y + shelf
    atlas = np.zeros((height, used_w, 4), dtype=np.uint8)
    for n, (cx, cy) in coords.items():
        scheme = SCHEME_BY_NAME[PARTS[n]["scheme"]]
        atlas[cy:cy + PARTS[n]["rm"].shape[0],
              cx:cx + PARTS[n]["rm"].shape[1]] = to_rgba(PARTS[n]["rm"], scheme)
    return atlas, coords


def write_manifest(coords, paths):
    parts = []
    for name, p in PARTS.items():
        h, w = p["rm"].shape
        entry = {
            "name": name,
            "path": paths[name],
            "type": p["type"],
            "projectile": p["projectile"],
            "canvas": p["canvas"],
            "x": int(coords[name][0]),
            "y": int(coords[name][1]),
            "w": int(w),
            "h": int(h),
            "anchor": {"x": p["anchor"][0], "y": p["anchor"][1]},
            "frame": p["frame"],
            "frames": p["frames"],
            "loop": p["loop"],
            "scheme": p["scheme"],
        }
        parts.append(entry)
    doc = {
        "atlas": "atlas_projectiles.png",
        "padding": 2,
        "part_count": len(parts),
        "parts": parts,
    }
    (OUT / "manifest_projectiles.json").write_text(
        json.dumps(doc, indent=2) + "\n", encoding="utf-8")
    return doc


def write_palettes():
    doc = {
        "master_map_size": sum(len(v) for v in FAMILIES.values()),
        "master_map": {k: v for k, v in FAMILIES.items()},
        "roles": list(ROLE_KEYS),
        "schemes": [{**s,
                     **{k: "#%02x%02x%02x" % s[k] for k in ROLE_KEYS}}
                    for s in SCHEMES],
    }
    (OUT / "palettes_projectiles.json").write_text(
        json.dumps(doc, indent=2) + "\n", encoding="utf-8")
    return doc


def write_preview():
    """One labelled grid per projectile type so the placeholders can be
    eyeballed without opening the atlas."""
    names = sorted(PARTS, key=lambda n: (PARTS[n]["projectile"], n))
    cell = 40
    cols = 8
    rows = (len(names) + cols - 1) // cols
    img = Image.new("RGBA", (cols * cell, rows * cell), (24, 24, 28, 255))
    draw = ImageDraw.Draw(img)
    for i, name in enumerate(names):
        p = PARTS[name]
        scheme = SCHEME_BY_NAME[p["scheme"]]
        sub = Image.fromarray(to_rgba(p["rm"], scheme), "RGBA")
        cx = (i % cols) * cell
        cy = (i // cols) * cell
        img.alpha_composite(sub, (cx + (cell - sub.width) // 2,
                                  cy + (cell - sub.height) // 2))
        draw.text((cx + 2, cy + cell - 10), name.split("_")[0],
                  fill=(255, 255, 255, 255))
    img.save(OUT / "preview_projectiles.png")


# ---------------------------------------------------------------------------
# Self-checks: sizes, atlas crop, palette, determinism
# ---------------------------------------------------------------------------


def verify(doc, atlas, coords):
    fails = []
    for f in doc["parts"]:
        arr = np.array(Image.open(OUT / f["path"]).convert("RGBA"))
        h, w = arr.shape[:2]
        scheme = SCHEME_BY_NAME[f["scheme"]]
        if (w, h) != (f["w"], f["h"]):
            fails.append(f"{f['name']}: manifest size mismatch")
        if not (arr[:, :, 3] == 0).any():
            fails.append(f"{f['name']}: background not transparent")
        if not np.all((arr[:, :, 3] == 0) | (arr[:, :, 3] == 255)):
            fails.append(f"{f['name']}: partial alpha")
        body = arr[:, :, 3] > 0
        if not body.any():
            fails.append(f"{f['name']}: empty part")
        used = {tuple(int(v) for v in c) for c in arr[body][:, :3]}
        allowed = {scheme[k] for k in ROLE_KEYS}
        if not used <= allowed:
            fails.append(f"{f['name']}: off-palette {sorted(used - allowed)[:2]}")
        if len(used) > 5:
            fails.append(f"{f['name']}: {len(used)} colours, max 5")
        cx, cy = coords[f["name"]]
        if not np.array_equal(atlas[cy:cy + h, cx:cx + w], arr):
            fails.append(f"{f['name']}: atlas crop differs from png")
    rects = [(coords[f["name"]][0], coords[f["name"]][1],
              f["w"], f["h"], f["name"]) for f in doc["parts"]]
    for i, (x1, y1, w1, h1, n1) in enumerate(rects):
        for x2, y2, w2, h2, n2 in rects[i + 1:]:
            if x1 < x2 + w2 + 2 and x2 < x1 + w1 + 2 \
                    and y1 < y2 + h2 + 2 and y2 < y1 + h1 + 2:
                fails.append(f"atlas overlap {n1}/{n2}")
    if doc["part_count"] != len(doc["parts"]):
        fails.append("part_count mismatch")
    return fails


def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)

    build_all()
    paths = save_parts()
    atlas, coords = pack_atlas()
    Image.fromarray(atlas, "RGBA").save(OUT / "atlas_projectiles.png")
    doc = write_manifest(coords, paths)
    write_palettes()
    write_preview()

    fails = verify(doc, atlas, coords)

    line = "=" * 70
    print(line)
    print("PROJECTILE PLACEHOLDER REPORT")
    print(line)
    print(f"output            : {OUT}")
    print(f"parts             : {len(doc['parts'])}")
    print(f"types             : {sorted({p['projectile'] for p in doc['parts']})}")
    print(f"atlas             : {atlas.shape[1]}x{atlas.shape[0]} RGBA, "
          f"{len(doc['parts'])} rects, padding 2px")
    print(f"schemes           : {len(SCHEMES)}")
    print(f"problems found    : {len(fails)}")
    for p in fails[:10]:
        print("  -", p)
    res = "PASS" if not fails else "FAIL"
    print(f"RESULT            : {res}")
    return 0 if not fails else 1


if __name__ == "__main__":
    raise SystemExit(main())