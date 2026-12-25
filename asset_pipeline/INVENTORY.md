# Inventory — what exists today against the three inputs

Read-only survey of the repo as of this draft. It lists where the three new
inputs already have material and where the current data disagrees with itself.

## 1. Vision dependency

- `ai_sprite_flow.py` has `_require_vision` (vision probe cached for 24h in
  `.cache/vision_probe/`) used by `review`/`inspect`/`generate`.
- `brief` can fall back to a deterministic text brief with `--no-llm`; the
  legacy `sprite_pipeline.py` path is entirely text/deterministic.
- So vision is enforced only at review time today. The new decision moves it
  to the very start, with no fallback.

## 2. Style examples

| race | style image | description |
|---|---|---|
| rebels | `refs/style origins/rebel.jpg` | none (only a line in `IMAGE_MODEL_FLOW.md`) |
| hive | `refs/style origins/hive.jpg` | none |
| undying | `refs/style origins/undead.jpg` | partial prose in `PLAN_UNDEAD_AI_ASSETS.md` |
| xenos | `refs/style origins/alien.jpg` | none |
| mech | `refs/style origins/robot.jpg` | none |

`refs/style_analysis.md` has measured numbers (palette luminance, saturation)
but not a written style description.

## 3. Role examples

`refs/rebels/source_sheets/` holds raw uploaded sheets (Flyer.jpg, Heavy.jpg,
media-*.jpg). Per-role run contracts exist under `refs/<race>/<role>/run.yaml`
for rebels, hive, mech (runner only), xenos (runner/shooter), undying. Role
descriptions as such do not exist; `refs/incoming/<race>/<role>/brief.md` is
the closest — it is a per-role description written by the old flow, but it
describes the sheet being requested, not the role in general.

Role list (from `protocol/game_constants.json`): `runner`, `melee`, `shooter`,
`flyer`, `shield`, `heavy`.

## 4. Frame lists — sources and conflicts

Three places name the frames a role needs:

1. `refs/<race>/<role>/run.yaml` — `frames` plus `absent_by_design`
2. `game/content/races/rebels/<role>.yaml` — `sprites.bodies`
3. `assets/formal/enemies/<race-dir>/<role>/parts/` — what was actually drawn

They disagree today:

- **flyer (rebels)**: game content asks for `run_1, run_2, idle, attack_dive`;
  run.yaml has `fly_1, fly_2, attack_dive, dead` and marks `idle`, `crouch`
  absent; game content also says `equipment: none, combos: []` while run.yaml
  lists helmets and three swords.
- **heavy (rebels)**: game content asks for `attack_slam`, `crouch`; run.yaml
  has `attack` and marks `crouch` absent; weapon ids differ (`hammer_1..3`
  in content vs `chainsaw/pickaxe/sledge` in run.yaml).
- **melee (rebels)**: game content includes `run_1`; run.yaml has no `run_1`.
- **undying/shooter**: run.yaml omits `crouch`; other races' shooters include
  it.
- Shipped formal parts under `assets/formal/enemies/undying/` are also missing
  frames relative to the contracts (for example undying/melee has no `run_1`,
  undying/shooter has no `crouch` or three carbines).

This is the strongest argument for the new rule: the frame list must be fixed
once, in one canonical place, before generation.
