# Hive shooter — run 20261225-184054

## Stage
Prompt composed from the revised four-layer stack (`refs/style origins/shared_prompt.md`
+ race hive + role shooter + artistic part), image rendered live with
`nano-banana-2.1` via the gateway (quote 2.71 RUB, job `cmy3a6c7910xtzy01v7snztxp`),
then reviewed by the vision LLM against the race style origin.

## Verdict
`fail` — style_match **0.80**. Only one check failed: **frame_list**.

| check | result |
|---|---|
| frame_list | FAIL — 12 figures drawn: 4 bodies, 1 dead, 3 heads, **4 carbines** (11 required) |
| no_crouch | pass |
| body_headless | pass |
| body_no_hands | pass — arms end in blunt wrist stumps, no digits/claws |
| dead_clean | pass |
| heads_distinct | pass — horn head / huge toothed mandibles / long-antenna skull |
| carbines_with_hands | pass — wrist-cut closed hands, rear on handle, forward under forend |
| carbines_distinct | pass — three distinct types, 4th extra duplicates the pendant-sac type |
| step_phases | pass — wide contact stride vs bent passing leg |
| style_match | pass — 0.80; bodies read a little more humanoid, pixels slightly finer |
| background | pass — flat dark grey ~#3e3e3e (slightly darker than #464646) |
| safe_separation | pass |

All three previous failures (body_no_hands, heads_distinct, step_phases) are now
resolved. The new failure is an extra frame: the model drew a fourth carbine
variant instead of three.

## Suggested enhancement
1. **Harden the frame-count rule (primary).** In the artistic part add an explicit
   count sentence: "The sheet contains exactly 11 figures in 3 rows: row 1 —
   4 body frames; row 2 — dead + 3 heads; row 3 — exactly 3 carbines, NOT 4.
   Never add a fourth carbine." Optionally also drop the redundant "no more and no
   fewer" repetitions in the shared block so only one count statement governs.
2. **Note the pixel/scale mismatch (cosmetic).** The sheet reads with finer pixel
   grain than the style origin; consider adding "medium pixel grain, 2-3 px
   clusters" to the artistic part to tighten style_match past 0.85.
3. **Re-run once** with the count sentence added; expect pass. No change to the
   shared invariant block is required — the three earlier failures are fixed by
   the current rules.
