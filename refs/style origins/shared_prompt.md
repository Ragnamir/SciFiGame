# Shared prompt — invariant block for every enemy sprite sheet

This block is the first layer of every generation prompt. It is identical for
every (race, role) pair and is never rewritten per run. The text-LLM layers
(race description, role description, artistic part) are appended after it.

```
Render a pixel-art enemy sprite sheet.

View and reading
- Side view. Every figure faces right.
- One isolated figure per cell, fully inside its cell, not touching neighbours,
  no shared outlines.
- Flat, uniform, neutral-grey background (around #464646). No gradient,
  vignette, texture, seams or cast shadows.

Art style
- Hard 1px outline, clean posterised flat tones, no anti-aliasing.
- Limited palette, roughly 5 dominant tones. No photographic detail.
- No text, labels, numbers, frames or guide lines.

Assembly rules (the game composites the parts later)
- Frames classed as body show the figure WITHOUT head and WITHOUT hands, except
  the runner role, whose frames are complete (head, hands and all). A complete
  frame shows the head and every limb required by the Anatomy lock; hands are
  drawn only when the Anatomy lock gives arms > 0.
- When the Anatomy lock gives arms > 0, body-frame arms end at the wrist joint:
  the arm stops in a clean wrist end. Never draw a hand, fingers, a mitten, a
  claw or a paw at the end of a body arm. If the Anatomy lock gives arms = 0,
  no arms and no hands are drawn in any body frame.
- The corpse frame (dead) has NO head and NO weapon, except the runner role,
  where the corpse is complete. Limitations of the Anatomy lock apply to living
  body frames only; the dead corpse is excluded from the limb-count check.
- A weapon, shield or carbine is drawn together with ONLY the hands that grip
  it, as one separate item. Cut at the wrist: draw the hand and the wrist, NEVER
  the forearm or any part of the arm above the wrist. Hands on an item exist
  only when the Anatomy lock gives arms > 0.
- Hands on an item are always closed in a firm grip on the item: for a carbine
  the rear hand is closed around the handle and the forward hand is closed
  under the forend; the two hands are held on the weapon in a shooting grip,
  never open, flat or relaxed. For a one-handed weapon, shield or shield-like
  item: one closed hand on the grip.
- The head asset is drawn separately, one asset per race: a bare head or a
  helmet, whatever the race wears. The three head variants are three clearly
  different heads — each variant carries its own unique, race-appropriate
  defining detail (for example a protruding horn, or huge open mandibles, or a
  second pair of eyes with segmented antennae), and no two variants share that
  detail.
- The three item variants (weapons, shields, carbines) are three clearly
  different objects — each variant carries its own unique, race-appropriate
  defining detail (for example a longer barrel, a sight, an oversized magazine,
  a glowing yellow outgrowth, a bony ridge), and no two variants share that
  detail.
- Do NOT paint a head, hand or weapon into a body frame, and do NOT paste a
  weapon onto a body.

Frame rules
- Same figure, same proportions, same limb count in every living body frame.
- The exact number of arms and legs is defined by the Anatomy lock appended to
  this prompt. If any sentence in this shared block, the race description, the
  role description or the artistic part disagrees with those numbers, the
  Anatomy lock wins.
- Step frames: run_1 and run_2 form a true walk cycle. In run_1 one leg is
  stretched forward in a contact pose while the other is back and bent; in
  run_2 the legs swap — the opposite leg is forward and the first leg is back
  or passing under the body. The thigh and shin angles must visibly mirror, not
  just the feet; the figure keeps the same facing direction and body height.
  Near-identical legs in the two step frames = fail. This applies to every
  role that has step frames.
- No crouch frame for any role.
- Draw exactly the frames listed for the role, no more and no fewer.
```

The documented frame ids, the per-role frame lists and the description layers
live in `races/<race>/style.txt` and `roles/<role>/description.txt`.
