# AI sprite-sheet generation flow (contract summary)

Reference-grounded sprite sheets for the enemy races are produced by a hybrid
flow. An **image** model (nano banana) paints a *candidate sheet* from three
references; a **vision LLM** looks at the result and judges style fit and
part presence; a deterministic reviewer re-runs the real pipeline's own
segmentation and binding to confirm the sheet is structurally usable. The
accepted sheet then goes through `sprite_pipeline.py` unchanged.

Full narrative and configuration: `IMAGE_MODEL_FLOW.md`. This file is the
short contract: inputs, request bundle, outputs and gates.

## Contract

```
(race, role)
  -> brief      : vision LLM writes a text description from style origin + example sheet
  -> requests   : pack style origin + example sheet + brief + grid layout  -> request bundle
  -> generate   : nano banana returns ONE image per attempt (response.png)
  -> review     : structural (sprite_pipeline) + style fingerprint + vision LLM
  -> inspect    : pre-asset gate - style match + every required part actually present
  -> handoff    : copy flat to refs/<race>/<sheet>, emit run.yaml if missing
  -> assets     : sprite_pipeline.py analyze -> (human approves) -> finalize -> verify_assets.py
```

`run <race> <role>` drives this end-to-end and **stops before `finalize`**:
phase A writes *proposal* files that a human approves.

Two rules are enforced in code, not just described:

- **The reviewer must be able to see.** The flow is image-in / image-out, so
  every vision stage runs a capability probe (`_require_vision`) and stops hard
  with an actionable message if the LLM cannot read images. The only bypass is
  the explicit `--no-vision` opt-out (programmatic checks only).
- **The image model is never trusted to approve its own work.** nano banana is
  blind to its own output; the verdict comes from the reviewer, and the retry
  loop re-prompts the *prompt*, not the pixels.

## Inputs

| input | values |
|---|---|
| race | `rebels`, `hive`, `mech`, `xenos`, `undying` |
| role | `runner`, `shooter`, `heavy`, `melee`, `shield`, `flyer` |

`RACE_STYLE` maps a race to its style origin under `refs/style origins/`;
`RACE_DIR` / `contracts/asset_alias.json` map the spec race to its asset
directory (e.g. `hive` -> `swarm`). A race with no style origin is a loud
stop, never a guess.

## Actors

| actor | responsibility |
|---|---|
| **brief** | vision LLM writes the per-part text description (`brief.md`) |
| **builder** | compiles the request bundle for one (race, role) |
| **generator** | nano banana: returns the candidate sheet, no self-judgement |
| **reviewer** | structural + style fingerprint + vision LLM (style and presence) |
| **inspector** | pre-asset gate: style match and required parts present |
| **handoff** | copies an accepted sheet into `refs/` and prints the next command |

## Reference bundle (what the image model sees)

References are embedded as **images**, not described in words:

- the style example: `refs/style origins/<race>.jpg`
- an example sheet in a role with similar body proportions (from `refs/`)
- the band-grid guide (`layout.png`) over the target canvas
- a text prompt encoding the layout contract cell-by-cell (`prompt.txt`),
  authored from the LLM brief, plus `request.json` with the machine-readable
  target.

`reference.png` is the composite of style origin + example sheet. It is kept in
the bundle as a **local preview only** and is not uploaded by default; set
`include_composite = true` in `provider.toml` to send it as well. The three
uploaded refs are style origin, example sheet and `layout.png`; their uploaded
file ids are cached per bundle by content hash (`.cache/gateway_files.json`), and
the images are only rewritten when the reference/contract hash changes
(`.cache/bundle.json`).

## Directory layout

```
refs/incoming/<race>/<role>/
    brief.md / brief.json       vision-LLM text description of the sheet
    prompt.txt                  final text prompt (brief + layout contract)
    request.json                machine-readable manifest (target, layout, refs, requirements)
    layout.png                  band grid guide over the target canvas
    reference.png               style origin + example sheet composite
    style_reference.jpg         copy of the matching style origin
    <example_sheet>.jpg|png     copy of an existing sheet in a similar role
    response.png                [written by the generator] latest candidate sheet
    attempts/attempt_NN.png     every attempt, quarantined
    attempt.json                attempt counter, cap and history (+ per-stage timings)
    run_timing.json             run-level stage timings (from `run`)
    .cache/brief.json           brief cache keyed by the input contract
    .cache/bundle.json          reference-image cache keyed by input contract
    .cache/gateway_files.json   uploaded file ids by content hash
    .cache/vision/<hash>.json   vision read shared by review and inspect
    .cache/structural/<hash>.json  structural pass shared by review and inspect
    review/
        report.csv              the structural + style + vision review log
        results.json            machine-readable verdict + metrics + suggestions + timings
        vision.json             raw vision-LLM read (style_match, is_grid, presence)
        roughness.png           distance-from-background map (what segment sees)
    inspect/inspect.json        pre-asset gate result + timings
refs/<race>/<sheet>             the pipeline's flat source dir (analyze looks here)
refs/<race>/<role>/run.yaml     the layout contract (bootstrapped if missing)
```

Project-level caches: `.cache/fingerprints/<hash>.json`,
`.cache/vision_probe/<hash>.json` (24h TTL) and `.cache/gateway_caps.json`
(24h TTL). Set `SPRITE_NO_CACHE=1` to bypass all of them.

## Request format

`request.json` (shape; per-role slots come from `run.yaml`):

```jsonc
{
  "race": "xenos",
  "role": "shooter",
  "style_reference": "<abs path to refs/style origins/alien.jpg>",
  "style_name": "alien",
  "example_sheet": "<abs path to an existing sheet or null>",
  "target_size": [1024, 1024],
  "layout": {
    "rows": [{"y": [0.0, 0.25], "slots": [{"id": "run_1", "class": "body"}, ...]}, ...],
    "canvas": {"body": [48, 64], "dead": [64, 48], "bottom_body": ..., "margin": ...},
    "frames": ["run_1", "run_2", "idle", "attack", "crouch", "dead"],
    "equipment": "helmet+item",
    "combos": [[1, 1], [2, 2]]
  },
  "requirements": [ ... ],   // background + separation + pose contract, from _requirements(run)
  "brief": "<the LLM text brief, or null>"
}
```

The background requirement leads and is measured per style origin: a flat
neutral grey (about #50504f for the dark races), clearly *lighter* than the
near-black ink, not a near-black field. The prompt spells out each band with its
exact cells so the sheet can be produced without re-deriving the contract.

## Gates

**Review (`review`, also run inside `generate`).** Imports `sprite_pipeline`
and reuses `segment_sheet`, `merge_near`, `bind`, `strip_shadow`,
`downscale_parts`, `build_role_palette`. Scores:

- *Structural (sprite-sheet fit):* every segmented object must be explainable by
  the run layout; a band with `len(objects) != len(slots)` is a WARN; a frame in
  `run.yaml` that does not resolve to a body part is a TODO; objects larger than
  the target canvas or touching band neighbours are FAIL. The result is cached
  by sheet content + run contract (`.cache/structural/<hash>.json`).
- *Style fit (fingerprint):* the candidate's dominant 16-level palette, mean
  luminance, mean saturation and dark share compared to the race's style
  origin, using the same metrics `refs/style_analysis.md` reports. Fingerprints
  are cached by file content.
- *Vision (the flow's eyes):* the vision LLM receives the real rasters
  (candidate + style origin + layout, and the brief) downscaled to
  `max_side=1024` and kept as lossless PNG by default, tries the compact prompt first
  (2048-token budget, then 4096) before the full prompt, and is bounded by a
  wall-clock deadline (150s). It returns a visual verdict, style match, grid check,
  per-part presence and fixes. A decisive structural FAIL skips the vision call
  (pass `--vision-on-fail` to force it). The vision read is cached by sheet +
  style + layout + brief + contract + model + image settings
  (`.cache/vision/<hash>.json`) and reused by `inspect`.
- *Presence gate:* a part the run requires that the vision model reports
  missing **and** the pixel binder could not find is a hard FAIL. If the binder
  *did* segment the slot, the vision read only downgrades to WARN (a false
  negative is not a rejection). Unknown slots are WARN; `absent_by_design`
  frames are allowed.

Output: `review/results.json` with `verdict` of `PASS`, `WARN` or `FAIL`, the
`counts`, `style_score`, the `vision` read, a `suggestions` list, plus `timing`,
`tokens` and `llm_calls`.

**Inspect (`inspect`).** The pre-asset gate: style match plus every required
part actually present. Reuses the cached vision read and structural pass from
`review` for the same raster, so a second LLM call is not made. On a vision
timeout at the deadline it degrades loudly to style + structural. Writes
`inspect/inspect.json` (with `timing`, `tokens`, `llm_calls`, `structural_cached`).

**Handoff (`handoff`).** On PASS, copies the sheet **flat** to
`refs/<race>/<sheet>` (the classic pipeline's `resolve_sheet` only searches the
flat dir), and emits `run.yaml` from the bundle layout if none exists. Prints:

```
python3 sprite_pipeline.py analyze <sheet> <race> <role>
python3 sprite_pipeline.py finalize <race> <role>
python3 verify_assets.py
```

`finalize` is gated on the human-approved `anchors.json` / `parts.json`
produced by `analyze`; the AI flow never edits those files.

## Retry loop

The generator cannot see its output, so the flow iterates the prompt:

- FAIL -> re-prompt with the concrete failure notes (missing frame, band
  composition, missing required part, vision problems and fixes).
- WARN style -> re-prompt with measured deltas ("too saturated", "too many
  colours", ...).
- PASS -> hand off, analyze, finalize, verify. Never finalize from a FAIL.
- Hard cap (default 3) recorded in `attempt.json`; every attempt kept under
  `attempts/`; `--reset` starts a fresh round after a human review. A rejected
  candidate is quarantined there and the pipeline never sees it.

## Commands

```bash
python3 ai_sprite_flow.py brief     <race> <role> [--no-llm] [--refresh-brief]  # LLM text brief (or fallback)
python3 ai_sprite_flow.py requests  <race> <role> [--note] # build request bundle
python3 ai_sprite_flow.py generate  <race> <role> [...]    # submit, poll, review, re-prompt
python3 ai_sprite_flow.py review    <race> <role> [sheet] [--no-vision] [--vision-on-fail]  # score a candidate sheet
python3 ai_sprite_flow.py inspect   <race> <role> [sheet]  # pre-asset gate
python3 ai_sprite_flow.py handoff   <race> <role> <sheet>  # copy flat + emit run.yaml
python3 ai_sprite_flow.py run       <race> <role>          # end-to-end (stops before finalize)
python3 ai_sprite_flow.py batch     <race>/<role> [...] [--jobs N] [--no-vision] [--dry-run]  # several roles
```

Live submission is locked by default (`allow_live = false`): a key present in
the environment never spends credits by accident. See `IMAGE_MODEL_FLOW.md` for
gateway and LLM configuration, cache paths and the vision defaults (1024 px
lossless PNG, compact-first ladder, 150s deadline, 1K output, backoff polling).

## Performance work

Pipeline acceleration (caching, vision gating, polling, batching) is tracked in
`IMAGE_MODEL_FLOW.md` section 10 by an explicit ledger. A change that touches
any listed item updates its row (`todo` / `wip` / `done` / `dropped`) in the
same change, and a change that alters a default in this document (target
resolution, poll interval, cache path, config key) updates this file too.
