# Image-Model-Driven Sprite Generation Flow

Status: **implemented; validated against a fake provider only**. The retry loop
is exercised end-to-end against a fake provider (programmatic review + vision
review + re-prompt + attempt cap). The transport to the nano-banana gateway is
written and reviewed, but **no live round-trip has been run yet** — the owner's
key has not been supplied, so this pipeline is still pre-live. Live submissions
are **locked by default** (`allow_live = false`), so a key merely present in the
environment never charges credits by accident; the flow runs bundle-only until
the owner explicitly opts in.

This document describes the pipeline that turns a **(race, role)** pair into a
formal enemy sprite sheet with an *image* model (**nano banana**, default id
`nano-banana-2.1` via the PlusVibeAPI gateway), then hands the accepted sheet to the existing
two-phase asset pipeline (`sprite_pipeline.py analyze` -> `finalize` ->
`verify_assets.py`).

The code lives in `ai_sprite_flow.py` (the superstructure) and reuses
`sprite_pipeline.py` (the consumer). Everything here is documented against the
current code, not a plan.

## 0. The pipeline in one paragraph

The contract is deliberately narrow:

```
(race, role)
  -> brief      : an LLM writes a text description from the style origin + example sheet
  -> requests   : pack three references (style origin, example sheet, text brief) + a grid layout
  -> generate   : nano banana returns ONE image (the candidate sprite sheet)
  -> inspect    : an LLM *looks at* that image - style match + every required part present
  -> assets     : the accepted sheet runs through sprite_pipeline.py (analyze -> finalize -> verify)
```

Two hard rules follow from this contract and are enforced in code, not just
described:

- **The reviewer must be able to see.** The whole flow is image-in / image-out.
  A text-only (blind) LLM cannot judge style or detect a missing part, so every
  stage that relies on vision runs a capability probe (`_require_vision`) and
  **stops hard** with an actionable message if the configured model cannot read
  images. The only bypass is the explicit `--no-vision` opt-out (programmatic
  checks only). See section 4.
- **The image model is never trusted to approve its own work.** nano banana is
  blind to its own output; the verdict comes from the reviewer, and the
  `generate` loop iterates the *prompt*, not the pixels.

---

## 1. What goes in, what comes out

**Input:** a race and a role.

| input | values |
|---|---|
| race | `rebels`, `hive`, `mech`, `xenos`, `undying` |
| role | `runner`, `melee`, `shooter`, `flyer`, `shield`, `heavy` |

**Output:** `assets/formal/enemies/<race-dir>/<role>/` — the same directory the
classic sheet pipeline already produces (parts, variants, palette, previews,
report). The image model only changes *how the sheet is obtained*; the review
and asset stages are reused unchanged.

### Race -> style origin

Each race maps to one style-origin image under `refs/style origins/` (the
enemy-style examples you can see as pictures):

| race (spec id) | style origin | reads as |
|---|---|---|
| `rebels` | `rebel.jpg` | olive/khaki armoured soldier, red accents |
| `hive` | `hive.jpg` | olive beetle/crustacean, yellow-green glow |
| `mech` | `robot.jpg` | grey steel mech, cyan visor |
| `xenos` | `alien.jpg` | teal/cyan tentacled, purple accents |
| `undying` | `undead.jpg` | grey/green rotten skeleton, moss accents |

The mapping is `RACE_STYLE` in `ai_sprite_flow.py`; `RACE_DIR` (mirrored by
`contracts/asset_alias.json`) maps the spec race to its asset directory (e.g.
`hive` -> `swarm`). A race with no style origin is a loud stop, never a guess.

---

## 2. End-to-end flow

```
              ┌────── vision gate (preflight) ───┐
(race, role) ─┤ probe: can the LLM read images?├─ STOP hard if blind
              │ (process + disk cache, 24h TTL)  │  (opt out: --no-vision)
              └──────────────────────────────────┘
                            │
              ┌───────────── brief ─────────────┐
(race, role) ─┤ LLM writes a text description    ├─ brief.md / brief.json
              │ (sees style origin + sheet)      │
              │ (cached by input contract hash)  │
              └──────────────────────────────────┘
                            │
              ┌──────────── requests ────────────┐
              │ style origin + example sheet     ├─ prompt.txt
              │ + brief + grid layout            ├─ layout.png
              │ + reference.png (preview only,   ├─ reference.png
              │   not uploaded by default)       ├─ request.json
              └──────────────────────────────────┘
                            │
              ┌──────────── generate ────────────┐
              │ upload refs (parallel, cached)   ├─ response.png
              │ → quote → submit → poll (backoff)├─ attempts/attempt_NN.png
              │ → review → re-prompt (3)         ├─ attempt.json
              └──────────────────────────────────┘
                            │
              ┌──────────── review ──────────────┐
              │ structural (cached) + style +    ├─ review/report.csv
              │ vision LLM (cached, compact-first)│   review/results.json
              │ (vision judges style + presence) │    review/vision.json
              └──────────────────────────────────┘    review/roughness.png
                            │
              ┌──────────── inspect ─────────────┐
              │ pre-asset gate: style + every    ├─ inspect/inspect.json
              │ required part actually present   │
              └──────────────────────────────────┘
                            │
              ┌──────────── handoff ─────────────┐
              │ copy flat to refs/<race>/<sheet> ├─ refs/<race>/<sheet>
              │ emit run.yaml if missing         ├─ refs/<race>/<role>/run.yaml
              └──────────────────────────────────┘
                            │
      ┌─────────────────────┴──────────────────────┐
      │ sprite_pipeline.py analyze <sheet> race role│─ work/<race>/<role>/phase_a/
      │ (phase A: segment → parts → anchors proposal)│
      └─────────────────────────────────────────────┘
                            │  human approves proposal -> anchors.json / parts.json
      ┌─────────────────────────────────────────────┐
      │ sprite_pipeline.py finalize race role        │─ assets/formal/enemies/<race>/<role>/
      │ verify_assets.py                             │─ PASS / FAIL
      └─────────────────────────────────────────────┘
```

`run <race> <role>` drives the vision gate -> brief -> requests -> generate ->
inspect -> handoff -> analyze in one command and **stops before finalize**
(phase A writes *proposal* files that a human must approve). It needs a working
vision LLM (`LLM_API_KEY` + a sighted model) because the brief and the inspect
gate both look at pixels. If no *image-model* endpoint is configured, `run` still
prepares the brief + request bundle and stops cleanly — so the whole flow can be
exercised before the nano-banana key exists.

---

## 3. Stage-by-stage (what each command does)

All commands: `python3 ai_sprite_flow.py <cmd> <race> <role> [...]`.

### `brief` — the LLM-authored text reference

Writes `refs/incoming/<race>/<role>/brief.md` (and `brief.json`). With an LLM
key (`LLM_API_KEY`), a vision-capable model is given the **style origin** and
the **example sheet** and writes a concrete per-part art brief: race visual
language (silhouette, palette, materials, mood), how the figure reads side-on at
the body/corpse canvas sizes, and one line per part. Because the brief is
authored by looking at the two reference images, `brief` runs the same vision
capability gate: with `run`/`brief` (no `--no-llm`) it **stops hard** if the
model cannot see. The deterministic `_brief_fallback` (built from the run
contract and the measured style profile) is used only on an explicit opt-out —
`brief --no-llm`, or `run --no-vision` — and as a safety net if an LLM call
errors after the gate has passed, so the text stage never silently degrades.

The brief is the **third reference input** to the image model, alongside the two
images. The brief is cached by its input contract (`style_name`, style/example
file hashes, the run layout contract and the vision model) in
`refs/incoming/<race>/<role>/.cache/brief.json`; a matching cache key and an
existing `brief.md` are reused without calling the LLM. Pass `--refresh-brief`
to force a new one.

### `requests` — the request bundle

Builds everything nano banana needs, in `refs/incoming/<race>/<role>/`:

- `prompt.txt` — `build_prompt`: style lock ("match the enclosed style origin;
  do NOT copy the example sheet's art"), grid lock ("copy the enclosed example
  sheet's cell layout and background treatment"), the exact band/slot grid, the
  body/dead canvas sizes, equipment, the role's `anchor_rule`, the base
  `REQUIREMENTS`, and the folded-in brief. For any role that carries an `item`
  or `helmet` cell, `_requirements(run)` also appends the **equipment
  separation rule**: body and corpse cells are bare-headed with empty hands and
  must NOT have a weapon or helmet painted into them — those live only in their
  own item/helmet cells and are composited on later. This stops the model
  baking the carbine/blade into the walk and attack frames. An optional
  correction note (from a failed attempt) is appended as "Correction from the
  previous attempt".
- `layout.png` — `build_layout_png`: a 1024x1024 picture of the exact grid the
  model must paint (bands top-to-bottom, stacked equipment sub-rows drawn as
  two sub-rows so the picture matches the sheet).
- `reference.png` — `build_reference_png`: example sheet + style origin side by
  side, labelled. It is a **local preview only** and is not uploaded by
  default: both parts are already uploaded separately. Set
  `include_composite = true` in `provider.toml` to send it as well.
- `style_reference.jpg` — a copy of the race's style origin.
- the example sheet copy (e.g. `shooter_sheet.jpg`).
- `request.json` — the same contract as structured data (rows, canvas, frames,
  equipment, combos, requirements, brief) so the reviewer compares the raster
  against **exactly what was requested**.

The image inputs (`style_reference.jpg`, the example sheet copy, `layout.png`,
`reference.png`) are only regenerated when the style file, example file or run
contract hash changes (`.cache/bundle.json`); a retry that only changes the
correction note rewrites `prompt.txt` and `request.json` and leaves the images
and their uploaded file ids untouched.

The example sheet is `pick_example`: `refs/<race>/<role>_sheet.*` if the race
already has one, else the rebels gold sheet for that role.

### `generate` — upload, quote, submit, poll, review, re-prompt

`cmd_generate` reads the gateway settings (`provider.toml` / `provider.json` /
env), then drives the `nb_gateway.py` job flow for each attempt:

1. **Upload** the bundle's references once via `POST /v1/files` — the style
   origin, the example sheet, and `layout.png` — collecting their
   `file-pv-...` ids. `reference.png` (the composite) is not uploaded unless
   `include_composite = true`. The unique references are uploaded in parallel
   (`upload_workers`, default 3); uploaded ids are cached by content hash in
   `refs/incoming/<race>/<role>/.cache/gateway_files.json`, so a retry that only
   changes the prompt reuses them without another network upload.
2. **Quote** via `POST /api/media/price` (free): same body as generate, returns
   `priceRub` / `chargeBasis` / `quoteId`. `--dry-run` stops here: refs are
   uploaded and the price printed, but nothing is submitted or charged.
3. **Submit** via `POST /api/media/generate` (202 + `jobId`), **poll**
   `GET /api/media/jobs/{jobId}` with backoff (`0.5s -> 1s -> 2s`, then
   `poll_interval`, default 4s) until success/fail or `poll_timeout`, then
   **download** the result raster to `response.png`.
4. Each attempt is copied to `attempts/attempt_NN.png`.

Before submitting, `generate` checks the gateway's advertised options once per
`(base_url, model)` via `GET /v1/model-capabilities/<model>` (cached in
`.cache/gateway_caps.json` for a day). A missing endpoint is treated as
"unknown" and no optional batch fields are used.

After each successful download it runs `review`. On `PASS` it stops. On
`WARN`/`FAIL` it feeds the concrete failure notes back through
`cmd_requests --note` (a rebuilt `prompt.txt` with a correction paragraph) and
regenerates — capped at `attempt.json`'s `cap` (default **3**) before a human is
asked. `attempt.json` records `{attempt, cap, history[]}`. `--reset` clears the
counter and rebuilds a clean bundle; `--cap N` overrides the cap; `--no-review`
just submits and saves; `--no-vision` is the explicit opt-out that runs the
programmatic checks only and bypasses the vision gate.

Before spending any credits, `generate` (when reviewing with vision) runs the
vision-capability gate, so a blind reviewer stops the run **before** a job is
submitted, not after.

The model is **blind** — it cannot judge its own output — so it is never trusted
to approve anything. The `generate` loop iterates the *prompt*, not the pixels.

### `review` — structural + style + vision

`cmd_review` writes `refs/incoming/<race>/<role>/review/` (report.csv,
results.json, vision.json, roughness.png) and prints a verdict. Three layers:

1. **Structural** (`structural_review`, reuses the pipeline stages):
   segmentation finds objects; every expected frame binds a body part; shadow
   kill / merge / block-majority downscale don't error; absent-by-design frames
   don't count as missing. No bindable frame -> **FAIL**. The pass and its bound
   slot ids are cached by sheet content + full run contract under
   `.cache/structural/<hash>.json`, so a second command on the same raster
   reuses the binder.
2. **Style** (`style_score` vs the measured `STYLE_PROFILE` + palette): mean
   luminance / saturation / dark-share vs the style origin, plus palette
   similarity. Score >= `TOL["style_min"]` (0.40) passes; below is a WARN unless
   there is also a structural TODO.
3. **Vision** (`vision_review`): a vision LLM is handed the **real rasters** —
   the candidate sheet, the style origin, and the layout grid (never an ASCII
   dump) — plus the brief. It returns `verdict`, `style_match`, `is_grid`, a
   per-slot `slots` presence map, and `problems`/`fix`. It has a ladder
   (compact prompt with a 2048-token budget -> compact prompt with a 4096-token
   budget -> full prompt) so a reasoning model can always reach its JSON; the
   whole pass is bounded by a
   wall-clock `deadline` (150s) and a timed-out pass falls back to the
   programmatic verdict. The vision result is cached by sheet, style, layout,
   brief, layout contract, model and image settings under
   `refs/incoming/<race>/<role>/.cache/vision/<hash>.json`; `inspect` and a
   rerun on the same sheet reuse it instead of paying for another LLM call.
   A decisive structural FAIL skips the vision call entirely (it could only
   downgrade the verdict); pass `--vision-on-fail` to get a visual explanation
   anyway.

The reviewer image payload is downscaled to `max_side=1024` and kept as
lossless PNG by default (`VISION_MAX_SIDE` / `VISION_IMAGE_QUALITY`). The
2026-12-18 A/B (section 10) showed a ~91% payload drop for 768/JPEG q85 but a
mixed/negative accuracy signal (layout-mismatch and helmet-vs-bare-head
findings appear only in the downscaled arm; melee `style_match` 0.72 -> 0.55),
so the downscaled default was reverted and the A/B is not repeated.

**Presence gate** (`_presence_gate`): the vision per-slot map is compared to the
run contract. Presence is a *pixel* fact, so the structural binder is the
arbiter: a slot the binder segmented and downscaled counts as present no matter
what the model says. A required slot the model reports as absent **and** the
binder also could not find is a **FAIL** (the sheet really is missing a required
part). A slot the model calls absent but the binder demonstrably bound is a soft
**WARN**, not a rejection — a vision model that is blind to a particular input
must not false-positive a hard FAIL. Slots the contract marks `absent_by_design`
are never counted. Within the programmatic layer a vision verdict can only
**downgrade** it (`_combine_verdict`), never upgrade it.

Final verdict: `FAIL` (any structural FAIL, or a required part absent from both
reads) / `WARN` (usable but flawed; includes a model-reported part the binder
found) / `PASS` (shippable). The FAIL/WARN notes are exactly what `generate`
feeds back into the re-prompt.

### `inspect` — pre-asset gate

`cmd_inspect` is the human-facing read of the same vision pass: it prints the
style score, the vision verdict, and a per-part present/MISSING/absent-by-design
table, then a `gate` of PASS / WARN / FAIL. `run` calls it between `generate`
and `handoff` so a sheet never reaches the asset pipeline with a missing part.
Returns exit 0 only on PASS. Both the vision read and the structural binder are
taken from the disk caches described under `review`, so inspecting an accepted
sheet does not pay for a second LLM call or a second segmentation pass. If the
vision pass times out at the deadline, the gate degrades loudly to style +
structural and writes `gate` with a note; it does not hang the run.

### `handoff` — become a consumable sheet

`cmd_handoff` copies the accepted sheet **flat** to `refs/<race>/<sheet>` using
the run's exact sheet name (e.g. `shooter_sheet.jpg`), because the classic
pipeline's `resolve_sheet` only searches the flat `refs/<race>/` dir — never the
nested `refs/<race>/<role>/`. One extension only, no `.jpg.png` double suffix.
If no `run.yaml` exists yet, it emits one (`_emit_run_yaml`) from the bundle
layout, so `analyze` can consume the sheet immediately.

### `analyze` / `finalize` / `verify_assets` — the asset pipeline (unchanged)

`sprite_pipeline.py analyze <sheet> <race> <role>` runs phase A (segment ->
strip shadow -> block-majority downscale -> 5-colour palette -> parts ->
anchors/parts **proposal**) and stops. A human reviews and renames
`anchors_proposal.json` / `parts_proposal.json` to `anchors.json` /
`parts.json`. `sprite_pipeline.py finalize <race> <role>` runs phase B
(finalise parts -> assemble every frame x combo -> write
`assets/formal/enemies/<race-dir>/<role>/`). `verify_assets.py` is the
independent acceptance check.

---

## 4. Bootstrap: a new race/role needs no hand-written run.yaml

A brand-new (race, role) has no `refs/<race>/<role>/run.yaml`. The layout is
**role-shaped**, not race-shaped, so `sprite_pipeline.load_run` bootstraps it by
copying the checked-in `refs/rebels/<role>/run.yaml` template and patching only
`race` (roles are fixed at the game level; set in
`sprite_pipeline.BOOTSTRAPPABLE_ROLES`). A role with no template stays a loud
stop — the flow never guesses a layout.

The template carries, per role: `canvas` (body/dead/variant + margin), `rows`,
`frames`, `combos` (armed roles only), `anchor_rule` (the pose contract, kept
verbatim), `absent_by_design` (frames the role legitimately lacks), and the
per-role `item_kind`/`item_labels`/`item_role`/`orientation`.

---

## 5. Configuration

### Image model (nano banana via the PlusVibeAPI gateway)

The transport lives in `nb_gateway.py`; `ai_sprite_flow.py` reads the settings
through `_gateway_cfg` from `provider.toml` (flat `key = value`) or
`provider.json` in the project root, or from env:

| key | meaning | default | env fallback |
|---|---|---|---|
| `base_url` | gateway base URL | `https://plusvibeapi.ru` | `IMAGE_MODEL_URL` |
| `model` | model id | `nano-banana-2.1` | `IMAGE_MODEL` |
| `api_key` | bearer token (**the key you will supply**) | — | `NanoBanana_API_KEY`, `IMAGE_MODEL_API_KEY` |
| `timeout` | per-request timeout (s) | `180` | — |
| `poll_interval` | maximum job poll interval (s) after backoff | `4.0` | — |
| `poll_timeout` | job poll ceiling (s) | `360.0` | — |
| `resolution` | requested output resolution | `1K` | `IMAGE_MODEL_RESOLUTION` |
| `include_composite` | also upload `reference.png` | off | — |
| `upload_workers` | parallel reference uploads (capped by ref count) | `3` | — |
| `dry_run` | quote-only, never submit/charge | off | `SPRITE_DRY_RUN=1` |
| `allow_live` | **opt-in to spend credits** — live submit needs this | off | `SPRITE_ALLOW_LIVE=1` |

Polling `GET /api/media/jobs/{jobId}` uses a backoff ladder
`0.5s -> 1s -> 2s`, then repeats `poll_interval` (4s) until `poll_timeout`.
Uploaded reference ids are cached per bundle in `.cache/gateway_files.json`
(content-hash keyed), and the gateway option probe is cached in
`.cache/gateway_caps.json` for a day.

> **Live submissions are locked by default.** A key merely being present in the
> environment (e.g. an exported `NanoBanana_API_KEY`) is **not** enough to
> submit: `generate`/`run` refuse and stop at the request bundle until you
> opt in with `allow_live = true` (or `SPRITE_ALLOW_LIVE=1`). This prevents an
> accidental charge while the flow is being reviewed without the key.

Example `provider.toml` (do **not** commit the real key):

```toml
base_url = "https://plusvibeapi.ru"
model = "nano-banana-2.1"
api_key = "REPLACE_ME"
timeout = 180
```

The gateway is a job API, not a single POST:

```
POST /v1/files               multipart file            -> {"id": "file-pv-..."}
POST /api/media/price        prompt + input_file_ids    -> {priceRub, chargeBasis, quoteId}  (free)
POST /api/media/generate     same body (+ quote_id)     -> 202 {jobId, status:"processing"}
GET  /api/media/jobs/{id}    poll                       -> success + result url | fail
GET  <result url>            download raster            -> response.png
```

**Config precedence: env over file.** `IMAGE_MODEL_URL` / `IMAGE_MODEL` /
`IMAGE_MODEL_API_KEY` override the `base_url` / `model` / `api_key` read from
`provider.toml`. This is what lets a run be redirected at the local fake server
(`IMAGE_MODEL_URL=http://127.0.0.1:8765 IMAGE_MODEL_API_KEY=fake
SPRITE_ALLOW_LIVE=1`) without editing `provider.toml`, and it is also the safe
way to point a single run at a staging gateway. The provider file supplies the
defaults; an unset env var falls through to it.

Each reference image is uploaded once (`/v1/files`) and referenced by
`input_file_ids`; `quote()` is free and is what `--dry-run` exercises. Without
an `api_key`, `generate`/`run` stop cleanly with a message and leave the
request bundle ready. **With** a key present, a live submit is still locked
until `allow_live` is set (see the note above), so the key alone never spends
credits — this is the current state while the flow is reviewed.

### LLM (brief author + vision reviewer)

Read by `_llm_cfg` from `config.toml` `[llm]` (project root or its parent) or
env:

| config `[llm]` | env | meaning | default |
|---|---|---|---|
| `model` | `VISION_MODEL` | vision model id | `deepseek-v4.1-flash-1017` |
| `base_url` | `VISION_BASE_URL` | OpenAI-compatible base URL | `https://plusvibeapi.ru/v1` |
| `max_output_tokens` | `VISION_TOKEN_CEILING` | provider ceiling | `32768` |
| `timeout` | — | request timeout (s) | `300` |
| `vision_deadline` | `VISION_DEADLINE` | wall-clock ceiling for one vision pass (s) | `150` |
| — | `VISION_MAX_TOKENS` | per-call output budget (env only) | `12288` |
| — | `VISION_MAX_SIDE` | reviewer image downscale, px (env only) | `1024` |
| `image_quality` | `VISION_IMAGE_QUALITY` | reviewer JPEG quality (`0` = lossless PNG) | `0` |
| `fast_model` | `VISION_FAST_MODEL` | optional fast vision model (empty = use `model`) | `""` |
| `reasoning_effort` | `VISION_REASONING_EFFORT` | reasoning control where supported (`none` default) | `none` |
| — | `LLM_API_KEY` | bearer token (**required** for every vision stage) | — |

The vision LLM is a **hard requirement** of the flow, not an optional extra.
`LLM_API_KEY` must be set and the configured model must actually be able to read
images: on the first vision stage the flow renders a random 4-character probe
image and asks the model to read it back (`_vision_probe`). A missing key or a
model that cannot read the probe **stops the flow immediately** with a message
telling you to set `LLM_API_KEY` / point `[llm]` at a vision model, or to opt out
with `--no-vision`. A successful probe is cached per `(base_url, model)` in
`.cache/vision_probe/<hash>.json` for 24h, so a multi-stage `run` pays for it
once and later CLI runs reuse it. The live config here points `[llm]` at an
OpenAI-compatible gateway.

**Caches** (all opt out with `SPRITE_NO_CACHE=1`):
- `.cache/fingerprints/<hash>.json` — style/sheet fingerprints;
- `.cache/vision_probe/<hash>.json` — visibility probe, 24h TTL;
- `.cache/gateway_caps.json` — gateway capability probe, 24h TTL;
- `refs/incoming/<race>/<role>/.cache/brief.json` — brief by input contract;
- `refs/incoming/<race>/<role>/.cache/bundle.json` — reference bundle by input
  contract;
- `refs/incoming/<race>/<role>/.cache/gateway_files.json` — uploaded file ids by
  content hash;
- `refs/incoming/<race>/<role>/.cache/vision/<hash>.json` — vision read by sheet
  + contract + model + image settings;
- `refs/incoming/<race>/<role>/.cache/structural/<hash>.json` — structural
  review by sheet + run contract.

**Run-level timings.** `run` writes `refs/incoming/<race>/<role>/run_timing.json`
(`brief`, `requests`, `generate`, `inspect`, `handoff_analyze`, `total`); each
`review/results.json` and `inspect/inspect.json` carries `timing`, `tokens` and
`llm_calls`; each attempt history row in `attempt.json` carries gateway stage
timings (`upload`, `quote`, `submit`, `poll`, `download`), `uploads`
(network/cached counts), review `timing`/`tokens`/`llm_calls` and `wall_s`.

---

## 6. Iteration rules (blind model)

The model cannot see its output, so the flow iterates the prompt:

- **FAIL** -> re-prompt with the concrete failure notes (missing frame "X", band
  composition "n objects for m slots", missing required part, etc.).
- **WARN style** -> re-prompt with the measured deltas from `_suggestions`
  ("too saturated — mute toward the style origin", "too many colours — ask for
  posterised flat tones", ...).
- **PASS** -> hand off, analyze, finalize, verify. Never finalize from a FAIL.
- **Hard cap** (default 3) in `attempt.json`; every attempt kept under
  `attempts/`; `--reset` starts a fresh round after a human review.

---

## 7. Command reference

```bash
python3 ai_sprite_flow.py brief     <race> <role> [--no-llm] [--refresh-brief]   # LLM text brief (or fallback)
python3 ai_sprite_flow.py requests  <race> <role> [--note]   # build request bundle
python3 ai_sprite_flow.py generate  <race> <role> [--no-review] [--no-vision] [--reset] [--cap N] [--dry-run] [--vision-on-fail]
#  ^ live submit is LOCKED until allow_live=1 / SPRITE_ALLOW_LIVE=1 (spends credits)
python3 ai_sprite_flow.py review    <race> <role> [sheet] [--no-vision] [--vision-on-fail]
python3 ai_sprite_flow.py inspect   <race> <role> [sheet]    # pre-asset gate
python3 ai_sprite_flow.py handoff   <race> <role> <sheet>    # copy flat + emit run.yaml
python3 ai_sprite_flow.py run       <race> <role> [--no-vision] [--cap N] [--dry-run]   # end-to-end
python3 ai_sprite_flow.py batch     <race>/<role> [...] [--jobs N] [--no-vision] [--dry-run] [--cap N] [--stop-on-fail]
python3 ai_sprite_flow.py selfcheck [--vision]               # reviewer vs gold + broken
python3 ai_sprite_flow.py see       <race> [role] | <image> [--vision]      # preview/fingerprint
```

`batch` runs independent `(race, role)` flows as separate `run` subprocesses
with a worker pool (`--jobs`, capped at 4; default 2), each writing only to its
own `refs/incoming/<race>/<role>/` directory. `allow_live` stays in force for
every worker; `--dry-run` only uploads and quotes.

Then the asset pipeline:

```bash
python3 sprite_pipeline.py analyze <sheet> <race> <role>     # phase A (proposal)
# approve: rename anchors_proposal.json -> anchors.json, parts_proposal.json -> parts.json
python3 sprite_pipeline.py finalize <race> <role>            # phase B (assets)
python3 verify_assets.py                                     # acceptance check
```

---

## 8. Verification status

- **Reviewer selfcheck — PASS**: `selfcheck` FAILs the deliberately broken
  sheet (missing idle frame, style 0.49) and PASSes/WARNs the gold sheets (style
  threshold 0.40). The vision pass is opt-in in `selfcheck` (`--vision`); the
  production `run`/`generate`/`review`/`inspect` paths require it. `selfcheck
  --vision` has not been re-run after the compact-first vision ladder; run it
  before trusting a new vision model/config.
- **Retry loop — validated (fake provider)**: a rebel sheet served against a
  xenos style drove attempts 1-3 to WARN/FAIL with concrete fixes, re-prompted
  each time, and stopped at the cap (3/3). Programmatic review produced 39 PASS;
  the vision pass produced WARN/FAIL with per-part fixes. A second run with the
  default fake behaviour (attempt 1 = broken raster, attempt 2 = gold sheet)
  re-prompted after the broken attempt and **PASSed on attempt 2/2** (39 PASS,
  style 0.48 > 0.40), confirming the full submit -> poll -> download -> review ->
  re-prompt -> accept path.
- **Dry-run quote — validated (fake provider)**: `generate ... --dry-run`
  uploads the reference images (`/v1/files`) — now 3 `reference.png`-free refs
  unless `include_composite` is set — gets a free `/api/media/price`
  quote (`1.0 RUB`, `per_image`), prints the resolved options, and submits
  nothing.
- **Clean-stop without an image key — validated**: with no `api_key`/URL the
  image stage stops with "no gateway api key configured", exit 1; `run` still
  prepares the brief + request bundle and exits 0.
- **Vision gate — validated**: with no `LLM_API_KEY`, or a model that cannot
  read the probe image, `brief`/`review`/`inspect`/`generate`/`run` stop **hard**
  with an actionable message before any work or spend. `--no-vision` is the only
  bypass (programmatic checks only); there is no silent skip.
- **Live-submission lock — validated**: with a key present in the environment
  (config or `NanoBanana_API_KEY`) but no `allow_live` opt-in, `generate` exits
  with "live generation is locked" and `run` stops at the bundle — **nothing is
  uploaded or submitted** (no `response.png`, empty `attempts/`). The guard fires
  before any network call, so it holds regardless of whether the key is live.
  `SPRITE_ALLOW_LIVE=1` unlocks the submit path; verified end-to-end against the
  fake provider (`attempt 1/2: PASS`, style 0.48, quote 1.0 RUB), so the opt-in
  only gates spend, not behaviour.
- **Reference grounding — done**: all five style origins seen as images; the
  rebel shooter sheet (4-band grid: run x2, idle, crouch, attack, dead + 3
  helmets + 3 weapons), the generated `anchor_preview.png` (per-frame parts +
  anchors), the assembled variant frame, and the 5-colour palette swatch
  (outline/shadow/base/accent/highlight) confirmed.
- **Gateway transport — written, not live-tested**: `nb_gateway.py` implements
  the PlusVibeAPI flow (`/v1/files` upload, `/api/media/price` quote,
  `/api/media/generate` job submit, `/api/media/jobs/{id}` poll, result
  download) and is exercised against the fake provider. It has **not** been run
  against the real endpoint: the owner's key has not been supplied, so the
  multipart field names and job/result schema remain unconfirmed until the first
  authorised live call.
- **Equipment gate — regression-tested**: `test_ai_sprite_flow.py` pins
  `_has_equipment` per role (`runner` False; `melee`/`shooter`/`flyer`/`shield`/
  `heavy` True), that `_requirements` appends the separation clause only for
  equipped roles, and that `build_prompt` emits no "separation rule / empty
  hand / bare-head / compositing anchor" text for `runner` while keeping it for
  `shooter`. Six tests, all passing.

## 9. Open items before the first live handoff
- **Supply the owner's key**: `provider.toml` (or `IMAGE_MODEL_URL` /
  `IMAGE_MODEL_API_KEY`) is the only input still missing for routine use. The
  transport has not yet been exercised against the real endpoint (see section 8),
  so `--dry-run` should be the first live call — it uploads the refs and prints
  the price before any spend.
- **Confirm nano banana uses `layout.png` as a paint-by-grid hint**: on the first
  live sheet, check that the output matches the grid cell-for-cell. If a model
  version drifts, the layout paragraph in `prompt.txt` is the fallback and the
  reviewer's strict grid check catches it.
- **Cost guard**: each live generation costs a few RUB (a per-attempt quote is
  returned by `--dry-run` before any spend). The `allow_live` lock plus
  `attempt.json` cap (default 3) bound the spend per run; keep `allow_live = false`
  in `provider.toml` so a run stays bundle-only until explicitly unlocked.
- **Equipment separation must hold in live output**: the brief, `prompt.txt`,
  `request.json`, and both vision prompts now carry the "body cells are
  bare-headed with empty hands, no weapon/helmet painted into a body pose" rule
  for roles with `item`/`helmet` cells. On the first live sheets for equipped
  roles, confirm the body cells are clean before trusting the handoff.

## 10. Pipeline acceleration plan (fixed 2026-12-14)

Status: **in progress; no item is `done` yet. First item still open: Phase 0
(instrumentation is in the working tree, baseline timings and the `done` gate
are not recorded).** The work stays inside `project/`; caches go under
`refs/incoming/<race>/<role>/.cache/` or `project/.cache/`. Every optimization
is compared against the timings recorded by Phase 0.

### 10.0 Progress ledger and recording rules

The plan is only useful if finished steps survive between sessions. Keep one
ledger in this section and update it in the same change that moves the code.

**Ledger.** One row per item; the `state` column carries exactly one of the
four words below. All `wip` items below are implemented in the uncommitted
working tree (`ai_sprite_flow.py`, `nb_gateway.py`, `test_ai_sprite_flow.py`,
`_fake_provider.py`); none has a commit hash, a measured baseline/after pair or
a post-change `selfcheck --vision`, so none may move to `done` yet.

| Phase | Item | State | Commit / note |
|---|---|---|---|
| 0 | per-stage timings + token counts in `review/results.json` / `attempt.json` | `wip` | `ai_sprite_flow.py`: `run_timing.json`, per-stage `timing`/`tokens`/`llm_calls` (also in `inspect/inspect.json`), attempt history gateway stages; baseline not yet recorded |
| 1.1 | reuse one vision read for `review` and `inspect` | `wip` | `ai_sprite_flow.py`: `refs/incoming/<race>/<role>/.cache/vision/<hash>.json`, `VISION_CACHE_VERSION=v2-compact-first`, test `VisionCacheKeyCase`; blocked on Phase 0 baseline |
| 1.2 | skip vision on decisive structural `FAIL` | `wip` | `ai_sprite_flow.py` `cmd_review`, `--vision-on-fail` flag; no dedicated test yet |
| 1.3 | prompt-only retries + upload cache by content hash | `wip` | `ai_sprite_flow.py` + `nb_gateway.py`: `.cache/bundle.json`, `.cache/gateway_files.json` (per role, not project-wide) |
| 1.4 | stop uploading the redundant `reference.png` composite | `wip` | `ai_sprite_flow.py`: `include_composite=False` default, `provider.toml` override |
| 1.5 | adaptive polling backoff | `wip` | `nb_gateway.py`: `DEFAULT_BACKOFF=(0.5, 1.0, 2.0)`, test `BackoffCase` |
| 1.6 | cache brief and vision probe | `wip` | `ai_sprite_flow.py`: `.cache/brief.json` + `--refresh-brief`, `.cache/vision_probe/<hash>.json` 24h TTL |
| 2.1 | compact-first vision prompt/schema | `wip` | `ai_sprite_flow.py`: compact 2048 -> 4096 -> full ladder, 150s deadline; test `VisionLadderCase` |
| 2.2 | `VISION_FAST_MODEL` / `VISION_REASONING_EFFORT` | `wip` | `ai_sprite_flow.py`: config + env keys wired; `reasoning_effort` is ignored by the current gateway, `fast_model` empty by default |
| 2.3 | smaller reviewer image payload (768 / JPEG q85) | `todo` | `ai_sprite_flow.py`: A/B run 2026-12-18 (2 roles x 2 arms, compact rung, 1 call per arm): payload -91% (1821->161 KB shooter, 1413->146 KB melee); wall 7.7->18.0s shooter (slower), 12.7->6.3s melee (faster); style_match 0.55->0.55 shooter, 0.72->0.55 melee; problem sets 1/8 and 0/8 overlap. Mixed/negative accuracy signal; see "A/B result — reviewer payload" below. **reverted** — owner decided to revert defaults to `max_side=1024`, `image_quality=0` (lossless PNG) and not repeat the A/B; 768/q85 rejected for grid-critical checks, candidate kept lossless/1024 |
| 3.1 | 1K output instead of 2K | `wip` | `ai_sprite_flow.py`: `resolution="1K"` default, `IMAGE_MODEL_RESOLUTION` / `provider.toml` override; A/B not run |
| 3.2 | parallel reference uploads | `wip` | `nb_gateway.py` + `ai_sprite_flow.py`: `upload_many`, `upload_workers=3`, test `UploadRetryCase` |
| 3.3 | gateway capability check before using batch fields | `wip` | `nb_gateway.py`: `capabilities()`, cached `.cache/gateway_caps.json`; batch fields not used |
| 4 | `batch` / `--jobs N` across `(race, role)` | `wip` | `ai_sprite_flow.py`: `cmd_batch`, jobs capped at 4 (default 2); no multi-role timing yet |
| 5 | reuse `structural_review` between `review` and `inspect` | `wip` | `ai_sprite_flow.py`: `structural_bound`, `.cache/structural/<hash>.json` |

**States.**
- `todo` — not started.
- `wip` — code being written; must name the file(s) touched in the note.
- `done` — merged and measured; the note must carry commit hash and the
  before/after timing.
- `dropped` — deliberately not doing it; the note must say why.

**Recording rules.**
1. A code change that touches any item above updates its ledger row in the same
   change. A row left behind is a bug in the change.
2. `done` requires evidence: the same gate as Phase 2.4
   (`python3 ai_sprite_flow.py selfcheck --vision`, `test_ai_sprite_flow.py`)
   plus the measured timing delta against the Phase 0 baseline. An
   optimization that removes a call or a file outright may be marked `done`
   on the mechanical count alone, but it still records that count in the note.
3. Phase 0 must be `done` before any Phase 1–3 row moves to `done`; without
   baselines the "before" side of every comparison is missing.
4. Each `done` item keeps its measured numbers in the note, never only a link:
   the note must be readable after the linked artifact is gone.
5. When the in-code defaults change (pipeline target resolution, poll
   intervals, cache paths, new config keys), update sections 5 and 8 of this
   document and `contracts/AI_SPRITE_SHEET_FLOW.md` in the same change, as the
   implementation order already requires.
6. If a step is reverted, flip the row back to `todo` (or `wip`) and append
   `reverted` plus the reason to the note; do not delete the history line.
7. The `Status:` line at the top of section 10 is kept in sync with the ledger:
   it must state the first phase/item still not `done`. Never leave it saying
   "no item below is implemented yet" after the first item lands.

### A/B result — reviewer payload (Phase 2.3, run 2026-12-18)

One call per arm on the compact rung (budget 2048, `finish_reason=stop`,
parsed on the first rung in every arm). Artifacts (gitignored, regenerable):
`project/.cache/ab/vision_payload_ab.json`, `vision_payload_sizes.json`.
Arms: `baseline_1024_png` (PNG, max side 1024) vs `variant_768_jpeg85`
(JPEG q85, max side 768).

| Role | Arm | Payload (KB) | Wall (s) | Verdict | style_match | Problems | Tokens (prompt/completion) |
|---|---|---|---|---|---|---|---|
| shooter | baseline | 1821 | 7.7 | FAIL | 0.55 | 8 | 2444 / 264 |
| shooter | variant | 161 | 18.0 | FAIL | 0.55 | 8 | 1634 / 318 |
| melee | baseline | 1413 | 12.7 | FAIL | 0.72 | 8 | 2457 / 361 |
| melee | variant | 146 | 6.3 | FAIL | 0.55 | 8 | 1647 / 218 |

- Variant re-encoded **all three** images (candidate sheet 833 -> 72 KB,
  style 552 -> 36 KB, layout 13 -> 16 KB); the Phase 2.3 wording only proposes
  downscaling style origin + layout and says to keep the candidate lossless or
  1024 if presence/grid accuracy drops. Total payload drops ~91%.
- Wall-clock: shooter got **slower** (7.7 -> 18.0 s), melee faster
  (12.7 -> 6.3 s); one sample per arm, so latency is noise-dominated and not
  evidence for or against.
- Accuracy signal is mixed/negative: shooter style_match unchanged (0.55), melee
  dropped (0.72 -> 0.55); only 1/8 and 0/8 problem strings overlap between arms,
  and the variant arms report failures the baseline did not (shooter: "helmets
  and carbines are in wrong cells: layout mismatch"; melee: "body cells are
  helmeted" / "dead corpse is helmeted" vs baseline's "corpse has a dark
  head/helmet shape").
- By the Phase 2.3 rule ("keep candidate lossless or 1024 if presence/grid
  accuracy drops") this A/B did **not** justify keeping the downscaled default
  for grid-critical checks.
- **Decision (2026-12-18):** defaults reverted to `max_side=1024`,
  `image_quality=0` (lossless PNG); the A/B is not repeated. Per recording rule
  6 the row is flipped back to `todo` with `reverted` appended.

### Measured bottlenecks

| Bottleneck | Evidence | Impact |
|---|---|---|
| Vision LLM spends most of its time on hidden reasoning | `mech/runner` review: 8,503 reasoning tokens / 40.8s; `xenos/shooter` inspect: 4,343 / 23.7s | 17–41s per vision call |
| Accepted sheet is judged twice by the vision LLM | `generate` -> `review` -> `vision_review`, then `run` -> `inspect` -> `vision_review` again; `xenos/shooter` review 17.1s + inspect 23.7s | one redundant call per accepted sheet |
| Vision runs even when the programmatic reviewer already returned `FAIL` | `cmd_review` always calls `vision_review`; `mech/runner` burned 3 attempts | 17–41s wasted on every doomed attempt |
| All references are re-uploaded on every attempt | `_post_sheet` adds `style_reference.jpg`, `reference.png`, `layout.png`, example sheet; `Gateway.generate` uploads each one; `cmd_requests` rewrites unchanged files | 4 uploads x up to 3 attempts, ~1.26 MB bundle each time |
| `reference.png` duplicates the other two inputs | it is a composite of style origin + example sheet, which are also uploaded separately | extra 677 KB and duplicate visual input |
| Image request asks for 2K output for a 1024 pipeline target | `_sheet_opts` uses `resolution="2K"`, target is 1024x1024, reviewer downscales to `max_side=1024` | likely slower generation for no downstream benefit |
| Fixed 4-second polling | `poll_interval=4.0` in gateway defaults and `Gateway.wait` | 2–4s avoidable latency per job |
| Brief regenerated on every `run` | `cmd_run` always calls `cmd_brief`; existing `brief.md` is not reused | extra vision-LLM call on every rerun |
| No disk cache for vision, briefs, probe, uploaded file ids | only `_VISION_GATE` is cached in memory | repeated CLI runs pay full cost again |
| Roles run strictly sequentially | `run`/`generate` handle one `(race, role)` at a time | wall-clock is additive across roles |

### Phase 0 — instrumentation first

Add per-stage timings and counts to `review/results.json` and `attempt.json`:

- `requests`, `upload`, `quote`, `submit`, `poll`, `download`, `structural`,
  `vision`, `inspect`, `total`;
- vision `prompt_tokens`, `completion_tokens`, `reasoning_tokens`;
- upload count and LLM call count.

### Phase 1 — remove duplicate work (largest safe win)

1. **Reuse one vision read for `review` and `inspect`.** Key by
   `sha256(sheet + style + layout + run_contract + vision_prompt + model)`;
   store under `refs/incoming/<race>/<role>/.cache/vision/<hash>.json`;
   `cmd_inspect` consumes the matching result instead of calling
   `vision_review` again. Expected saving: 17–24s and one LLM call per accepted
   sheet.
2. **Skip vision on a decisive programmatic structural `FAIL`.** In
   `cmd_review`, run structural review and style score first; if structural
   `FAIL` is already decisive, feed the programmatic suggestions into the
   re-prompt note and skip the vision call. Add an opt-in `--vision-on-fail`
   for a detailed visual explanation. Expected saving: 17–41s per failed
   attempt.
3. **Make retries prompt-only and cache uploads.** When only `note` changes,
   rewrite `prompt.txt` and `request.json` and leave references untouched.
   Cache uploaded file ids by content hash in `.cache/gateway_files.json` and
   reuse them across attempts and roles. Expected: 3 attempts drop from ~12
   uploads to 3–4.
4. **Stop uploading the redundant composite.** Send the semantic set directly:
   style origin + example sheet + layout grid. Keep `reference.png` only if an
   A/B test shows it improves output. Expected saving: ~677 KB per attempt plus
   fewer duplicate images in the prompt.
5. **Adaptive polling.** Replace fixed 4s with `0.5s -> 1s -> 2s -> 4s`
   backoff in `Gateway.wait`. Expected saving: 2–4s per job.
6. **Cache brief and vision probe.** Skip `cmd_brief` when `brief.md` exists
   and style/example/contract hashes are unchanged (`--refresh-brief` forces a
   new one); persist the vision capability probe per `(model, base_url)` with a
   short TTL.

### Phase 2 — faster vision gate

1. **Compact prompt first.** Try the compact JSON schema with a tighter budget
   (~2048 tokens) before escalating to the full prompt/schema; compact must
   retain `verdict`, `style_match`, `is_grid`, `missing`, `problems`, `fix`.
   Target: 17–41s -> ~5–15s per call.
2. **Configurable fast vision model / reasoning mode.** Add
   `VISION_FAST_MODEL` and/or `VISION_REASONING_EFFORT` to LLM configuration;
   validate whether the gateway supports lowering reasoning for
   `deepseek-v4.1-flash-1017`, otherwise pick the fastest available
   vision-capable model, keeping the current model as fallback for ambiguous or
   failed parses.
3. **Smaller reviewer image payload.** A/B test `max_side=768` and JPEG/WebP
   quality ~85 for style origin and layout; keep the candidate lossless or 1024
   if presence/grid accuracy drops.
4. **Validate every vision change** with
   `python3 ai_sprite_flow.py selfcheck --vision`
   (gold sheets must PASS/WARN, broken sheet must FAIL) and
   `test_ai_sprite_flow.py`.

### Phase 3 — generation time and cost

1. **Test 1K output instead of 2K.** Change `_sheet_opts` to the supported
   1024/1K equivalent, configurable from `provider.toml`; A/B test grid
   readability, part presence, time and cost on 2–3 roles.
2. **Parallelize reference uploads** for the 2–3 unique refs.
3. **Check gateway capabilities** (`GET /v1/model-capabilities/<model>`) for
   supported batch/multi-output fields only; do not build on unsupported
   fields.

### Phase 4 — parallelize across roles

Add a `batch` command or `--jobs N` for independent `(race, role)` runs using a
worker pool; each worker writes only to its own
`refs/incoming/<race>/<role>/` directory. Cap workers to 2–4 to respect gateway
rate limits and spend, and keep the `allow_live` opt-in intact (dry-run batch
only uploads/quotes). Expected: roughly 2–3x wall-clock reduction for several
roles.

### Phase 5 — remaining local duplicates

Reuse `structural_review` results between `cmd_review` and `cmd_inspect`
(cache by sheet hash or consume the accepted review result). Keep
`sp.analyze` as-is; it remains a separate phase behind human approval.

### Implementation order

1. Phase 0 instrumentation.
2. Phase 1 items 1, 2, 3, 5 (no change to model output behavior, immediately
   measurable).
3. Phase 2 compact-first vision + fast-model config with `selfcheck --vision`.
4. Phase 3 resolution A/B and upload changes.
5. Phase 4 batch concurrency.
6. Update `IMAGE_MODEL_FLOW.md` and `contracts/AI_SPRITE_SHEET_FLOW.md` with
   cache paths, new config keys and measured before/after timings.

Advance the ledger row of an item as soon as its change lands; the order above
is the default, and a skipped or reordered item is recorded as `dropped` or
`wip` with the reason rather than silently ignored.
