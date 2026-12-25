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

## 2. Every style example and every role example has a description

Two kinds of reference images are inputs:

- **Style examples** — one image per race under `refs/style origins/`
  (`alien.jpg`, `hive.jpg`, `rebel.jpg`, `robot.jpg`, `undead.jpg`).
- **Role examples** — reference sheets or poses showing how a role (runner,
  melee, shooter, shield, heavy, flyer) is shaped and animated.

Each image must have a written description stored next to it. The description
is not a caption for humans; it is pipeline input:

- The style description states what makes the style recognisable: palette
  (number of flat tones, key colours), outline width, shading model
  (posterised, no gradients), proportion and silhouette rules, background
  colour, canvas conventions.
- The role description states what makes the role readable in gameplay: body
  shape and size, how it moves, how it attacks, what equipment it carries, and
  what is deliberately absent (for example, a flying role has no idle or crouch
  frame).

The descriptions are what the pipeline feeds to the vision model when it
checks a new image: "does this candidate match the style description?" and
"does this pose depict the role description?" Without them the vision check
has nothing stable to compare against, and the result drifts with the model.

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

The list lives with the role contract and is reviewed before art is generated.
Generation does not get to add or drop poses.
