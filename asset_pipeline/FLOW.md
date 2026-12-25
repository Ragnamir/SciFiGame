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
| undead | ok | ok |
| xenos | ok | ok |

| role | description.txt |
|---|---|
| flyer | ok |
| heavy | ok |
| melee | ok |
| runner | ok |
| shield | ok |
| shooter | **empty directory — missing** |

## 2. Decisions that override the old pipeline

- **No absent-by-design.** A role's frame list is exactly the list in its
  description. A frame not listed does not exist; there is no absence record.
- **No crouch for enemies, in any role.**
- **No fixed grid.** No `run.yaml` band rows. The sheet layout and every cut
  rectangle come from the vision LLM's verdict.
- **Heads are separate for enemies.** Body frames are headless. A helmet, where
  the race has one, is drawn **together with the head** — one `head`/`helmet`
  asset, not a separate helmet overlay.
- **A weapon includes its hands.**

## 3. Generation

1. **Vision probe** — hard stop if the model cannot see.
2. **Load the two descriptions.** Missing either is a stop.
3. **Text LLM composes the prompt** from race text + role text + frame list.
4. **Image model renders one sheet** for the (race, role).
5. **No ASCII substitution.** The review model receives the real raster.

Rules the prompt must carry and review must enforce:

1. **Step phase.** `run_1` and `run_2` legs clearly different — contact pose vs
   passing/reach pose, opposite leg forward. Near-identical legs = fail.
2. **Heads separate.** Enemy body frames are headless; head/helmet is its own
   asset. A head drawn on a body = fail.
3. **Weapons carry hands.** A weapon is drawn together with the hands holding
   it, as one part. Body hands are empty. A floating weapon = fail.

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

## Scope note

These are docs-only decisions for now. `refs/*/run.yaml` still contain
`absent_by_design`, `crouch` rows, and band grids; `game/content` still lists
`crouch` for shooters and `attack` variants. No asset generator, run config or
game content is changed by this document.

## Open questions

1. **`roles/shooter/description.txt` is missing.** What frames does the
   shooter need (step 1/2, idle, attack, dead, 3 heads, 3 weapons?) — the
   description should be written before the shooter can be generated.
2. **Who authors/owns edits to descriptions?** Human-authored and frozen, or
   LLM one-time? (Still open.)
3. **Head/helmet mechanics:** the head asset includes the helmet. How many
   head variants does a role with no helmet but with 3 heads get, and does a
   race without helmets (hive humanoid? xenos, mech) still have 3 heads? The
   role files say "3 head variants" uniformly — confirm this is right for all
   races.
4. **Weapons with hands:** does the item asset include the forearm, or just
   hand+wrist? And may one item cover a two-handed grip?
5. **Retry policy on fail:** same budget/re-prompt loop as the old flow?
