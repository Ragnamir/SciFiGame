# New asset pipeline — vision-first sprite generation

Status: **decisions recorded; the limb-count contract is implemented.** This
folder holds the specification of the replacement asset pipeline plus the
deterministic limb-count helpers (`limbs.py`, `prompt.py`). The legacy
`ai_sprite_flow.py` flow stays untouched for now.

## The non-negotiables

1. **Vision is the foundation.** The whole pipeline rests on a vision-capable
   LLM. Without vision it is a hard stop — no text-only fallback, no degraded
   mode.
2. **Every example needs a description.** Race style examples and role
   examples are not fed to the generator raw: each race has a written style
   description and each role a written role description, and the prompt is
   composed from those texts.
3. **The frame list is fixed before generation.** For every race/role the list
   of frames required for animation is declared up front (in the role
   description), not discovered after the sheet is drawn.
4. **Limb counts are explicit.** `refs/style origins/limb_counts.toml` sets
   desired arm and leg counts separately; the Anatomy lock block is part of
   every prompt and the vision review checks living body frames against it
   (mismatch = FAIL for every race, `dead` excluded).

## The agreed model

The single source of truth is **two separate written descriptions**:

- **race description** — what the race looks like (content);
- **role description** — what the role does and which frames it needs (shape).

They are kept apart and **combined at generation time** into one prompt: the
role decides which frames we need, the race decides what is drawn in them.

Then: **text LLM writes the prompt -> image model renders one sheet -> vision
LLM inspects it and returns a deterministic, coordinate-bearing verdict ->
on pass, a deterministic script cuts the sheet and builds the asset set.**

## Documents

- `PRINCIPLES.md` — the three standing rules (vision is a hard gate, examples
  carry descriptions, the frame list is declared up front).
- `FLOW.md` — the agreed flow, the known generation errors, the review and
  cut contract, and the open questions.
- `INVENTORY.md` — what exists in the repo today against the inputs.
- `limbs.py` — limb-count loader/validator, Anatomy lock, reviewer block and
  verdict audit (`python3 asset_pipeline/limbs.py show hive runner`).
- `prompt.py` — deterministic prompt composition with the Anatomy lock
  (`python3 asset_pipeline/prompt.py show|llm ...`).

## Style inputs

All prompt inputs live under `refs/style origins/`:

- `shared_prompt.md` — the invariant first layer of every prompt;
- `races/<race>/style.txt` + `style.jpg` — what the race looks like;
- `roles/<role>/description.txt` — what the role does and which frames it has;
- `limb_counts.toml` — editable arm/leg counts (`[default]`, `[race]`,
  `[race.role]`, field-by-field merge).

Every run saves the exact prompt sent to the image model as `prompt.txt`.
