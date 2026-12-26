# Hive runner — run 20261226-093315

## Stage
Prompt composed from the four-layer stack (`refs/style origins/shared_prompt.md`
+ race hive + role runner + artistic part), image rendered live with
`nano-banana-2.1` via the gateway (quote 2.71 RUB, job `cmy41mnvb06iczy01gl3de7yb`,
50.8 s), then reviewed by the vision LLM against the race style origin.

Runner is the exception role: no separate parts, every frame is a complete
figure with head and legs, no items. Required frames (5): run_1, run_2, idle,
attack_lunge, dead.

## Verdict
`fail` — style_match **0.55**. Only one check failed: **style_match**.

| check | result |
|---|---|
| frame_list | pass — exactly 5 figures: 2 run, idle, lunge, dead; no extra assets |
| no_crouch | pass |
| complete_frames | pass — head and own legs attached in every figure |
| dead_complete | pass — collapsed low, head attached, legs curled |
| no_weapon | pass — no weapon, no humanoid arms or hands |
| step_phases | pass — distinct leg phases, equal body height, facing right |
| attack_lunge | pass — pitched forward, front legs reaching, mandibles open |
| facing_right | pass |
| style_match | FAIL — palette close, but smoother / less hatched, thinner outline, slimmer legs, simplified chitin plating |
| background | pass |
| safe_separation | pass |

Cut rectangles and head anchors were returned in `verdict.json`; no cut assets
were produced because the verdict is fail.

## Suggested enhancement
1. Strengthen the style language in the artistic part: heavier dense pixel
   hatching, thicker 2 px black outline, chunkier segmented legs with strong
   joints, large overlapping carapace plates with grey joint shadows and
   visible groove lines — closer to the heavy beetle in the style origin.
2. Keep everything else unchanged (layout, frame list, step phases, lunge and
   corpse all passed).
