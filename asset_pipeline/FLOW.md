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
- **The corpse has no head and no weapon.** `dead` (every role except runner) is
  a headless, weaponless body; head and weapon are composited from their own
  assets.
- **Exception: `runner`** has no separate parts at all — its body frames
  including `dead` are complete: head, hands, no items. Simple cheap enemy —
  a dog for humans, a skeleton for undying, a small fast bug for hive.
- **No two-handed melee for enemies.** A carbine is the only two-handed item,
  one item asset per carbine, grip on the handle and forend.
- **Shield = shield + hand**, same as a melee weapon: 3 shields + 3 heads.
- **Frame ids are English** in the prompt, the verdict and the output assets
  (mapping in §1a).

### 1a. Frame ids (canonical, taken from `game/content`)

Ids are English in the prompt, the verdict and the output assets. The attack
id is per-role, as the game content already names it:

| description name | role | id |
|---|---|---|
| Шаг 1 / Шаг 2 | all | `run_1` / `run_2` |
| Спокойная стойка | all but flyer | `idle` |
| Удар вперёд | melee | `attack_overhead` / `attack_thrust` (see open question 4) |
| Удар вперёд | heavy | `attack_slam` |
| Удар вперёд | runner | `attack_lunge` |
| Удар щитом вперёд | shield | `attack_lunge` |
| Изготовка к стрельбе | shooter | `attack` |
| Полёт 1 / Полёт 2 | flyer | `fly_1` / `fly_2` |
| Атака вниз | flyer | `attack_dive` |
| Мёртв | all | `dead` |
| 3 варианта головы | all but runner | `helmet_1..3` |
| 3 варианта оружия / щита / карабина | item roles | `carbine_1..3`, `shield_1..3`, or the item names (`cleaver`, `mace`, `pipe`, …) |

Head ids keep the `helmet_N` naming used by `game/content` (`combos` refer to
`helmet: helmet_N`), even for races whose head is not a helmet.

## 2. Generation

1. **Vision probe** — hard stop if the model cannot see.
2. **Load the two descriptions.** Missing either is a stop.
3. **Text LLM composes the prompt** from the four layers (§2a).
4. **Image model renders one sheet** for the (race, role).
5. **No ASCII substitution.** The review model receives the real raster.

### 2a. Prompt layers

The prompt is layered, in this order; the text LLM fills layers 2–4, layer 1
is a fixed template that is never rewritten per run:

1. **Shared invariant block** — the same for every (race, role): side view,
   every figure faces right, pixel art, one figure per cell, no touching
   neighbours, flat uniform neutral-grey background, no shadows/vignette/
   seams, hard 1px outline, posterised flat tones, no anti-aliasing, no
   text or labels, plus the separation rules (body frames headless and
   handless, corpse headless and weaponless, a weapon is drawn with its hand,
   no crouch, no frames beyond the list).
2. **Race description** — `style.txt` (content, palette, proportions).
3. **Role description** — `description.txt` (behaviour, frames, relative size).
4. **Artistic part** — composed by the text LLM for the (race, role) pair: the
   concrete look of the figure, its silhouette, stance details, how the race's
   materials read in this role. Free-form, but it **must not** contradict the
   race/role descriptions, the frame list, or any invariant rule.

### 2b. Rules the prompt must carry and review must enforce

1. **Step phase.** `run_1` and `run_2` legs clearly different — contact pose vs
   passing/reach pose, opposite leg forward. Near-identical legs = fail.
2. **Heads separate.** Enemy body frames are headless; the head asset is drawn
   on its own. A head on a body = fail (except `runner`).
3. **Corpse clean.** `dead` has no head and no weapon (except `runner`).
4. **Weapons carry hands.** A weapon is drawn together with the gripping hand
   as one item; the shield likewise. A floating weapon or a handless body
   (non-runner) = fail.
5. **No crouch, no extra frames.** Only the frames the role description lists
   are drawn; the sheet may not add or drop poses.

## 3. Vision review — deterministic, coordinate-bearing answer

The vision LLM receives the raster and returns a structured answer:

- `verdict`: `pass` | `fail`
- on pass: **cut rectangles** per frame (frame id + pixel box) and **anchor
  coordinates** per frame:
  - body / corpse frames: `head` — the neck socket, the logical place the
    head attaches on the headless figure. **The vision model reports this
    free coordinate**; it is not derived by a rule.
  - melee item: `grip` only.
  - carbine: `grip` (hand on the handle) and `muzzle` (where the shot is
    drawn).
  - shield: `grip`.
- on fail: the failed checks

There is no band grid to compare against; the vision model reports the layout
it actually sees.

## 4. Deterministic cut

On `pass`, a plain script crops the sheet using the verdict coordinates, with
**no LLM calls and no heuristic branching**, and produces the asset set
(parts, palette, anchors, manifest) plus a test assembly/preview that
composites head + weapon onto the body using the reported anchors.

## 5. No retries, one pass per request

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

1. **Corpse as a class.** Should the manifest group `dead` under `body` (it is
   cut from the same canvas band and needs the same `head` anchor), or as its
   own class? The corpse carries no weapon, so only `head` applies.
2. **`aim` vs `attack` for the shooter.** `game/content/races/rebels/shooter.yaml`
   lists `attack` (and a `crouch` that is now dropped). The role text says
   "Изготовка к стрельбе" (aiming, not firing). Keep `attack` for compatibility
   or name it `aim`?
3. **`helmet_N` naming for non-helmet heads.** Content combos use
   `helmet: helmet_N` for every race, including hive/xenos/mech whose heads are
   not helmets. Keep `helmet_N` as the generic head item id, or rename the
   content key to `head`?
4. **Melee attack frames.** Content lists `attack_overhead` + `attack_thrust`
   for rebels melee; the role text lists one "Удар вперёд". Does the new flow
   keep one attack frame per role (renaming content), or keep both?
5. **`flyer` has no `idle`.** The role text lists `fly_1`, `fly_2`,
   `attack_down`, `dead`; content lists `idle` for flyer. Confirm flyer has no
   standing frame.
