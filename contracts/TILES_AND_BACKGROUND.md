# Tile and parallax background requirements

This file fixes what the future PixiJS client and the tile/background asset
author must agree on, mirroring the style of `CONTRACTS.md`. The world
generation (`server/.../Section.java`) and the constants
(`protocol/game_constants.json`) are the source of the geometry; this document
adds the *rendering* contract. Values that are still open live in
`contracts/TBD.md` and must not be invented here.

## World geometry that drives the grid

| Quantity | Value | Source |
|---|---|---|
| Tile size | **32 × 32 px** | `tile_px = 32` |
| World height | **20 tiles = 640 px** | `world_height_tiles = 20` |
| Section | 32 tiles wide = 1024 px | `section_size_px = 1024` |
| Ground | row `-1`, global `y = 0`, solid in every column | `Section.ground()` |
| Pit floor | row `-2`, also SOLID | `MIN_ROW = -2` |
| Camera zoom | 1.5 | `zoom_base_permille = 1500` |
| Orientation | `y` grows **up** | CONTRACTS.md |

Practical rule: one section is 32×20 tiles; the ground line is always near the
bottom of the view and leaves 19 rows of air above it.

## Tiles the generator can place

`Section.java` has five flags; four are drawn (AIR is empty):

| Flag | Places on the map | Draw as |
|---|---|---|
| `SOLID` | ground, walls, cover pillars, steps, high ledges, lane roof, pit walls/floor | solid block |
| `ONE_WAY` | platform 3 levels up, standable only from above | thin slab, passable from below |
| `BREAKABLE` | destructible barrier (mech can break it) | block with "cracked" material look |
| `RIPPABLE` | tearable barrier (xenos can rip it) | block with "flesh/membrane" material look |
| `AIR` | empty | not drawn |

**One flag draws many shapes.** `SOLID` alone renders floor, ceiling
(`roofedLane`), pit walls, pillars, steps and ledges. The picture for a tile is
therefore chosen by *neighbour context*, never by the flag alone. This is why
the asset set is a **facet set for autotiling**, not one tile per flag.

## Tile-set requirements

### Facets and variants

- Autotile on **4-neighbours** (16 variant blob layout) at minimum; the 8-neighbour
  (47 variant) layout is an extension. Start with the 4-neighbour set — it covers
  every shape `Section.java` produces.
- Required facets:
  - **top edge** (walkable surface — must visually "hold" and sit on the level
    line),
  - **interior/full** block,
  - **bottom edge** (lane ceiling),
  - **side faces** (pit walls, pillar sides),
  - **outer corners** (`tl`/`tr`/`bl`/`br`) for 8-neighbour layouts.

### Seam contract

- Every 32×32 tile must be **seamless across its borders**: the pattern on an
  edge must continue into the neighbour tile with no visible break.
- Section boundaries land on whole tiles (outer two columns are ground-only by
  the seam contract), so the grid must show **no vertical seam where sections
  meet**.

### Resolution and pixel discipline

- **No anti-aliasing.** Edges stay 1 px hard, matching the rest of the project
  (role-mask -> RGBA only at save time).
- **At most 6 colours per tile** (outline, shadow, base, light, accent + one
  optional sub-accent for stone texture). At 1.5 zoom fine detail reads as
  noise, so keep texture features to ~4–8 px.
- Design must not fight the characters: player bodies are 88 px standing,
  44 px crouched; tiles should stay visually quieter than sprites.

### Palette rules

- World tiles use a **dedicated world palette** (material: stone/concrete/soil),
  with a light scheme and a dark scheme slot (the sprites already ship
  `schemes` + `dark_schemes`; the world gets the same day/night pair).
- **Tiles read below sprites**: tile colours are muddier/darker than character
  bases so silhouettes stay readable. Avoid the enemy accent hues (rebels use
  red).
- `BREAKABLE` and `RIPPABLE` need their **own facet sets** (at minimum
  top/interior/bottom) so they read as "removable" without UI.
- `ONE_WAY` is a **thin slab** (upper part of the tile), lower part transparent,
  so it reads as passable from below.

## Parallax background

The server/protocol know nothing about the background yet (client-side, Stage 9+).
These are design values, but they must not hurt readability and must match the
screen geometry.

### Layers and parallax factors

Committed structure — 4 layers, fixed factors (TBD-15):

| Layer | Content | Parallax factor |
|---|---|---|
| Sky/atmosphere (far) | sky gradient, clouds, haze | 0.12 |
| Far silhouette | distant terrain, towers | 0.30 |
| Mid ground | hills / rocks / structures | 0.60 |
| Near foreground (opt.) | grass / debris in front of the world | 0.90 |

- The deepest layer moves slowest; the nearest almost tracks the world.
- Parallax shift must be computed in **world coordinates through the 1.5 zoom**,
  otherwise layers drift against the tile grid when the camera moves. This is a
  client contract, recorded here so the art and the code agree.

### Size and seamlessness

- All background layers are **horizontally tileable** (infinite world, no
  seams). Repeating rhythm: one fragment is a **whole multiple of a section
  (1024 px)** and of a tile (32 px).
- Vertical framing ~200–300 px per layer. Near layers must reach the top of the
  ground band with no gap below.
- Sky gradients are optional but must keep a hard, non-interpolated look if the
  engine can't band them; prefer banding over smooth gradients to stay in style.

### Readability and colour

- Contrast order: **background < tiles < sprites**.
- Sky and far layers: soft silhouettes, **no strong outline lines**; keep hard
  contours for the world and characters.
- Night scenes, if added, must follow the same dark scheme rules as sprites.

## Open questions to fix before asset work

Reproduced from `contracts/TBD.md` (owner + blocking stage there).

All questions that used to block this document's asset work are resolved and
recorded in the registry: world theme **cave / stone**, **day + night** scheme
pair, **4-neighbour (16)** autotiling, fixed **parallax factors** (above),
single **sprite-sheet PNG + manifest** export. Nothing in this section blocks
asset work today.