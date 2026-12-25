# Proposed flow — to discuss

This is a sketch of the new flow, written to make the open questions concrete.
Nothing here is final.

## Inputs (all required, all reviewable)

| input | source | state today |
|---|---|---|
| style image | `refs/style origins/<race>.jpg` | exists for 5 races |
| style description | text, one per race | missing |
| role example image | reference sheet per role | partial (see `INVENTORY.md`) |
| role description | text, one per role | missing |
| frame list | per (race, role): frames + classes + absent-by-design | in `run.yaml`, inconsistent with game content |

## Shape of a run

1. **Gate — vision probe.** Stop immediately if the model cannot see.
2. **Read inputs.** Load style description + role description + frame list for
   the target pair; refuse to continue if any is missing.
3. **Plan the frames.** Turn the frame list into the concrete set of images to
   produce (one per frame? one per sheet? — open question).
4. **Generate.** Image model produces the frames.
5. **Vision review.** The seeing model checks each produced image against the
   style description and the role description, and checks that the requested
   pose is present and is the right pose.
6. **Retry or accept.** Failures are re-prompted with concrete notes; accepted
   frames go to the existing deterministic art pipeline.

## Open questions to settle before code

1. **Unit of generation.** One sheet per role (as today, with a band grid) or
   one image per frame (simpler prompts, more calls, easier per-frame review)?
2. **Who writes the descriptions.** Hand-authored and versioned, or
   LLM-written once and then treated as frozen input? (A description written by
   the same model that reviews would be self-referential.)
3. **Where descriptions live.** Alongside the images (`refs/style origins/`,
   per role dir) or in a central manifest under `asset_pipeline/`?
4. **Frame list truth.** `run.yaml` and `game/content/races/rebels/*.yaml`
   currently disagree on frame names and absence. Which side is canonical and
   how do the other gets generated from it? (Details in `INVENTORY.md`.)
5. **Role vs race scope.** Roles exist for `rebels` in game content; other
   races (`hive`, `undying`, `xenos`, `mech`) have reference material but no
   content definitions yet. Does the pipeline generate per race or prototype on
   one race first?
6. **Fate of `ai_sprite_flow.py`.** Replace it, or keep the deterministic
   analyze/finalize tail and swap only the front end?
