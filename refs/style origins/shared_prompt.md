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
  the runner role, whose frames are complete (head, hands and all).
- The corpse frame (dead) has NO head and NO weapon, except the runner role,
  where the corpse is complete.
- A weapon, shield or carbine is drawn together with the gripping hand as one
  separate item. For a carbine one item covers both grip points: the hand on
  the handle and the hand on the forend.
- The head asset is drawn separately, one asset per race: a bare head or a
  helmet, whatever the race wears.
- Do NOT paint a head, hand or weapon into a body frame, and do NOT paste a
  weapon onto a body.

Frame rules
- Same figure, same proportions, same limb count in every body frame.
- Step frames: the two step frames (run_1, run_2) must show clearly different
  leg phases — contact pose vs. passing/reach pose, opposite leg forward.
- No crouch frame for any role.
- Draw exactly the frames listed for the role, no more and no fewer.
```

The documented frame ids, the per-role frame lists and the description layers
live in `races/<race>/style.txt` and `roles/<role>/description.txt`.
