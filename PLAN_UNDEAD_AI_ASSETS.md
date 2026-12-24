# Plan — AI sprite-sheet flow for all undead (undying) roles

This document records the plan and the execution record for generating the
sprite sheets of the **undead / `undying`** race for **every role** through the
`ai_sprite_flow.py` pipeline. It follows the reference-grounded flow described
in `contracts/AI_SPRITE_SHEET_FLOW.md` and `IMAGE_MODEL_FLOW.md`.

## 1. Objective

Produce, for each of the six `undying` roles, a validated sprite sheet built
from the shared **undead style origin** and an example-sheet grid, judged by a
vision LLM for style match and per-part presence, then re-run through the
deterministic reviewer / segmentation / binding before it is handed to
`sprite_pipeline.py` for phase A (proposals) and phase B (assets).

The style target, from `refs/style origins/undead.jpg`: a bone-white zombie with
mossy-green patina, a single hard black 1 px outline, ~5 flat posterised tones,
side view, on a flat dark-neutral grey backdrop. No anti-aliasing, no gradients.

## 2. Scope — the six roles

| Role    | Sheet            | Body canvas | Dead canvas | Equipment        | Equipment parts                 |
|---------|------------------|-------------|-------------|------------------|---------------------------------|
| runner  | runner_sheet.jpg | 56x40       | 64x48       | none (quadruped) | —                               |
| melee   | melee_sheet.jpg  | 48x64       | 64x48       | helmet+item      | 3 helmets, cleaver/mace/pipe    |
| shield  | shield_sheet.jpg | 48x64       | 64x48       | helmet+item      | 3 helmets, 3 shields            |
| shooter | shooter_sheet.jpg| 48x64       | 64x48       | helmet+item      | 3 helmets, 3 carbines           |
| heavy   | heavy_sheet.jpg  | 64x80       | 96x48       | helmet+item      | 3 helmets, chainsaw/pickaxe/sledge |
| flyer   | flyer_sheet.png  | 64x64       | 64x48       | helmet+item      | 3 helmets, chain/flame/energy sword |

Each role already has a layout contract at `refs/undying/<role>/run.yaml`
(positional rows/bands -> slot ids + classes). These are the single source of
truth for the grid; the request bundle and the reviewer both read them.

`runner` is `equipment: none`, so its body/corpse cells are bare (no helmet, no
weapon) by the equipment-separation rule. All other roles must draw body/corpse
cells bare-headed with empty hands; helmets live only in `<helmet>` cells and
weapons only in `<item>` cells (the game composites them at anchors).

## 3. Pipeline stages and gates

The flow is `request -> brief -> generate -> review -> inspect -> handoff ->
analyze -> finalize`. Each stage has a gate; a non-passing gate stops the run
before the next (and before any spend).

1. **Vision gate** (`_require_vision`): the reviewer LLM must actually read a
   probe image, checked once and cached for 24 h (`.cache/vision_probe/`). If it
   cannot see, every vision stage stops hard with an actionable message.
2. **brief** — an LLM art description authored from the style origin + example
   sheet. Falls back to a deterministic brief only when `--no-vision`/no key.
3. **requests** — assembles `refs/incoming/undying/<role>/`:
   `style_reference.jpg`, the example sheet copy, `layout.png` (paint-by-grid
   hint), local `reference.png`, `prompt.txt`, `request.json`.
4. **generate** — upload refs to the nano-banana gateway, quote (free), submit,
   poll, download `response.png`, run the layout-aware reviewer; on non-PASS it
   folds the notes back into the prompt and retries up to `cap` (3), each
   attempt quarantined under `attempts/`. **Live submits are locked by default.**
5. **inspect** — pre-asset gate: style match + every required part present.
6. **handoff** — copy the accepted sheet flat and emit `run.yaml`.
7. **analyze** (phase A) — `sprite_pipeline.py` writes `anchors_proposal.json`
   and `parts_proposal.json` (proposals only).
8. **finalize** (phase B) — after a human approves the proposals (rename to
   `anchors.json` / `parts.json`), writes the shipped assets.
9. **verify** — `verify_assets.py` acceptance check.

## 4. Credentials and the live gate (why execution stops before generation)

- **Vision LLM**: `LLM_API_KEY` is set; `[llm]` in `/mnt/f/AI-stuff/Sci-Fi_Game/config.toml`
  points at a vision-capable model (`deepseek-v4.1-flash-1017`, `supports_vision`
  borrowed from `gpt-4o`). Vision stages can run.
- **Image model (nano-banana)**: **no** `NanoBanana_API_KEY` / `IMAGE_MODEL_API_KEY`
  is present, and `provider.toml` has `allow_live = false`. Therefore the flow
  can execute **brief + requests + transport validation**, but it will **not and
  must not** submit a paid generation until the owner supplies the key and sets
  `allow_live = true` (or `SPRITE_ALLOW_LIVE=1`). This is a deliberate cost
  guard, not a bug.

So "execute" in this environment means: run the real AI stages that need no
image key (vision briefs + request bundles for all six roles), validate the
upload/quote transport end-to-end against the offline fake gateway
(`_fake_provider.py`), and leave the concrete artifacts in place. The single
blocked step — the live raster generation — is documented with the exact command
to run once the key is supplied.

## 5. Execution phases (what was run)

Phase 0 — Preflight (done): dependencies present (Pillow 13, numpy 2.5, PyYAML);
`python3 ai_sprite_flow.py selfcheck` PASSED (broken sheet FAILs, gold sheets
PASS/WARN).

Phase 1 — Briefs (this run): `brief --refresh-brief` for all six roles with the
vision LLM, grounding each description in the undead style origin + example
sheet.

Phase 2 — Request bundles (this run): `requests` for all six roles -> prompt +
layout + reference bundle per role.

Phase 3 — Transport validation (this run): start `_fake_provider.py`, then
`batch undying/{runner,melee,shield,shooter,heavy,flyer} --dry-run` to exercise
upload (`/v1/files`) + quote (`/api/media/price`) with no spend.

Phase 4 — Live generation (**blocked**): requires the nano-banana key + opt-in.
Command (per role, once unlocked):
```bash
export NanoBanana_API_KEY=<key>
export SPRITE_ALLOW_LIVE=1
python3 ai_sprite_flow.py run undying <role>
```
The `run` command performs generate -> review -> inspect -> handoff -> analyze in
one shot and stops before finalize. Alternatively `batch undying/runner
undying/melee undying/shield undying/shooter undying/heavy undying/flyer --jobs 2`.

Phase 5 — Approve + finalize (after a human reviews the accepted sheet):
```bash
cd refs/incoming/undying/<role> && mv anchors_proposal.json anchors.json \
  && mv parts_proposal.json parts.json
python3 sprite_pipeline.py finalize undying <role>
python3 verify_assets.py
```

## 6. Expected outputs

Per role, in `refs/incoming/undying/<role>/`: `brief.json`, `brief.md`,
`prompt.txt`, `layout.png`, `style_reference.jpg`, `<role>_sheet.*` (example
copy), `reference.png`, `request.json` (this run); then `response.png`,
`attempts/`, `review/` (live run); then `run.yaml` + `phase_a/` proposals, and
finally the shipped assets under `assets/formal/enemies/undying/<role>/` after
finalize.

## 7. Risks / notes

- The sheet must match the grid cell-for-cell; the reviewer's strict grid check
  and the `layout.png` paragraph are the two guards.
- Equipment separation (bare heads/empty hands on body/corpse cells) is enforced
  by `_has_equipment`; runner is exempt as a quadruped.
- `undying` is exempt from mirror symmetry by design (asymmetric silhouettes).
- Live generation spends credits (a few RUB per attempt); keep `--dry-run` as the
  first live call to confirm price and grid alignment.

## 8. Execution record (2026-12-23)

All AI stages that do not require an image-model key were executed for every
role; the transport was proven end-to-end against the offline fake gateway.

Phase 0 — Preflight: OK. Pillow 13 / numpy 2.5 / PyYAML present;
`ai_sprite_flow.py selfcheck` PASSED.

Phase 1 — Briefs (vision LLM `deepseek-v4.1-flash-1017`, style=undead):

| Role    | brief chars |
|---------|-------------|
| runner  | 2480        |
| melee   | 3535        |
| shield  | 2802        |
| shooter | 3183        |
| heavy   | 2820        |
| flyer   | 3245        |

Phase 2 — Request bundles built for all six roles (prompt + layout + reference +
style_reference + example copy + request.json). Style grounding confirmed:
`refs/incoming/undying/<role>/style_reference.jpg` is byte-identical to
`refs/style origins/undead.jpg` (md5 `17435f64…`). Prompts carry the explicit
equipment-separation rule (body/corpse cells bare-headed with empty hands;
helmet/item only in their own cells).

Phase 3 — Transport validation (`batch … --dry-run` against `_fake_provider.py`
on `127.0.0.1:8765`): every pair reached its stage (exit=0). Each role uploaded
3 references and received a quote of **1.0 RUB / per-image**, nothing charged.

Phase 4 — Live generation: **blocked by design** — `provider.toml` has
`allow_live = false` and no nano-banana key is set. This is the only remaining
step; run `python3 ai_sprite_flow.py run undying <role>` (see section 5) once the
owner supplies `NanoBanana_API_KEY` and opts in.

Result: the complete, reviewed-by-construction request set for all six undead
roles is on disk and the pipeline is proven ready to spend credits the moment the
image-model key is provided.

## 9. Live execution, root-cause fix and re-run (2026-12-23, continued)

After the image-model key was supplied and `provider.toml` flipped to
`allow_live = true`, `undying/runner` was generated three times. Every attempt
failed review; the failures were identical:

- **Symptom**: `style_score` ~0.60–0.66, vision counts PASS 8 / WARN 4 / FAIL 1
  / TODO 5, structural FAIL, verdict FAIL on all three attempts.
- **Root cause**: the image model painted the layout guide's **cell borders and
  slot labels** into the sheet. A pixel scan found full-width horizontal rules
  at y = 153/154, 408/409, 450/451, 746/747 spanning the whole 1024 px width.
  Those rules merge every figure into one object, so segmentation binds nothing
  and every required part reads as TODO.
- **Why the prompt allowed it**: `REQUIREMENTS` / `_requirements()` never told
  the model to omit the guide's frames/labels — the layout image was described
  as a position map but nothing forbade copying its furniture.

### Fix

1. `ai_sprite_flow.py` — `REQUIREMENTS` gains an explicit rule: *draw NO cell
   borders, frames, grid lines, dividers, slot labels or text from the layout
   guide; the layout image is only a position map, the sheet itself is figure
   art on a seamless background.* This flows into every prompt via
   `_requirements()`.
2. `ai_sprite_flow.py` — new `_guide_frame_rows(sheet)` detector (rows that are
   near-full-width rules in the non-background mask) plus a structural FAIL note
   `"guide frames copied"` in `cmd_review` when ≥ 3 such rules exist. Real gold
   sheets return none; the failed attempts return 8. The note names the defect
   and tells the model exactly what to draw instead, so the retry correction
   targets it.
3. `test_ai_sprite_flow.py` — `GuideFrameRuleCase`: the requirements forbid
   guide frames; a gold sheet has no frame rules; the failed attempt is
   detected.

### Re-run

- `runner` was at the attempt cap (3/3) → reset to a fresh round and regenerate.
- The other five roles (melee, shield, shooter, heavy, flyer) were at attempt
  1/3 with no response yet → generated fresh with the corrected prompt.
- Each role runs the normal loop: generate → structural+vision review → on
  non-PASS fold the correction note back and retry up to cap 3.
