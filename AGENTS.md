# Procedural pixel-art sprite generator

Side-view platformer sprites, drawn as boolean role masks (OUTLINE/MID/LIGHT/
ACCENT/SHADOW) and coloured through a palette scheme at save time.

## Response language

Every response, report, review comment and commit message written by an agent
working in this repository is in English, regardless of the language of the
request or of `PLAN.md` (which stays Russian).

## Git workflow

After every completed stage and after every report, commit the current state
and push it to `origin` (`git add -A && git commit ... && git push`). Do not
leave finished work only in the working tree.

`provider.toml` has `allow_live = false` by default: live image submissions
spend credits and require an explicit live-run authorisation.

## Asset tree

Art lives under `assets/` in two tiers, **never mixed in one directory**:

- `assets/formal/` — the parade (production) tree. Sheet pipelines and the
  modular generators write here when their art is finished enough to ship.
  This is the highest-priority tier.
- `assets/fallback/` — geometric / prototype stand-ins. Each generator owns the
  part of this tree it produces (enemies, player, projectiles, tiles). A
  fallback is a stand-in, not a substitute: it is validated without flipping
  PACKABLE where the production sheets are still TBD.

Resolution is **formal first, fallback second**. `game/content/assets.yaml`
names every asset the game needs once (tiles, background, player, projectiles,
FX, every enemy role), each as a formal/fallback pair; `game/asset_board.py`
(the asset board) resolves each id by preferring formal and FAILs the build if
neither exists. The validator calls the board (`validate_assets`) and writes
`assets/baked_manifest.json`, which the Java server serves to the client at
`GET /api/assets/manifest`. See `game/content/assets.yaml` for the registry and
`game/asset_board.py` for the resolver.

The formal tree today holds only the enemy sheets (`assets/formal/enemies/`) and
the FX sheets (`assets/formal/fx/`). The former procedural atlas
(`assets/formal/sprites/` + `assets/formal/{atlas,manifest,palettes}.json`,
produced by the now-legacy `generate_sprites.py`) and the former modular player
tree (`assets/formal/player/`, produced by the removed `generate_players.py`)
were artifacts of an old experiment and are **removed**; `generate_sprites.py`
is kept only for the `SCHEMES`/`ROLES` constants it exports to
`generate_enemy_fallbacks.py`, and `verify_assets.py` no longer checks a
procedural atlas. Player, tiles, background and projectiles ship fallback-only
until their production art lands (TBD-10 for the player sheets).

When you add an asset family, register it in `asset_board`'s reader for
`assets.yaml` (or add a key there) so the bake reflects it — do not leave it
functioning only through `verify_assets.py`.

## Commands

```bash
python3 verify_assets.py      # independent acceptance check of the shipped trees, prints PASS/FAIL
python3 generate_projectiles.py  # prototype placeholders -> assets/fallback/projectiles/
python3 generate_rebel_shooter_sheet.py   # rebels/shooter sheet -> assets/formal/enemies/rebels/shooter
python3 generate_tileset.py    # prototype tileset + parallax strip -> assets/fallback/tiles/
python3 generate_enemy_fallbacks.py   # geometric enemy stand-ins -> assets/fallback/enemies/
python3 generate_player_fallbacks.py  # geometric player stand-in -> assets/fallback/player/
python3 generate_fx.py        # FX sheets -> assets/formal/fx/ (armor-hit, blood-hit, explosion)
python3 game/asset_board.py --bake  # resolve assets.yaml -> assets/baked_manifest.json
python3 game/content/validator.py          # §13 build gate -> build_report.csv (also bakes assets)
python3 game/content/test_validator.py     # the validator's own rule suite
python3 test_ai_sprite_flow.py             # equipment-gate + presence-gate regression
python3 ai_sprite_flow.py selfcheck        # offline pipeline self-test (add --vision for the real model)
cd server && mvn test        # server: 160 tests, includes protocol + tick budget + asset endpoint
```

`generate_sprites.py` is not run: it is the legacy procedural atlas producer and
today exists only as the source of the `SCHEMES`/`ROLES` constants imported by
`generate_enemy_fallbacks.py`. The `preview.py`/`generate_players.py` tools were
removed with the old experiment trees they read.

## Layout

- `generate_sprites.py` — legacy procedural atlas producer; not run. Kept only
  as the module that exports `SCHEMES`/`ROLES` imported by
  `generate_enemy_fallbacks.py`.
- `verify_assets.py` — deliberately independent of the generators: re-derives
  expected counts, colours, canvases, palette roles and atlas/anchors rects from
  the files on disk for the shipped trees (formal enemy sheets + formal FX +
  the fallback player/projectiles/tiles), and cross-checks race/role/weapon/part
  ids against `protocol/game_constants.json` through
  `contracts/asset_alias.json`. Prints PASS/FAIL and exits non-zero on failure.
- `game/asset_board.py` — the asset board: resolves every asset named in
  `game/content/assets.yaml` (assets, FX, enemies), prefers `formal` over
  `fallback`, FAILs when neither exists, and writes `assets/baked_manifest.json`
  for the server. `--bake` writes the file; the board itself never rewrites
  art.
- `generate_tileset.py` — procedural world tile set + parallax background
  prototype. Owns `assets/fallback/tiles/` (rewrites it wholesale): `tileset.png`
  (16 SOLID autotile states + ONE_WAY/BREAKABLE/RIPPABLE), `manifest.json`,
  `palette.json` (day + night schemes), `background.png` (tileable 1024×360
  parallax strip), `preview.png` (stitched sample world), `viewer.html`.
  Deterministic, role-mask based (no AA), self-checks sizes/seams/colours/
  determinism. Requirements live in `contracts/TILES_AND_BACKGROUND.md`.
- `generate_projectiles.py` — prototype geometric placeholders for the
  art-needing projectile types (plasma, laser, rocket, grenade, droplet) into
  `assets/fallback/projectiles/` (parts/, atlas, manifest, palettes, preview).
  Bullet and pellet have no art and are skipped; laser ships only its impact
  flash. Deterministic, role-mask based (no AA), self-checked, and
  cross-checked by `verify_assets.py`.
- `generate_rebel_shooter_sheet.py` — sheet-based pipeline for rebels/shooter
  (segmentation, shadow removal, block-majority downscale, one 5-colour
  palette, parts, variant assembly, report.csv). See its own section below.
- `generate_enemy_fallbacks.py` — geometric stand-ins for enemy roles that have
  no real art yet. Owns `assets/fallback/enemies/<race-dir>/<role>/` (parts/,
  palette.json, anchors.json, report.csv, preview.png) in the same sheet format
  as the pipelines, so a role yaml can point `sprites.parts_dir` at it
  verbatim. Races map through `RACE_DIR` (`hive` -> `swarm`); the `_heavy`
  flag widens the torso. Deterministic, role-mask based (no AA, ≤5 colours).
- `generate_player_fallbacks.py` — geometric stand-in for the player until the
  §12.3 A-D sheets land (TBD-10). Owns `assets/fallback/player/`: 18 frame
  PNGs in the 120x140 container (feet on row 120; jump/vault/climb are
  `GROUNDED_EXEMPT`), the six weapon-pool parts plus torso/helmet/backpack,
  `manifest_fallback.json` (parts with knots + `frames` anchors), palette.json,
  report.csv, preview.png. `archetype_desantnik.yaml` names it via
  `sprites.fallback_dir` / `sprites.fallback_manifest`; the validator checks it
  without flipping PACKABLE while `status: pending`.
- `generate_fx.py` — effect (FX) sheet pipeline for hit/explosion sprites into
  `assets/formal/fx/<effect>/`: `fx_preview.gif` (×4 nearest on a checkerboard,
  frame_ms per cell from run.yaml, default 60 ms), `manifest.json`,
  `palette.json` (per-sheet, no outline role, ≤ `palette_max` colours, default
  8), `parts/<frame>.png`, `preview.png`, `report.csv`. Sources live in
  `refs/fx/<effect>/run.yaml` + `sheet.png` (1024×1024, opaque, no alpha).
  Background removal is colour-distance based (never chroma-key green); white
  pixels are deliberately preserved flash/glow art (no glow recolor). The
  anchor is the frame-1 flash centre, and every frame is centred on the canvas
  centre (not bottom-aligned). Deterministic, block-majority downscale (no AA,
  ≤ 8 colours).
- `ai_sprite_flow.py` — **AI sprite-sheet superstructure** (the hybrid
  `request → brief → generate → review → inspect → handoff` flow over
  `sprite_pipeline.py`). Input is a `(race, role)` pair. `brief` writes a
  text description (LLM if `LLM_API_KEY`, else a deterministic fallback);
  `requests` assembles the bundle in `refs/incoming/<race>/<role>/`:
  `style_reference.jpg`, the example sheet copy and `layout.png` (the three
  uploaded refs), plus `prompt.txt`, `request.json` and a local-only
  `reference.png` preview. `generate` uploads those refs to the nano-banana gateway,
  quotes (free), submits, polls, downloads `response.png`, and runs the
  layout-aware reviewer; on non-PASS it folds the notes back into the prompt and
  retries up to `cap` (default 3), quarantining each attempt under `attempts/`.
  `inspect` is the pre-asset gate (style match + every required part present);
  `handoff` copies the accepted sheet flat and emits `run.yaml`; the accepted
  sheet then feeds `sprite_pipeline.py analyze/build` as usual. **Live submits
  are locked by default**: a key in the env is not enough — set `allow_live =
  true` in `provider.toml` or `SPRITE_ALLOW_LIVE=1` to spend credits (use
  `--dry-run` to quote for free, or the fake provider in `_fake_provider.py`).
  Full spec: `IMAGE_MODEL_FLOW.md`.
- `contracts/` — `CONTRACTS.md` (shared spec), `TBD.md` (open decisions with an
  owner and the stage they block), `asset_alias.json` (spec id ↔ asset path).
- `protocol/game_constants.json` — the machine-readable constant set; the Java
  `GameConstants` mirror is checked against it by `ConstantsContractTest`.
- `server/` — Netty server, protobuf protocol, session tick loop, headless client.

## Invariants worth remembering

- Generation is fully deterministic: every frame seeds `random.Random` from
  `"<race>:<role>:<variant>"`, so a rebuild must be byte-identical.
- Colours are written as *role indices*, never RGB, until `role_to_rgba`. This is
  what guarantees no anti-aliasing and at most 5 colours per frame.
- Dead frames are derived, never redrawn: rotate 90°, peel the contour that ends
  up on the new bottom edge (`drop_bottom_outline`), remove 1px outline slivers
  (`drop_thin_outline`), then bottom-align to the live floor row.
- The flyer ground shadow is a decal stored in `Sprite.ground_shadow`, outside
  the body mask; it is zeroed before deriving corpses so it cannot rotate into a
  vertical stripe.
- `undying` is exempt from mirror symmetry by design (asymmetric silhouettes).
- Each generator clears only the tree it writes (the `OUT`/`OUTDIR`/`OUTROOT`
  constants at the top of each script), never a blanket `rmtree` of `assets/`.
  The legacy `generate_sprites.py` owns `assets/sprites/` + its atlas/manifest/
  palettes, `assets/fallback/*` belongs to the fallback pipelines
  (`generate_*_fallbacks.py`, `generate_projectiles.py`, `generate_tileset.py`),
  and `assets/formal/enemies/` + `assets/formal/fx/` to the sheet/FX pipelines —
  deleting any of them would destroy work another generator shipped.
- Degraded undying corpses go through `settle_corpse` after `degrade`: nibbling
  can leave a column of pure outline as the lowest pixels, which reads as the
  corpse floating on a spike and fails the "rests on its body" check.
- Shooter weapons always reach `safe_x1`. A forward lean moves the shoulder
  right, so a fixed-length gun shrank to zero on the most leaning variant and
  the role lost its only read; the forearm is what shortens instead.

## Stage 4 mechanics invariants

- Crouch is a real pose: the hitbox eases to `PLAYER_HITBOX_CROUCH` over
  `CROUCH_TRANSITION_TICKS` and speed is clamped to exactly half. It is never a
  squash of the standing box.
- The ledge vault lip is the top of the blocking wall itself (found by climbing
  the solid column the feet collide with), not an unrelated tile above the
  chest. A one-tile curb (top 32 px up) vaults; a taller wall with a top beyond
  `VAULT_MAX_LIP_PX` does not, so the body cannot embed inside it. Vault is a
  committed `STATE_VAULT` lerp over `VAULT_TICKS`; a vaulting body cannot fire.
- The rancevik jet thrusts only while airborne. A grounded body refills fuel to
  full every tick and must not hover off the deck on a held button.
- Fire channels are keyed off the weapon pattern (semi needs a fresh press,
  auto fires on cooldown while held), never a client flag. `auto_fire` travels
  in `WeaponSlot` so the client picks its input mode from the server.
- Aim is threaded server-side (Command/Session/Simulation) but the 5-arg
  legacy overloads keep the headless bots and older tests working.

## Server invariants (Stage 1)

- All session state is owned by one thread. Netty threads may only publish a
  `Command` to `CommandQueue` and wait on its future; a direct write from a Netty
  thread is the bug this design exists to prevent. `TickPathPurityTest` and
  `CompiledTickPathTest` enforce that `sim/`, `session/` and `wire/` never import
  Netty, Gson, `JsonFormat` or `java.io` serialization.
- The tick is fixed at 30 Hz and advances its deadline by exactly one period, so
  the rate does not drift. A stall longer than four periods resets the deadline
  instead of snowballing catch-up ticks.
- The hot loop must not allocate. `TickAllocationTest` covers the simulation plus
  delta encoding, `SessionTickBudgetTest` covers the real session loop; both
  assert ≤ 64 bytes/tick after warmup. Per-frame buffers are reused (`ByteSink`,
  `Command` pool, `PlayerLink` baseline arrays), so adding an allocation there
  breaks the build.
- The world is created from the seed and never recycled: when the last player
  leaves, the session goes `STOPPED` and further joins fail with `SESSION_CLOSED`.
  Only `SessionRegistry.reap()` may drop a stopped session, and it is not called
  from the tick.
- `FrameEncoder` writes protobuf by hand into a reused buffer; field numbers must
  match `game.proto`. `FrameEncoderTest` decodes the output with the generated
  classes, so a wire change has to touch both sides.
- Determinism is required only for world generation and character configs
  (`SplitMix64` seeded from session seed + player id/name), not for the movement
  tick.
- `verify_assets.py` is the independent check: if it fails on a race/role/weapon
  id, the alias file or `protocol/game_constants.json` drifted from the
  generated assets, not the other way round.

## World and nav invariants (Stage 2)

- Generation is `Section.generate(seed, index)` only: no `Math.random()`, no
  hash-order dependence. `World.cache` is a `TreeMap` and `layoutHash()` walks it
  in index order, so the hash does not depend on insertion order.
- `solid()` is true for every non-air flag, `supports()` only for `SOLID` and
  `ONE_WAY`. Adding a flag to `solid()` without adding it to `supports()` is the
  intended way to get a barrier that blocks but cannot be stood on.
- `BREAK`, `RIP` and `TELEPORT` edges come from authored content, never from
  generation. `WorldTest.generatedSectionsUseOnlyTheFourGeneratedEdgeKinds` pins
  that over 200 sections; do not "fix" it by generating barriers.
- A barrier that fills a passage yields `BREAK`/`RIP` only for the mobility that
  can remove it and no edge for every other class. `classify()` checks the
  teleport overlay before geometry, so a pad link wins over a walk edge.
- Teleport pads live in `World` (`linkTeleport`), not in tiles: they are session
  state and must survive section regeneration. Registering one refreshes the two
  affected columns only.
- Local edits must stay local. `World.setTile` and `linkTeleport` call
  `NavGraph.refreshSection` with a `NAV_GAP_TILES` margin; `navBuilds()` must stay
  at 1. A full rebuild on a tile edit is the regression these tests catch.
- `WorldDebug` prints `#`/`=`/`B`/`R`/`o`. Its tests compare the dump against
  `NavGraph`, so the overlay cannot drift from what the AI actually plans.
- The seed sweeps in `WorldTest` run at `SEED_SWEEP = 1000` because the plan's
  acceptance criterion is 1000 seeds. They also assert the features they claim to
  cover (corridor, curb, cover, one-way) are present, so a decoration that stops
  being generated fails the sweep instead of passing it vacuously.

## Content configuration (§13)

- `game/content/` decides what ships: `build.yaml` names the enabled races,
  roles, player archetype and loadouts; one yaml per race and per role carries
  the behaviour class, stats and asset paths; `player/weapons.yaml` is the pool.
  `build.yaml` is filled in before the build and only read at runtime.
- `game/content/validator.py` is the only place that knows content. FAIL stops
  the build, WARN lands in `build_report.csv`. Run it standalone with
  `python3 game/content/validator.py`; `python3 game/content/test_validator.py`
  is its own suite (each case copies the tree to a temp dir and mutates one
  thing, so a rule that stops firing fails there).
- Mechanics are the only thing code knows: `ranged`, `melee`, `bash`,
  `dual_wield`, `support`. `STATS_BY_BEHAVIOUR` says which stats each one reads,
  so a melee role is not asked for a `fire_rate` it would never consume.
- `check_code_separation()` greps the Java sources for string literals equal to
  a content id (comments stripped first). It is WARN-only today because
  `GameConstants`/`ConfigFactory` still hardcode `desantnik`/`rancevik`; that
  drift is TBD-9.
- A missing frame anchor is a FAIL only for a frame an *enabled* loadout plays
  (grip frames plus attack frames). Declared-but-unused frames without anchors
  are a WARN, so `sprites.bodies` can list the full 18-frame contract while the
  enabled kits are still a subset.
- The frame family from §13 is checked, not assumed: a role without
  `run_1`/`run_2`/`idle` gets a `locomotion frames` WARN and a combat role
  without any `attack*` frame gets an `attack frame` WARN. Both stay WARN
  because the frames exist per anatomy (`attack_lunge` for a shield, say), and
  only `dead` is a hard FAIL.
- Weapon sprites are measured per 4-connected component: the barrel profile is
  the tallest vertical run of the largest blob, so a sight post drawn as a
  separate pixel cannot pass as a 1 px barrel. Pixels outside that blob are
  reported separately as `weapon <id> specks` — they flicker at game scale.
- The helmet seam is judged against the pipeline's own acceptance rule, not
  against 100 %: a sheet-derived rim wider than the shoulders joins ~67 % on a
  crouch and is accepted when no gap of 2 px opens under the rim. Anything
  below 50 % joined or with a hole is a WARN that names the frames. The shipped
  shooter sheet sits flush (100 % joined), so this only bites hand-edited or
  geometric parts.
- Only `races_enabled` and `player.archetype` are mandatory. An omitted
  `roles_enabled` means "every role the race ships"; an explicit `[]` is a FAIL.
- A `ranged` role draws a random projectile per shot from its `projectiles`
  pool (ids from `protocol/game_constants.json`); `projectile_damage` must stay
  below the player's `base_health` (100) so enemy shots chip. Both default
  (`bullet`/`plasma`/`laser`, damage 6) when omitted.
- A `heavy` is a melee-with-area role: it carries `area_melee: true` and
  `area_radius_px` (default 48 px) — the behaviour stays `melee`, the area is
  data. The validator FAILs a heavy without `area_melee: true`.
- `equipment: none` roles (runner, flyer) legitimately ship `combos: []`; the
  validator accepts the empty list instead of demanding a helmet+weapon combo.
- `status: pending` is a hatch, not an exemption: it downgrades the missing A-D
  sheets and frame anchors to WARN, and `PACKABLE` reads NO while it is set.
  `test_pending_hatch_closes_when_status_flips` pins the other half — flipping
  the status to `ready` without the assets must FAIL. The current gap is TBD-10.
- The player fallback is validated too: `validate_player_fallback()` requires
  every declared frame slot to have a frame PNG and a per-frame anchor in
  `manifest_fallback.json`, and the six weapon-pool parts to exist under the
  fallback dir. It runs even while `pending` (the fallback is usable now), but
  a FAIL there does not flip PACKABLE.

## Reference -> sprite pipeline (rebels/shooter, legacy)

Superseded by the sheet pipeline below; it still writes the same
`assets/formal/enemies/rebels/shooter/` directory, so do not run both back to
back.

- `generate_rebel_shooter.py` converts the `refs/rebels/*.jpg` sources into
  pixel frames for ONE role (rebels/shooter) under
  `assets/formal/enemies/rebels/shooter/`. It only deletes and rewrites that
  directory.
- One GLOBAL 5-colour role palette (outline/shadow/base/accent/highlight) is
  chosen by rules from the merged source colours, not per frame. Every output
  frame must use only these 5 (frames may use a subset, never an off-palette
  colour). outline = darkest, highlight = brightest, accent = most saturated
  visible red (weight >= 10% of red mass and luminance >= 25 so a near-black
  JPEG sliver cannot win), shadow/base = the two dominant mid greys.
- Parts are zones of the three Shooter sources: `compute_zones()` derives the
  helmet band from the top 6% head width and the carbine band from columns
  forward of the torso right edge. `part_source_masks` keeps the source's own
  pixels inside each zone, so the saved part file and the assembly transplant
  the same pixels.
- Run frames: legs come from `shooter_run_example.jpg` (split left/right);
  everything above `hip_line` is replaced by the variant's idle upper. The run
  silhouette is preserved so IoU-vs-run stays 1.0; the seam is the one WARN.
- Self-combos (1,1)(2,2)(3,3) reproduce their own source (idle IoU ~ 1.0);
  cross-combos (1,2)(2,3) legitimately differ (IoU ~ 0.88).
- Rebuilds are byte-identical. Crouch/dead exist only for variant 1 (source
  composition); ATTACK is absent - both are TODOs, never generated or imitated.

## Sprite-sheet pipeline (rebels/shooter, current)

- `generate_rebel_shooter_sheet.py` is the current producer for this role and
  supersedes `generate_rebel_shooter.py`: it takes ONE sheet
  (`refs/rebels/shooter_sheet.jpg`) through segmentation -> shadow removal ->
  block-majority downscale -> 5-colour palette -> parts -> assembly, and owns
  `assets/formal/enemies/rebels/shooter/` (parts/, variant_*.png, palette.json,
  palette_swatch.png, parts_preview.png, assembly_preview.png, preview/,
  report.csv). It rewrites the whole directory on every run.
- The sheet does not match the spec's geometric thresholds (the tallest object
  is 30 % of the sheet height, the crouch 22 %), so classification is
  POSITIONAL: row plus x order, printed as a WARN, with the geometric labels
  kept in `report.csv` for reference. Do not "fix" the thresholds to silence it.
- Helmets and carbines are drawn at a larger zoom than the bodies on the sheet,
  so they get their own scale factor derived from body geometry. Rescaling them
  to body scale would make a rifle longer than the whole figure.
- Anchors live in `refs/rebels/config_parts.json` and are checked in. Every
  frame's `neck` / `hand_zone` is re-tested against the freshly derived part
  before it is trusted; a stale frame falls back to a fresh estimate with a
  WARN. The file is rewritten only when an anchor actually changes.
- The anchor proposal (`anchors_proposal.json`) is slim: per frame only the
  head centre and item anchor; per weapon the grip and fore-end; per helmet a
  `head` anchor — the point on the helmet that must land on the body's head
  centre. Helmets differ in shape (crest, visor, spikes), so the geometric
  centre of the helmet image is not always the attachment point; the default is
  the rim centre (bottom ink row on the head centre x), which reproduces the
  historical seating, and the approved file may move it. All derived geometry
  (head box, hand zone, forearm, helmet seat) is recomputed from parts on read.
  `helmet_at` places the helmet so the approved anchor coincides with the head
  centre and never nudges it silently.
- Downscale is block-majority (modal colour per block, centre pixel on ties),
  never nearest, so edges stay 1 px hard. Colours stay role indices until the
  final palette map: no anti-aliasing, at most 5 colours per file.
- A body/corpse/helmet silhouette is hole-free: block-majority can drop a
  1-3 px interior pixel, so the pipeline repaints enclosed transparent islands
  with the modal boundary colour (already on the palette) at the downscale
  stage. Phase B re-checks approved parts and FAILs a body/corpse/helmet that
  still has a hole (hand edits must not hollow the shape); item openings
  (trigger guard, chain links) are intentional and stay a WARN.
- `dead` is 64x48 with the head mirrored to the left, wider than tall, and its
  bottom side carries no outline. The helmet and rifle for a corpse are placed
  on the ground beside it (two standing WARNs) - wearing a standing helmet on a
  lying body would need distortion, which the rules forbid.
- The 1 px barrels on `carbine_2`/`carbine_3` are a source-resolution limit:
  raising `WEAPON_H_FRAC` to 0.40 thickens them but pushes the corpse rifle off
  the canvas, so the WARN is accepted rather than traded for a FAIL.

## AI sprite flow — equipment separation (asset-request stage)

- The image model must draw BODY and CORPSE cells bare-headed with EMPTY hands.
  Weapons appear only in `item` cells; helmets only in `helmet` cells. The game
  composites them at the grip and head anchors, so a weapon/helmet baked into a
  body pose is a defect.
- `_has_equipment(run)` is the single gate: it is True only when
  `equipment` is not `none`/empty OR the slot classes include `item`/`helmet`
  (e.g. `runner` is `equipment: none` with no item/helmet cells, so it is
  False). Every stage that mentions bare heads / empty hands / composited
  equipment checks it — `_requirements`, the separation rule in
  `build_prompt`, `_vision_prompt` (full + compact), `_brief_prompt`, and the
  deterministic `_brief_fallback`. An equipment-less role must never be told to
  keep "empty hands" (a quadruped has none) — that clause fights its pose
  contract.
- `run["anchor_rule"]` is a COMPOSITING spec (where the game later attaches the
  separate item/helmet), not a drawing instruction; for an equipped role
  `build_prompt` labels it "Compositing anchors ... pose the EMPTY hand to
  match, do NOT draw the item", and for an equipment-less role it is emitted
  plainly as "Pose contract: ...".
- A cached `brief.md` from an older LLM pass can bake weapons into body poses
  ("weapon raised behind the helmet"). Regenerate it weapon-clean with
  `cmd_brief(root, race, role, use_llm=False)` when the rule changes.

## AI sprite flow — acceleration ledger

- `IMAGE_MODEL_FLOW.md` section 10 holds the progress ledger for the pipeline
  acceleration work (`todo` / `wip` / `done` / `dropped` per item). Any change
  that advances an item updates its row in the same change, and the
  `Status:` line of section 10 is kept in sync with the first unfinished item.
- Phase 0 instrumentation must be `done` before Phase 1–3 items can be marked
  `done`; otherwise the before/after comparison has no baseline.
