# Style analysis of the reference art

Derived from `refs/style origins/` (the five style images) and the shipped
reference sheets (`refs/rebels/*_sheet.*`). Used by the request-builder so the
prompt handed to the image model describes the actual reference vocabulary.

## Global palette (all five style origins)

All five share a single family: **dark low-saturation grime on a flat
mid-dark neutral-grey scene**. The backdrop measures lum 39 (undead) to 80
(alien) — a uniform grey field, not near-black. Typical numbers (measured on
1024x1024 JPEGs):

| style | mean lum | mean sat | dark-share (<60) | distinct 16-level colours |
|-------|----------|----------|------------------|---------------------------|
| hive  | 76  | 0.07 | ~9 %  | ~242 |
| alien | 78  | 0.11 | ~9 %  | ~294 |
| rebel | 70  | 0.10 | ~7 %  | ~263 |
| robot | 72  | 0.18 | ~10 % | ~168 |
| undead| 50  | 0.05 | ~85 % | ~162 |

- The paint is **muted**: saturation ~0.05-0.18, mostly desaturated olive/
  khaki/browns for rebels, blue-grey rust for robots, sick green for hive.
- The **figure sits almost entirely in one value band** (centre-lum), with a
  thin bright rim/highlight on top (the p99 lum is ~200-230) — i.e. the classic
  "dark body, light top edge" silhouette.
- Clothing is **worn cloth/leather**: folds, scratches, mud, patches; almost no
  clean flat panels.

## Figure language (rebel style, shared by the sheets)

- **Stance**: hunched / leaning forward, knees bent, low centre of gravity.
- **Head**: small relative to torso; goggles, bandana-mask or helmet rim with a
  single bright eye line; beneath it a pale face patch.
- **Arms + weapon**: weapon carried low at the chest; a single forward
  silhouette edge is broken by the weapon. For two-handers the weapon lies
  along the thigh when idle.
- **Detail density**: 3 waist-level objects row: 2 helmets + 1 weapon (or 3
  variant weapons); rotated 90° so each weapon reads as a vertical cell.

## Sheet layout (the format the pipeline consumes)

`generate_rebel_shooter_sheet.py` and `sprite_pipeline.py` read a specific grid.
An image-model sheet must match it cell-for-cell or classification falls back to
positional binding. The reference rows (bands in *sheet* fractions) by role:

- **shooter** 1024: row1 `run_1 run_2 idle` (0.00-0.36), row2 `crouch attack
  dead` (0.36-0.62), row3 `helmet_1 helmet_2 helmet_3 carbine_1 carbine_2
  carbine_3` (0.62-1.01). Body canvas 48x64 bottom 60, dead 64x48 bottom 44,
  variant 136x80.
- **flyer** 600: row1 `fly_1 fly_2` (0.03-0.42), row2 `attack_dive dead`
  (0.42-0.71), row3 `helmet_1..3` (0.71-0.84), row4 `chain flame_sword
  energy_sword` (0.84-0.93). Body 64x64, dead 64x48, variant 128x96.
- **runner** 1024: row1 `run_1 run_2 idle` (0.15-0.4), row2 `attack_lunge`
  (0.44-0.56), row3 `dead` (0.56-0.73). No equipment.
- **shield/melee/heavy**: analogous 3-4 band grids (see each `run.yaml`).

Rules the pipeline hard-requires:

1. Flat, uniform background, `lum` measurably different from the ink so
   segmentation works (the reference backs are solid mid-dark grey fields,
   lum 39-80, clearly lighter than the near-black outline).
2. **No cast shadows under the figures** (shadow removal is a hack, not a
   feature; keep the ground clean).
3. Each shape is **one isolated 4-connected blob**, no touching neighbours, no
   outlines bleeding into the next cell.
4. Side-view, single pose per cell, figure fully within its cell.
5. No anti-aliasing / soft edges: hard 1px edge, silhouette defined by an
   outline tone.
6. `dead` cell = lying figure (wider than tall). `crouch` if present = squat,
   clearly shorter than the standing cells.

## What the pipeline does with the sheet

1. segment: perimeter background colour, 3x3 median, binary mask, 4-connected
   components, crop with 3px slack.
2. strip shadow rows (only trusted for low-contrast shadow tones).
3. block-majority downscale to the role canvases (modal colour per block, no
   AA).
4. one global 5-colour role palette (outline/shadow/base/accent/highlight).
5. parts with transparent background.
6. assembly of body x helmet x weapon variants using anchors.

The 5-colour reduction is *lossy by design*: clean flat reference art reduces
faithfully; busy photographic detail turns to speckle and FAILs
`verify_assets.py`. So the prompt asks for **few flat tones, posterised
lighting, limited palette**, not rich rendering.