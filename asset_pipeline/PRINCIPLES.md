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
  width, shading model, proportions, surface, background, canvas rules. Derived
  from the style image under `refs/style origins/`.
- **Role description** — what the role does and which frames it needs (shape):
  movement, attacks, equipment, the frame list, and what is absent-by-design.

The role decides the frames; the race decides what is drawn inside them. The
text LLM composes the generation prompt from the two descriptions. The vision
LLM judges candidates against the same two descriptions and the frame list.
Neither description is rewritten per run from whatever the generator produced.

Additional drawing rules that the prompt carries and review enforces:

- the two step frames must show clearly different leg phases;
- body frames are headless — heads/helmets are separate assets;
- a weapon is drawn together with the hands that hold it, never pasted on top
  of a body.

## 3. The frame list is known before generation

For every (race, role) pair the pipeline needs a declared list of animation
frames: names, classes (body / corpse / helmet / item), and what each frame
shows. This list is the contract that:

- the generator prompt is built from,
- the vision check verifies ("is every required pose actually drawn, and is it
  the right pose?"),
- the deterministic asset pipeline consumes afterwards.

Frames that a role deliberately does not have (a quadruped has no crouch, a
flyer has no idle) are recorded as absent-by-design with a reason, so their
absence is never treated as a missing frame.

The list lives with the role description and is reviewed before art is
generated. Generation does not get to add or drop poses.

## 4. Vision review returns coordinates; the cut is a plain script

The vision LLM receives the real raster (never an ASCII/text stand-in) and
answers deterministically: `pass` or `fail`, and on a pass the cut rectangles
for every frame plus the anchor coordinates. On a pass, an ordinary script
crops the image with those coordinates and builds the asset set and a test
assembly, with no LLM calls and no heuristic branching. On a fail nothing is
cut; the prompt is revised and the image regenerated.
