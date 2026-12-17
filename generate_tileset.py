#!/usr/bin/env python3
"""Procedural pixel-art tile set and parallax background for the platformer.

Mirrors the project conventions: shapes live on integer role masks
(OUTLINE/SHADOW/MID/LIGHT/ACCENT) and become RGBA only at save time, so no
anti-aliasing, gradients or half-tones can appear. Generation is fully
deterministic: every random draw seeds a local ``random.Random`` from a stable
string.

What this builds under ``assets/fallback/tiles/``:
  tileset.png        atlas of the tile pictures (sprite sheet)
  manifest.json      per-tile rects, flags and facet tags
  palette.json       world palette (day + night scheme slots)
  background.png     one tileable parallax background strip (sky + far + mid)
  preview.png        a stitched sample of the world so the result is eyeballable

Shared values and rules live in ``contracts/TILES_AND_BACKGROUND.md``.
"""

from __future__ import annotations

import json
import random
import shutil
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "assets" / "fallback" / "tiles"

TILE = 32
# Role indices. 0 is transparent (used by ONE_WAY's open bottom).
TRANSPARENT, OUTLINE, SHADOW, MID, LIGHT, ACCENT = 0, 1, 2, 3, 4, 5
MAX_COLORS_PER_TILE = 6

# ---------------------------------------------------------------------------
# Palettes
# ---------------------------------------------------------------------------

# Stone families lifted from the shared 64-colour master map so the world reads
# as part of the same universe as the characters.
FAMILIES = {
    "steel":    ["#0e1216", "#2a343e", "#66727e", "#b8c4d0"],
    "bluegray": ["#0c1018", "#243044", "#566a86", "#a8bcd8"],
    "slate":    ["#101018", "#282a3a", "#5a5e78", "#a8aec8"],
    "olive":    ["#14180a", "#2e3614", "#6b7a2e", "#b8c46a"],
    "rust":     ["#180c06", "#4a2410", "#a85a28", "#e89a58"],
    "cyan":     ["#04161a", "#0c3a44", "#1e8aa0", "#60e0ff"],
    "violet":   ["#120818", "#2e1640", "#6a3a9a", "#c08aff"],
}


def hex_rgb(value: str):
    value = value.lstrip("#")
    return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))


FAMILIES_RGB = {name: [hex_rgb(c) for c in shades]
                for name, shades in FAMILIES.items()}


def build_scheme(base: str, accent: str, dark: bool = False) -> dict:
    """Five-role scheme from the master map; dark shifts every tone one step
    down, matching the sprite dark_scheme rule."""
    fam = FAMILIES_RGB[base]
    if dark:
        outline = tuple(max(0, int(c * 0.45)) for c in fam[0])
        shadow, mid, light = fam[0], fam[1], fam[2]
    else:
        outline, shadow, mid, light = fam[0], fam[1], fam[2], fam[3]
    return {
        "outline": outline,
        "shadow": shadow,
        "mid": mid,
        "light": light,
        "accent": FAMILIES_RGB[accent][3],
    }


# (theme, base family, accent family) per mode. Night keeps the same families,
# built one step darker, so a palette swap reproduces the same art.
THEMES = [
    ("cave", "slate", "olive"),
    ("industrial", "steel", "cyan"),
    ("alien", "bluegray", "violet"),
]


def build_palette() -> dict:
    return {mode: {name: build_scheme(base, accent, dark=(mode == "night"))
                   for name, base, accent in THEMES}
            for mode in ("day", "night")}


PALETTE = build_palette()
# Art is drawn in the day cave scheme; night is a palette swap at render time,
# so the pictures only need role-channel tints, not a separate night body.
ACTIVE = PALETTE["day"]["cave"]
ROLE_RGBA = {
    TRANSPARENT: (0, 0, 0, 0),
    OUTLINE: (*ACTIVE["outline"], 255),
    SHADOW: (*ACTIVE["shadow"], 255),
    MID: (*ACTIVE["mid"], 255),
    LIGHT: (*ACTIVE["light"], 255),
    ACCENT: (*ACTIVE["accent"], 255),
}


def hex_of(rgb) -> str:
    return "#%02x%02x%02x" % rgb


# ---------------------------------------------------------------------------
# Deterministic helpers
# ---------------------------------------------------------------------------

def rng_for(key: str) -> random.Random:
    return random.Random(key)


# ---------------------------------------------------------------------------
# Material
# ---------------------------------------------------------------------------

def stone_texture(seed_key: str) -> np.ndarray:
    """32x32 seamless cave-rock role mask (no ACCENT).

    Blocky darker flecks, light striations and a few 1px cracks, all drawn with
    wrap-around so the pattern tiles seamlessly.
    """
    rng = rng_for(seed_key)
    arr = np.full((TILE, TILE), MID, dtype=np.int8)
    for _ in range(14):
        x, y = rng.randrange(TILE), rng.randrange(TILE)
        r = rng.randrange(1, 3)
        for dy in range(-r, r + 1):
            for dx in range(-r, r + 1):
                if dx * dx + dy * dy <= r * r:
                    arr[(y + dy) % TILE, (x + dx) % TILE] = SHADOW
    for _ in range(8):
        x, y = rng.randrange(TILE), rng.randrange(TILE)
        for dx in range(rng.randrange(2, 5)):
            arr[y, (x + dx) % TILE] = LIGHT
    for _ in range(3):
        x, y = rng.randrange(TILE), rng.randrange(TILE)
        length = rng.randrange(4, 9)
        horiz = rng.random() < 0.5
        for k in range(length):
            xx = (x + k) % TILE if horiz else (x + (k % 2)) % TILE
            yy = y if horiz else (y + k) % TILE
            arr[yy, xx] = OUTLINE
    return arr


# ---------------------------------------------------------------------------
# Edge painting (autotile)
# ---------------------------------------------------------------------------

def paint_edges(arr: np.ndarray, state: tuple) -> np.ndarray:
    """Overlay the visible faces of a solid tile.

    ``state`` is (n, e, s, w), 1 == solid neighbour. Air-facing edges get a
    light top surface, dark sides/bottom, and corner highlights; fully
    surrounded tiles keep only the shared interior material (seamless).
    """
    n, e, s, w = state
    out = arr.copy()
    if not n:
        out[0, :] = LIGHT
        out[1, 0] = OUTLINE
        out[1, -1] = OUTLINE
    if not s:
        out[-1, :] = SHADOW
    if not w:
        out[:, 0] = OUTLINE
        out[1:-1, 1] = SHADOW
    if not e:
        out[:, -1] = OUTLINE
        out[1:-1, -2] = SHADOW
    if not n and not w:
        out[0, 0] = LIGHT
    if not n and not e:
        out[0, -1] = LIGHT
    return out


def autotile_solid(seed_key: str) -> dict:
    material = stone_texture(seed_key)
    return {"".join("1" if v else "0" for v in state):
            paint_edges(material, state)
            for state in ((n, e, s, w)
                          for n in (0, 1) for e in (0, 1)
                          for s in (0, 1) for w in (0, 1))}


def one_way_tile() -> np.ndarray:
    """Thin slab: bright top, shaded underside, open (transparent) below."""
    arr = np.zeros((TILE, TILE), dtype=np.int8)
    arr[0, :] = LIGHT
    arr[1, :] = MID
    arr[2, :] = MID
    arr[3, 0] = OUTLINE
    arr[3, -1] = OUTLINE
    arr[3:5, :] = SHADOW
    return arr


def barrier_tile(seed_key: str, mark: int) -> np.ndarray:
    """Full block for BREAKABLE/RIPPABLE: stone base plus distinguishing marks
    (light cracks / accent veins) so the barrier reads as removable."""
    rng = rng_for(seed_key)
    arr = np.full((TILE, TILE), MID, dtype=np.int8)
    for _ in range(12):
        x, y = rng.randrange(TILE), rng.randrange(TILE)
        r = rng.randrange(1, 3)
        for dy in range(-r, r + 1):
            for dx in range(-r, r + 1):
                if dx * dx + dy * dy <= r * r:
                    arr[(y + dy) % TILE, (x + dx) % TILE] = SHADOW
    for _ in range(5):
        x, y = rng.randrange(TILE), rng.randrange(TILE)
        length = rng.randrange(5, 12)
        horiz = rng.random() < 0.5
        for k in range(length):
            xx = (x + k) % TILE if horiz else (x + (k % 2)) % TILE
            yy = y if horiz else (y + k) % TILE
            arr[yy, xx] = mark
    arr[0, :] = LIGHT
    arr[-1, :] = SHADOW
    arr[:, 0] = OUTLINE
    arr[:, -1] = OUTLINE
    return arr


# ---------------------------------------------------------------------------
# Background
# ---------------------------------------------------------------------------

def background_strip(seed_key: str, width: int = 1024, height: int = 360) -> np.ndarray:
    """Tileable parallax strip: banded sky, far silhouette, mid terrace, near
    band. Horizontal loop is exact; vertical bands are drawn to loop too."""
    rng = rng_for(seed_key)
    arr = np.zeros((height, width, 3), dtype=np.uint8)
    sky_top = (58, 66, 84)
    sky = (30, 34, 46)
    far = (46, 50, 60)
    mid = (66, 70, 82)
    near = (86, 90, 100)
    for y in range(height):
        t = y / height
        arr[y, :, 0] = int(sky[0] + (sky_top[0] - sky[0]) * t)
        arr[y, :, 1] = int(sky[1] + (sky_top[1] - sky[1]) * t)
        arr[y, :, 2] = int(sky[2] + (sky_top[2] - sky[2]) * t)
    far_base = int(height * 0.62)
    for x in range(width):
        H = far_base + int(6 * abs(np.sin(2 * np.pi * x / width)))
        arr[H:, x, :] = far
    mid_base = int(height * 0.78)
    for x in range(width):
        h = mid_base + (4 if (x // 17) % 2 == 0 else 0)
        arr[h:, x, :] = mid
    arr[int(height * 0.9):, :] = near
    return arr


# ---------------------------------------------------------------------------
# Export / rendering
# ---------------------------------------------------------------------------

def role_to_rgba(mask: np.ndarray) -> np.ndarray:
    h, w = mask.shape
    out = np.zeros((h, w, 4), dtype=np.uint8)
    for role, rgba in ROLE_RGBA.items():
        out[mask == role] = rgba
    return out


def pack_grid(tiles: dict, padding: int = 2, cols: int = 8) -> tuple:
    order = sorted(tiles.keys())
    rows = (len(order) + cols - 1) // cols
    w = cols * (TILE + padding) + padding
    h = rows * (TILE + padding) + padding
    sheet = np.zeros((h, w, 4), dtype=np.uint8)
    rects = {}
    for i, key in enumerate(order):
        cx, cy = i % cols, i // cols
        px = padding + cx * (TILE + padding)
        py = padding + cy * (TILE + padding)
        sheet[py:py + TILE, px:px + TILE] = role_to_rgba(tiles[key])
        rects[key] = {"x": px, "y": py, "w": TILE, "h": TILE}
    return Image.fromarray(sheet, mode="RGBA"), rects


# ---------------------------------------------------------------------------
# Self-checks
# ---------------------------------------------------------------------------

def check_tiles(tiles: dict, label: str) -> list[str]:
    fails = []
    for key, mask in tiles.items():
        if mask.shape != (TILE, TILE):
            fails.append(f"{label}/{key}: size {mask.shape}")
            continue
        colors = {int(c) for c in np.unique(mask)}
        opaque = colors - {0}
        if len(opaque) > MAX_COLORS_PER_TILE:
            fails.append(f"{label}/{key}: {len(opaque)} colours > {MAX_COLORS_PER_TILE}")
        if label.startswith("solid") and 0 in colors:
            fails.append(f"{label}/{key}: transparent inside a solid tile")
    return fails


def check_seamless(autotiles: dict) -> list[str]:
    """The interior of every SOLID state must match the fully-surrounded tile
    (state "1111") so solid-solid neighbours never show a seam."""
    full = autotiles["1111"][2:-2, 2:-2]
    return [f"SOLID interior differs at state {k}"
            for k, t in autotiles.items() if k != "1111"
            and not np.array_equal(full, t[2:-2, 2:-2])]


def check_deterministic() -> list[str]:
    a = autotile_solid("tiles:stone:cave")
    b = autotile_solid("tiles:stone:cave")
    return [f"determinism: state {k}" for k in a if not np.array_equal(a[k], b[k])]


def render_world(flags: np.ndarray, solid_tiles: dict) -> np.ndarray:
    rows, cols = flags.shape
    canvas = np.zeros((rows * TILE, cols * TILE, 4), dtype=np.uint8)
    for r in range(rows):
        for c in range(cols):
            f = flags[r, c]
            if f == 0:
                continue
            if f == 2:
                canvas[r * TILE:(r + 1) * TILE, c * TILE:(c + 1) * TILE] = \
                    role_to_rgba(one_way_tile())
                continue
            n = 1 if r > 0 and flags[r - 1, c] == 1 else 0
            e = 1 if c < cols - 1 and flags[r, c + 1] == 1 else 0
            s = 1 if r < rows - 1 and flags[r + 1, c] == 1 else 0
            w = 1 if c > 0 and flags[r, c - 1] == 1 else 0
            key = f"{n}{e}{s}{w}"
            canvas[r * TILE:(r + 1) * TILE, c * TILE:(c + 1) * TILE] = \
                role_to_rgba(solid_tiles[key])
    return canvas


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)

    solid = autotile_solid("tiles:stone:cave")
    extra = {
        "one_way": one_way_tile(),
        "breakable": barrier_tile("tiles:breakable", LIGHT),
        "rippable": barrier_tile("tiles:rippable", ACCENT),
    }
    all_tiles = {f"solid_{k}": v for k, v in solid.items()}
    all_tiles.update(extra)

    sheet, rects = pack_grid(all_tiles)
    sheet.save(OUT / "tileset.png")

    manifest = {
        "atlas": "tileset.png",
        "tile_px": TILE,
        "padding": 2,
        "schemes": ["day", "night"],
        "theme": "cave",
        "tiles": [],
    }
    for key, v in sorted(all_tiles.items()):
        if key.startswith("solid_"):
            flag, facet = "SOLID", key[len("solid_"):]
        else:
            flag, facet = key.upper(), "block" if key != "one_way" else "slab"
        manifest["tiles"].append({
            "flag": flag, "facet": facet, **rects[key],
        })
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    palette = {mode: {name: {role: hex_of(s[role]) for role in
                             ("outline", "shadow", "mid", "light", "accent")}
                      for name, s in PALETTE[mode].items()}
               for mode in ("day", "night")}
    (OUT / "palette.json").write_text(json.dumps(palette, indent=2), encoding="utf-8")

    bg = background_strip("tiles:bg:cave")
    Image.fromarray(bg, "RGB").save(OUT / "background.png")

    preview = render_world(np.array([
        [0, 0, 0, 0, 1, 1, 0, 0, 0, 0, 0, 0],
        [0, 0, 0, 0, 1, 1, 0, 0, 0, 2, 2, 2],
        [0, 0, 0, 0, 1, 1, 0, 0, 0, 2, 2, 2],
        [0, 0, 1, 1, 1, 1, 0, 0, 1, 1, 0, 0],
        [0, 0, 1, 1, 1, 1, 0, 1, 1, 1, 0, 0],
        [1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1],
    ], dtype=np.int8), solid)
    Image.fromarray(preview, "RGBA").save(OUT / "preview.png")

    fails = []
    fails += check_tiles({k: v for k, v in all_tiles.items() if k.startswith("solid_")}, "solid")
    fails += check_tiles({k: extra[k] for k in ("one_way", "breakable", "rippable")}, "extra")
    fails += check_seamless(solid)
    fails += check_deterministic()

    print(f"tiles      : {len(all_tiles)} pictures "
          f"(16 solid + 3 extras)")
    print(f"atlas      : {sheet.size}, padding 2px")
    print(f"background : {bg.shape[1]}x{bg.shape[0]}")
    print(f"checks     : {'PASS' if not fails else ''}")
    for f in fails:
        print(f"  FAIL {f}")


if __name__ == "__main__":
    main()