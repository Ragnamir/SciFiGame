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
| Удар вперёд | melee | `attack` (one frame per role) |
| Удар вперёд | heavy | `attack_slam` |
| Удар вперёд | runner | `attack_lunge` |
| Удар щитом вперёд | shield | `attack_lunge` |
| Изготовка к стрельбе | shooter | `attack` (shooting is what this frame is; the name stays `attack`) |
| Полёт 1 / Полёт 2 | flyer | `fly_1` / `fly_2` |
| Атака вниз | flyer | `attack_dive` |
| Мёртв | all | `dead` |
| 3 варианта головы | all but runner | `head_1..3` |
| 3 варианта оружия / щита / карабина | item roles | `carbine_1..3`, `shield_1..3`, or the item names (`cleaver`, `mace`, `pipe`, …) |

Head ids are `head_1..3` and the content key changes from `helmet:` to
`head:` for every race. A `helmet_N` name makes the model draw a helmet on
races that have no helmet; the head asset is the race's head, helmet included
when the race wears one. Content is not changed by this document (§Scope note);
this is the naming the new pipeline will emit.

`flyer` has no `idle` frame: a flyer is in flight even when it stays in place —
wings beat, the jetpack plume vents. Its only body frames are `fly_1`, `fly_2`,
`attack_dive` and `dead`.

`dead` stays a `body`-class frame (same canvas band, same `head` anchor).

## 2. Generation

1. **Vision probe** — hard stop if the model cannot see.
2. **Load the two descriptions.** Missing either is a stop.
3. **Text LLM composes the prompt** from the four layers (§2a); the
   deterministic Anatomy lock (§2a1) is appended from `limb_counts.toml`.
4. **Image model renders one sheet** for the (race, role).
5. **No ASCII substitution.** The review model receives the real raster.

### 2a. Prompt layers

The prompt is layered, in this order. Layer 1 is a file on disk and is never
rewritten per run; the text LLM fills layers 2–4; the Anatomy lock is generated
deterministically between the role description and the artistic part:

1. **Shared invariant block** — `refs/style origins/shared_prompt.md`, the same
   for every (race, role): side view, every figure faces right, pixel art, one
   figure per cell, no touching neighbours, flat uniform neutral-grey
   background, no shadows/vignette/seams, hard 1px outline, posterised flat
   tones, no anti-aliasing, no text or labels, plus the separation rules (body
   frames headless and handless, corpse headless and weaponless, a weapon is
   drawn with its hand, no crouch, no frames beyond the list).
2. **Race description** — `races/<race>/style.txt` (content, palette,
   proportions).
3. **Role description** — `roles/<role>/description.txt` (behaviour, frames,
   relative size).
4. **Artistic part** — composed by the text LLM for the (race, role) pair: the
   concrete look of the figure, its silhouette, stance details, how the race's
   materials read in this role (hive shield = chitin plates over grown body,
   mech flyer = jetpack). Free-form, one short paragraph, but it **must not**
   contradict the race/role descriptions, the frame list, the limb counts, or
   any invariant rule; it is the only layer the text LLM writes.

The **Anatomy lock** block (§2a1) is generated in code from
`refs/style origins/limb_counts.toml` and sits between the role description
and the artistic part. The text LLM also receives the same arm/leg counts as
an authoritative constraint in its input, so the artistic part cannot invent a
different number of limbs.

The layer-4 text is part of the prompt that goes to the image model, so it is
reviewed with the rest. The **prompt that was actually sent to the image model
is saved verbatim** for every run, together with the sheet and the verdict.

### 2a1. Limb counts

`refs/style origins/limb_counts.toml` is the user-editable source of truth for
desired limb counts. Arms and legs are configured **separately** and merged
field by field in this order:

    [default] -> [<race>] -> [<race>.<role>]

The file must keep `[default]` with both `arms` and `legs`; an explicit `0` is
a real count, not "unset". Unknown races, roles, keys or negative/non-integer
values are a hard error. The resolved counts feed two places:

1. the deterministic **Anatomy lock** block in the image prompt
   (`anatomy_block` in `asset_pipeline/limbs.py`, composed by
   `asset_pipeline/prompt.py`), which states the exact arm and leg count for
   every living body frame and wins over any other prompt text;
2. the vision-review **limb-count instruction** (`review_block`) and the
   deterministic `verdict.json` audit (`audit_verdict` / `apply_limb_audit`).

The check covers **living body frames only**: frames whose class is `body` and
whose id is not `dead`. The dead corpse frame is excluded. Separate head and
item assets, hands gripping an item, and appendages (wings, tails, tentacles,
jetpacks) are not arms or legs. Any mismatch, missing count or invalid count is
a **FAIL for every race**, and puts `limb_count` in `failed_checks`.

`verdict.json` gains:

```json
"limb_counts": {
  "expected": {"arms": 0, "legs": 6},
  "frames": {"run_1": {"arms": 0, "legs": 6}},
  "ok": true,
  "mismatches": []
}
```

and each counted frame carries `"limbs": {"arms": <n>, "legs": <n>}`. The
report/console output prints the expected counts, every frame's counts and the
`limb_count` PASS/FAIL line.

### 2c. Saved run outputs

For every (race, role) run the pipeline saves under the run's output directory:

- `prompt.txt` — the exact prompt sent to the image model (all layers plus the
  Anatomy lock; the shared block is copied in, not referenced, so the file is
  self-contained);
- `sheet.png` — the generated sheet;
- `verdict.json` — the vision verdict (pass/fail, failed checks, cut
  rectangles, anchors, per-frame `limbs` and the `limb_counts` block);
- on pass, the cut assets (parts, palette, anchors, manifest) and the test
  assembly/preview.

Nothing is overwritten silently: a re-run writes a new timestamped run
directory. The saved prompt is enough to reproduce the run by hand.

### 2b. Rules the prompt must carry and review must enforce

1. **Step phase.** `run_1` and `run_2` legs clearly different — contact pose vs
   passing/reach pose, opposite leg forward (thigh and shin angles visibly
   mirrored, not just the feet). Near-identical legs = fail. Applies to every
   role with step frames.
2. **Heads separate.** Enemy body frames are headless; the head asset is drawn
   on its own. A head on a body = fail (except `runner`).
3. **Corpse clean.** `dead` has no head and no weapon (except `runner`).
4. **Weapons carry hands only.** A weapon, shield or carbine is drawn together
   with ONLY the hands that grip it, cut at the wrist; no forearm or arm above
   the wrist. Hands are always closed in a firm grip on the item (for a carbine:
   rear hand closed on the handle, forward hand closed under the forend, a
   shooting grip). A floating weapon, a forearm, an open/relaxed hand, or a
   handless body (non-runner) = fail.
5. **No crouch, no extra frames.** Only the frames the role description lists
   are drawn; the sheet may not add or drop poses.
6. **Distinct variants.** The three head variants and the three item variants
   must each carry their own race-appropriate defining detail (for example a
   horn, oversized mandibles, extra eyes, a longer barrel, a sight, an oversized
   magazine, a glowing growth, a bony ridge); no two variants share the detail.
   Near-identical variants = fail.
7. **Limb count.** Every living body frame must show exactly the arm and leg
   counts in `limb_counts.toml` (Anatomy lock). `dead`, separate head/item
   assets, item-gripping hands and non-arm/non-leg appendages are excluded.
   Mismatch, missing or invalid count = **fail for every race**.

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

The limb-count contract is implemented in `asset_pipeline/limbs.py` and
`asset_pipeline/prompt.py` (loader, Anatomy lock, text-LLM constraint, reviewer
block and verdict audit); the CLI is `python3 asset_pipeline/limbs.py ...` and
`python3 asset_pipeline/prompt.py ...`. The rest of the flow is still a spec.
`refs/*/run.yaml` still contain
`absent_by_design`, `crouch` rows, and band grids; `game/content` still lists
`crouch`, `attack_overhead`/`attack_thrust` for melee and `helmet:` as the
combos key. No asset generator, run config or game content is changed by this
document. Content updates implied by the new flow: `head:` instead of
`helmet:`, melee `attack` as one frame, no `crouch`, shooter attack frame is
`attack`, flyer has no `idle`.

## Open questions

1. **Shooter art has a muzzle anchor**, and the shooting frame is `attack`:
   the gun is held horizontally while aiming. Where does the muzzle point at
   the moment of the shot — is the muzzle anchor reported per frame
   (`attack` only) or once per carbine item? Currently the doc says per item
   (single `muzzle` anchor); confirm the projectile spawns from that static
   item anchor.
2. **`head_1..3` id and content key.** This changes `game/content`
   (`combos`: `helmet:` → `head:`). Ok to make this a code change when
   implementation starts, or does the pipeline keep emitting `helmet_N` and
   the rename is separate?
3. **Shared block is copied into `prompt.txt`.** The saved prompt thus
   duplicates `shared_prompt.md` content. Fine, or should `prompt.txt` store
   a hash of the shared block instead?
4. **Limb counts for the vision reviewer.** `review_block` asks the vision LLM
   to report per-frame `limbs`; `apply_limb_audit` enforces it deterministically
   even if the model omits the field. Confirm whether the reviewer prompt
   itself should carry `review_block` verbatim or only the schema fields.
