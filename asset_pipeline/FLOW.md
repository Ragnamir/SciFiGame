# Agreed flow

## 1. Descriptions are the source of truth

There are exactly two authored inputs, kept separate:

- **race description** — the content: palette, outline, shading, proportions,
  surface, background. Lives per race (`refs/style origins/<race>.jpg` gets a
  description beside it; see Open questions for the exact file).
- **role description** — the behaviour and the frame list: which frames the
  role needs, what each shows, what is absent-by-design. Lives per role.

They are combined for one (race, role) run. The **role defines which frames
exist; the race defines what is drawn inside them**. Neither overrides the
other, and neither is generated from the image on the fly.

## 2. Generation

1. **Vision probe** — hard stop if the model cannot see (see `PRINCIPLES.md`).
2. **Load the two descriptions** and the frame list. Missing any of them is a
   stop.
3. **Text LLM composes the prompt** from the role description + race
   description + frame list. Not a hand-written prompt, and not a fallback
   text brief.
4. **Image model renders one sheet** for the (race, role) from that prompt.
5. **No ASCII substitution.** The image is never converted to text/ASCII for
   checking. The checker receives the real raster.

## 3. Known generation errors to prevent (must be explicit in the prompt and
checked in review)

1. **Step phase.** `run_1` and `run_2` legs must be clearly different — a
   contact pose and a passing/reach pose, with opposite leg forward. Identical
   or near-identical leg positions in the two step frames are a rejection.
2. **Heads are separate.** The body frames are drawn **headless**; heads
   (and helmets) are separate assets. A body frame with a head drawn on it is
   a rejection.
3. **Weapons carry hands.** A weapon is generated **together with the hands
   that hold it**, as one part, so it never floats over or pastes on top of a
   body. A headless body must have empty hands holding nothing.

## 4. Vision review — deterministic, coordinate-bearing answer

After the image is generated, it goes to the vision-capable LLM. The reply is
a deterministic structured answer, not prose:

- `verdict`: `pass` or `fail`;
- for a pass: **cut rectangles** for each frame (id + pixel/box coordinates so
  the script can crop exactly), and **anchor coordinates** (per frame: head
  anchor, item/hand anchors, as today's `anchors.json` expects);
- for a fail: the failed checks (missing frame, matching step phases, head
  drawn on body, weapon without hands, ...).

Vision judges, among other things: every required frame is present; the step
frames differ; bodies are headless; weapons include their hands.

## 5. Deterministic cut

On a `pass`, a plain script cuts the image using the coordinates from the
verdict. **No LLM calls, no branching/heuristic logic** in this stage. It
produces the asset set (parts, palette, anchors, manifest) and a test
assembly/preview. On `fail`, nothing is cut — the loop goes back to prompt.

## Open questions

1. **Where do the two descriptions live?** Proposal: `race` description next
   to the style image, `role` description next to the role — or one
   `descriptions/` area. Which layout?
2. **Who authors the descriptions, once or per run?** They are the source of
   truth, so likely authored/frozen (human or one-time LLM) and reused; how do
   we version edits that change the contract?
3. **Frame list ownership.** Is the role description itself the only place
   the frame list lives (replacing `run.yaml`'s frame part)?
4. **Headless bodies with current raster format.** Today the sheet is a band
   grid and the pipeline composites helmets onto a head anchor. Removing the
   head from body frames means the head anchor is a fixed point per frame —
   does the vision model report it (it is a free coordinate) or a fixed
   per-role rule?
5. **Weapons with hands** — should items also include a hand/arm when held,
   and does the body's empty hand need a separate "held" overlay, or does the
   item's hand simply cover the empty-hand pose?
6. **Sheet layout.** One image per role with a grid as today, or does the
   vision verdict's cut rectangles make the layout free? (If free, `run.yaml`
   band rows can be dropped and coordinates come only from the verdict.)
7. **Retry budget and who edits the prompt** on fail — same loop as before
   (`cap` attempts, prompt-only re-prompt)?
