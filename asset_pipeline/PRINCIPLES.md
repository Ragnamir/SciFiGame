# Principles of the new asset pipeline

## 1. Vision LLM is mandatory

The pipeline is built around a model that can actually look at images. Vision
is used at every decision point: reading the style examples, checking whether
a generated frame matches the style, and checking whether the drawn pose is
the pose the frame contract asked for.

The hard-stop rule:

- On start, the pipeline runs a vision probe: it sends a small known image with
  a question only a seeing model can answer correctly.
- If the probe fails, the pipeline exits with an error and does not run a
  text-only approximation. There is no "degraded mode" that produces assets
  from prompts alone, because such assets would pass a text review while being
  wrong on screen.
- The result of the probe is the gate for every later stage; an explicit
  override exists only for tests and must be recorded in the output as
  "vision bypassed".

Why this matters: the old flow already had a partial vision reviewer, but
generation and brief-writing could fall back to deterministic text. The new
pipeline treats the fallback itself as a failure, not a convenience.

## 2. Race and role descriptions are the source of truth

There are two kinds of descriptions, **kept separate** and combined only when
generating:

- **Race description** — what the race looks like (content): palette, outline
  width, shading model, proportions, surface, background, canvas rules. Lives
  at `refs/style origins/races/<race>/style.txt` next to `style.jpg`.
- **Role description** — what the role does and which frames it needs (shape):
  movement, attacks, equipment, the frame list. Lives at
  `refs/style origins/roles/<role>/description.txt`.

The role decides the frames; the race decides what is drawn inside them. The
text LLM composes the generation prompt from the two descriptions. The vision
LLM judges candidates against the same two descriptions and the frame list.
Neither description is rewritten per run from whatever the generator produced.

Additional drawing rules that the prompt carries and review enforces:

- the two step frames must show clearly different leg phases;
- enemy body frames never include the head. The head asset is drawn per race:
  a bare head or a helmet (human-style races) — whatever the race wears, three
  visually distinct variants, never a helmet layer pasted over a head;
- the hand is drawn **only** together with the weapon (hand + weapon is one
  item asset); body frames have no hands and no head. The exception is the
  `runner` role, which has no separate parts at all — its body frames are
  complete with head and hands;
- the `dead` frame of every role except `runner` is a corpse with **no head
  and no weapon**; head and weapon are assembled from their separate assets;
- no two-handed melee weapons for enemies. Carbines are the only two-handed
  item: one item asset per carbine, grip on the handle + forend;
- a weapon is never pasted on top of a body;
- every living body frame shows exactly the arm and leg counts in
  `limb_counts.toml`; `dead`, separate head/item assets, item-gripping hands
  and non-arm/non-leg appendages are not counted; any mismatch is a FAIL for
  every race.

Roles that carry items:

| role | items | parts |
|---|---|---|
| melee | 3 one-handed melee weapons | 3 heads |
| heavy | 3 heavy melee weapons | 3 heads |
| flyer | 3 melee weapons | 3 heads |
| shield | 3 shields (shield + hand) | 3 heads |
| shooter | 3 carbines (grip + forend hand, muzzle) | 3 heads |
| runner | none | none (complete bodies) |

Anchors reported by the vision verdict:

- `head` — where the head attaches: the neck socket / the logical place the
  head goes. The vision model estimates it on the headless body.
- melee weapon: **grip only**;
- carbine: grip (hand on the handle) + muzzle (where the shot is drawn);
- shield: grip.

## 2a. Prompt composition

The generation prompt is layered, in this order:

1. **Shared invariant block** — `refs/style origins/shared_prompt.md`, the same
   for every (race, role): side view, all figures look right, pixel-art style,
   flat uniform background with no shadow/vignette, one figure per cell, hard
   outline and posterised flat tones, no anti-aliasing, no text/labels, the
   frame separation rules (headless and handless bodies, weapon with its hand,
   no crouch, no extra frames). It belongs to the style inputs and lives next
   to `races/` and `roles/`.
2. **Race description** — `style.txt` (content and palette).
3. **Role description** — `description.txt` (frames, behaviour, relative size).
4. **Artistic part** — composed by the text LLM from the (race, role) pair:
   the concrete look of the figure, its proportions, stance details, how the
   race's materials translate into this role's silhouette. Free-form, one short
   paragraph, but it **must not** contradict the race/role descriptions, the
   frame list, the Anatomy lock, or any invariant rule above. It is the only
   layer the text LLM writes.

The **Anatomy lock** is a deterministic block generated from
`refs/style origins/limb_counts.toml` (arms and legs configured separately,
merged `default -> race -> role`). It is appended between the role description
and the artistic part, states the exact arm and leg count for every living body
frame, and wins over any other prompt text. The text LLM receives the same
counts as a hard constraint in its input.

The invariant block is not rewritten by the text LLM per run.

**The prompt that was sent to the image model is always saved verbatim** with
the sheet and the verdict (`prompt.txt` in the run directory), so any result
can be reproduced and the exact wording audited.

### Removed concepts

- **No absent-by-design.** A role's frame list is exactly the list in its role
  description. Nothing is recorded as "absent"; a frame that the role does not
  list simply does not exist for that role.
- **No crouch for enemies.** No enemy role has a crouch frame, anywhere.
- **No fixed grid.** `run.yaml` band rows are not part of the new flow. The
  layout of the generated sheet and the cut rectangles are reported by the
  vision LLM in its verdict.

## 3. The frame list is known before generation

For every (race, role) pair the pipeline needs a declared list of animation
frames: names, classes (body / corpse / head / item), and what each frame
shows. This list is the contract that:

- the generator prompt is built from,
- the vision check verifies ("is every required pose actually drawn, and is it
  the right pose?"),
- the deterministic asset pipeline consumes afterwards.

The list lives inside the role description and is reviewed before art is
generated. Generation does not get to add or drop poses. There is no separate
absence record: what the role description does not list, the role does not
have.

## 4. Vision review returns coordinates; the cut is a plain script

The vision LLM receives the real raster (never an ASCII/text stand-in) and
answers deterministically: `pass` or `fail`, and on a pass the cut rectangles
for every frame plus the anchor coordinates. On a pass, an ordinary script
crops the image with those coordinates and builds the asset set and a test
assembly, with no LLM calls and no heuristic branching.

## 5. No retries, no prompt loops

The pipeline generates one sheet per requested (race, role) pair, reviews it
once, and moves on. A fail does not stop the run and does not trigger a
re-prompt: the verdict, the image and the failed checks are saved, and the next
pair proceeds. The user lists the pairs to regenerate and the pipeline picks up
the current descriptions for those pairs.
