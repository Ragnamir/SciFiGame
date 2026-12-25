# New asset pipeline — vision-first sprite generation

Status: **design draft, no code yet.** This folder collects the specification of
the replacement asset pipeline before anything is implemented. The legacy
`ai_sprite_flow.py` flow stays untouched until the design is agreed.

## The three fixed decisions

1. **The pipeline depends on an LLM that can see.** Vision is the core of the
   flow, not an optional reviewer. If the configured model cannot read images,
   the pipeline stops hard before doing any work — there is no text-only
   fallback path.
2. **Style examples and role examples each carry a written description.** The
   images under `refs/style origins/` and the role reference sheets are not
   enough on their own; every one of them has to be described in words and the
   description is part of the pipeline input.
3. **The frame list for a race/role is declared up front.** Before any image
   is generated, it must be known exactly which frames a role needs for its
   animations (loops, attacks, death, crouch, absent-by-design frames). The
   list is a reviewable contract, not something derived afterwards from
   whatever a generator happened to draw.

## Files

- `PRINCIPLES.md` — the three decisions expanded, with what "hard stop" means.
- `FLOW.md` — the proposed flow (stages, gates, inputs/outputs) and the open
  questions to settle before writing code.
- `INVENTORY.md` — what already exists in the repo for each of the three
  inputs, and where today's data contradicts itself.

## Non-goals (for now)

- No generator, schema or CLI is fixed in this draft.
- No decision yet on whether generation produces one sheet per role or one
  image per frame (see `FLOW.md`, Open questions).
