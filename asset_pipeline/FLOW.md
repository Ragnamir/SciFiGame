# Agreed flow

## 1. Descriptions are the source of truth

Two authored inputs, kept separate:

- **race description** — `refs/style origins/races/<race>/style.txt`, next to
  the 1024x1024 `style.jpg`.
- **role description** — `refs/style origins/roles/<role>/description.txt`.

They are combined for one (race, role) run. The **role defines which frames
exist; the race defines what is drawn inside them**.

Current state of this tree (checked):

| race | style.jpg | style.txt |
|---|---|---|
| hive | ok | ok |
| mech | ok | ok |
| rebels | ok | ok |
| undying | ok | ok |
| xenos | ok | ok |

| role | description.txt |
|---|---|
| flyer | ok |
| heavy | ok |
| melee | ok |
| runner | ok |
| shield | ok |
| shooter | ok |

The race folder was renamed `undead` → `undying` to match the game content,
`assets/formal/enemies/undying/` and `refs/undying/`.

## 2. Decisions that override the old pipeline

- **No absent-by-design.** A role's frame list is exactly the list in its
  description. A frame not listed does not exist; there is no absence record.
- **No crouch for enemies, in any role.**
- **No fixed grid.** No `run.yaml` band rows. The sheet layout and every cut
  rectangle come from the vision LLM's verdict.
- **Heads are separate for enemies.** Body frames are headless. The head
  asset is whatever the race wears — a bare head or a helmet — three visually
  distinct variants, drawn together, never a helmet layer over a head.
- **A weapon includes its hand**, not the forearm. Body frames show no hands.
- **Exception: `runner`** has no separate parts at all — its body frames are
  complete, with head and hands.
- **No two-handed melee for enemies.** A carbine is the only two-handed item,
  one item asset per carbine, grip on the handle and forend.

## 3. Generation

1. **Vision probe** — hard stop if the model cannot see.
2. **Load the two descriptions.** Missing either is a stop.
3. **Text LLM composes the prompt** from race text + role text + frame list.
4. **Image model renders one sheet** for the (race, role).
5. **No ASCII substitution.** The review model receives the real raster.

Rules the prompt must carry and review must enforce:

1. **Step phase.** `run_1` and `run_2` legs clearly different — contact pose vs
   passing/reach pose, opposite leg forward. Near-identical legs = fail.
2. **Heads separate.** Enemy body frames are headless; the head/helmet asset is
   drawn on its own. A head on a body = fail (except `runner`).
3. **Weapons carry hands.** A weapon is drawn together with the gripping hand
   as one item. A floating weapon or a handless body (non-runner) = fail.
4. **No crouch, no extra frames.** Only the frames the role description lists
   are drawn; the sheet may not add or drop poses.

## 4. Vision review — deterministic, coordinate-bearing answer

The vision LLM receives the raster and returns a structured answer:

- `verdict`: `pass` | `fail`
- on pass: **cut rectangles** per frame (frame id + pixel box) and **anchor
  coordinates** per frame (head anchor, item/hand anchors)
- on fail: the failed checks

There is no band grid to compare against; the vision model reports the layout
it actually sees.

## 5. Deterministic cut

On `pass`, a plain script crops the sheet using the verdict coordinates, with
**no LLM calls and no heuristic branching**, and produces the asset set
(parts, palette, anchors, manifest) plus a test assembly/preview.

## 6. No retries, one pass per request

One sheet per requested (race, role) pair, reviewed once. On `fail` the verdict
and the image are saved, the pair is marked failed, and the pipeline continues
with the remaining requested pairs. No re-prompt loop, no retry budget. The
user names the pairs to regenerate; the pipeline picks up the current texts for
those pairs.

## Scope note

These are docs-only decisions for now. `refs/*/run.yaml` still contain
`absent_by_design`, `crouch` rows, and band grids; `game/content` still lists
`crouch` for shooters and `attack` variants. No asset generator, run config or
game content is changed by this document.

## Open questions

1. **Anchors on a headless body.** The vision verdict reports `head` and
   `item_anchor` per frame. With headless body frames, the `head` anchor is a
   point the vision model has to estimate (the neck socket). Is a free
   vision-reported coordinate acceptable, or should the head anchor be derived
   from the role's proportions rule?
2. **Step frame naming.** Roles name the frames in Russian (`Шаг 1`, `Шаг 2`).
   The old assets use `run_1` / `run_2`. Keep those ids as the canonical frame
   ids for generation output?
3. **Corpse class.** `dead` is a body-class frame with head drawn? (The runner
   is complete; do other roles' `dead` frames include head/weapon, or is the
   corpse the same headless body class?)
4. **Shooter items.** The shooter description lists 3 carbines + 3 heads; no
   melee weapons. Confirm the shooter carries no other item.
5. **One-handed melee items for shield role.** `shield` lists 3 shields as the
   item class; confirm the shield is held with the hand included the same way a
   weapon is.
6. **Anchor set for item assets.** Which anchors does the vision verdict report
   for an item (grip point only, or grip + muzzle/tip)?
