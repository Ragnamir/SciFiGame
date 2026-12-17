# Shared contracts

This directory holds the values that the server, the future PixiJS client and the
Python asset generators must agree on. `protocol/game_constants.json` is the
exported, machine-readable copy; `server/.../GameConstants.java` is the Java
mirror and `ConstantsContractTest` fails the build if the two drift.

## Coordinate system

- World is 2D, `x` grows to the right, `y` grows **up**.
- Integer subpixel fixed point: `SUBPIXELS_PER_PIXEL = 16`. Positions, sizes and
  velocities on the wire are subpixels; divide by 16 to get world pixels.
- The **feet point** of an entity is its origin. `pos` on the wire is the feet
  point, so a 88 px standing player occupies `[y, y + 88]` and `[x - 14, x + 14]`.
- Facing is `+1` (right) or `-1` (left); sprites are mirrored with `scale.x = -1`
  around the feet point, so the feet point never moves when facing changes.
- Ground is `y = 0`; the world spans `[-4096, 4096]` on `x`.
- Speed and impulse are per second in world pixels; the simulation converts them
  with the integer helpers in `GameConstants` (`SPEED_SUB_PER_TICK`, ...).
- Identifier sets (races, roles, archetypes, entity states, weapon ids, sprite
  part ids) live in `protocol/game_constants.json` and are mirrored by
  `GameConstants`. `ConstantsContractTest` checks the shipped player parts
  against `assets/fallback/player/manifest_fallback.json` (the formal A-D player
  sheets are TBD-10); every fallback part must be a published `sprite_parts`
  entry and every weapon-category part a published `weapons` id.
- Base camera zoom is 1.5 (`zoom_base_permille = 1500`). The 2.0 value in early
  drafts contradicted the Stage 9 text; 1.5 is authoritative until a playtest
  says otherwise.

## Asset tree (formal / fallback)

Art lives under `assets/` in two tiers, never mixed in one directory:

- `assets/formal/` — the parade (production) tree. Finished sheet art and the
  modular generators write here.
- `assets/fallback/` — geometric / prototype stand-ins. A fallback is a
  stand-in, not a substitute: it is validated without flipping PACKABLE where
  the production sheets are still TBD.

Resolution is **formal first, fallback second**. `game/content/assets.yaml`
declares every asset the game needs once (tiles, background, player,
projectiles, FX, each enemy role) as a formal/fallback pair. The asset board
(`game/asset_board.py`) resolves each id preferring formal, FAILs when neither
exists, and writes `assets/baked_manifest.json` during the §13 build gate. The
Java server serves that file at `GET /api/assets/manifest`, and the client loads
it through `NetClient.fetchAssetManifest()` to learn which tier each id ships
from (`assets.assets.<id>.source: "formal" | "fallback"`).

## Simulation

- Fixed tick, 30 Hz, independent of client frame rate. A session owns exactly one
  executor thread; all commands from Netty threads are queued and applied only on
  that thread at a tick boundary.
- Snapshots are protobuf only. No JSON and no Java serialization on the game tick.
- Determinism is required for world generation and procedural character configs
  (`SplitMix64`, seeded from the session seed and the player id/name), not for the
  movement tick.

### Debug mode (no player damage)

Sessions can be created in a debug mode (a per-session flag, set at creation
time). In a debug session the player is immune to incoming damage:

- Damage is still computed exactly as in a normal session — the same hit
  resolution, the same damage numbers, the same knockback impulse — but the
  computed damage is **not deducted** from the player's health.
- Impulse (knockback, force application) works exactly as usual: a hit still
  pushes the body even though it does not cost health. The simulation must not
  branch the physics, only the health subtraction.
- Debug mode is session-scoped so an organiser can run a match against real
  threats without watching players melt; it is a server-side flag, not a client
  cheat. It is disabled in a normal session and never shows up on the wire as a
  player property.

## World and navigation (Stage 2)

- The world is an endless row of 32-tile sections, generated on demand from one
  integer seed. Only `PREGENERATION_DEPTH` sections on each side of the focus are
  kept, so the window slides instead of growing.
- Tile flags are `AIR`, `SOLID`, `ONE_WAY`, `BREAKABLE`, `RIPPABLE`. `solid()`
  covers every non-air flag, so a barrier blocks a body exactly like rock until it
  is removed; `supports()` is only `SOLID`/`ONE_WAY`, so a barrier is not a
  surface to stand on.
- Nav edge kinds are fixed: `NONE`, `CLIMB`, `SWARM_ONLY`, `JUMP`, `TELEPORT`,
  `BREAK`, `RIP`. The ordinal is the wire/byte form.
- `NONE`, `CLIMB`, `SWARM_ONLY` and `JUMP` are produced by generation.
  `BREAK`, `RIP` and `TELEPORT` are authored: base generation must not emit them.
  A barrier that fills a passage becomes a `BREAK`/`RIP` edge only for the body
  class that can remove it, and no edge at all for every other class.
- Teleport pads are session state, not tiles (`World.linkTeleport`), because they
  belong to the entity that dropped them. Registering a pad invalidates only the
  two affected columns' cached edges.
- A local tile edit or pad registration invalidates edges per column and never
  rebuilds the whole graph; `World.navBuilds()` counts full builds and must stay
  at one for a local edit.
- `Mobility` is the only per-class filter: `LIGHT`/`HEAVY` jump or climb,
  `SWARM` fits a one-tile passage, `MECH` breaks, `XENOS` rips, `TELEPORTER`
  blinks. Path queries take a mobility, so an AI cannot plan an edge its body
  cannot cross, and every step re-checks the edge against the live tiles.
- `WorldDebug.render` is the debug view: tile grid with a glyph per flag, the
  reachability of one column per mobility class with the blocking reason, and the
  outgoing edges of that column. Tests compare it against `NavGraph` itself.

## Entity lifecycle

`ALIVE -> VAULT -> ALIVE`, `ALIVE -> DOWNED -> CORPSE`, `CORPSE -> pool`.

- `ALIVE`: normal control and collision.
- `VAULT`: committed ledge traversal; the entity stays vulnerable and cannot
  attack until it returns to `ALIVE`.
- `DOWNED`: no control, still occupies its slot, can be revived.
- `CORPSE`: no control, no collision with players, still rendered; returning the
  entity to the pool resets every field.

## Wave director and difficulty (Stage 12)

The wave director owns the pacing of enemy spawns and consumes the validated
wave queue (`server/src/main/resources/waves/`). Deaths feed back into its
budget:

- A player death **lowers** the director's budget for the current game, so the
  match softens after a loss and becomes easier to survive, not harder.
- The budget then **recovers gradually** as the remaining waves are cleared —
  clearing waves is what keeps a long game threatening. A player death is a way
  to *extend* a match, not a fail state and not a snowball against the team.
- A **new player joining does not raise the budget immediately**. The budget
  reacts to wave progress (and deaths) only, so an influx of players is never
  the same lever as survival progress.
- The session keeps two counters for the whole game, reset only with the
  session and surfaced to the client (HUD/reporting): the number of **fallen
  players** and the number of **defeated enemies**. They are plain session
  state, not world state.
- The budget numbers themselves (base budget, per-death discount, per-wave
  gain, cap) are data: they land in `protocol/game_constants.json` /
  `game/content/` when the director is accepted. The policy above is fixed
  (TBD-3).

## Player archetypes (Stage 9)

The six archetypes are data: `game/content/player/archetype_*.yaml` carries the
mechanic flags and `protocol/game_constants.json` exports the id list and
weights. The active archetype (the one build.yaml enables) is the only one fully
validated; the other five stay `status: pending` until their A-D sheets land,
but every shipped archetype id must be exported as a contract id (TBD-9), so no
file drifts unlisted.

Archetype weights (`archetype_weights_permille`, sum 1000):

| Archetype | Weight | Feel |
|---|---|---|
| desantnik | 300 | all-rounder: crouch, two-handed and one-handed melee/ranged, shields |
| rancevik | 240 | jetpacker: vertical burst, fuel refills only on the ground, **dual-only** (never a two-handed weapon) |
| terminator | 140 | heavy: slow (`BASE_MOVE_TERMINATOR_PERMILLE` 550), tough (`TERMINATOR_HEALTH` 180), **teleport replaces jump**, big-weapon category, optional power field or rocket pod |
| bibliarius | 120 | v1 profile: a single one-handed ranged weapon |
| tehdesantnik | 120 | v1 profile: a single one-handed ranged weapon |
| medik | 80 | v1 profile: a single one-handed ranged weapon |

Loadout rules that the generator and the validator both enforce:

- A two-handed weapon occupies both slots; a `dual-only` (rancevik) or
  `oneHandedRangedOnly` (specialist) must never lead with one.
- A shield never shares a hand with another shield; a jetpacker never leads
  with one.
- The terminator's `heavy` flag slows movement and raises health; its jump
  input is a short blink (`TELEPORT_RANGE_PX` / `TELEPORT_COOLDOWN_TICKS`) that
  never leaves the ground, then cools down.

Magazine mechanic (ranged weapons): every ranged weapon carries a magazine
(`magazine.capacity`) and a reload window (`magazine.reload_ticks`). Total ammo
is unlimited — only the burst between reloads is capped. While a channel is
reloading it cannot fire; the reload counts down every tick and refills the
magazine when it finishes. `WeaponProfile.magazineCapacity`/`reloadTicks`
mirror the yaml values for the part id each config carries.

Terminator power field (`power_field` loadout option): absorbs a fixed
`POWER_FIELD_ABSORB` damage per hit; when a single hit exceeds the cap the field
drops off-line for `POWER_FIELD_OFF_TICKS` and the overflow reaches health. A
hit within the cap costs nothing.

## Projectiles (ranged ammunition)

A projectile is the delivery entity a ranged weapon spawns when an aimed shot
resolves at the muzzle. It is a short-lived entity on the same 30 Hz tick loop as
the players: it obeys the same snapshot and budget rules, is born at `ALIVE`, and
is recycled the moment it hits a solid, reaches its `range`, or falls below
ground. The projectile *type* is the only thing code knows about ammunition —
never an ammo id (§13). The committed types are the `projectile_types` list in
`protocol/game_constants.json` (and `GameConstants.PROJECTILE_TYPES`).

A weapon's projectile type is loadout data (a `projectile:` field on the weapon
record): adding a weapon is data, adding a projectile *type* is a code and
contract change. The code implements the behaviours below per type; an unknown
type is a build error, so the loader fails fast.

### Behaviour (what the simulation must do)

- **`bullet`** — a kinematic, gravity-free point expressed as a tracer. Spawned
  at the muzzle, it moves along the shot direction at `PROJECTILE_SPEED_BULLET`
  and resolves its first solid intersection exactly once per tick. It deals its
  damage to the hit target and is recycled; it pierces nothing. Because it is
  resolved by the same entity-spawn code path as the others, it lives on the
  snapshot like any entity, but its *rendering* is a client-drawn line, not a
  sprite.
- **`plasma`** — a visible, animated sprite projectile of radius
  `PROJECTILE_RADIUS_PLASMA`. Spawned at the muzzle, it travels at
  `PROJECTILE_SPEED_PLASMA` on a straight line with the world's gravity applied
  (a shallow lob), and is subject to collision with solids each tick. On impact
  with a target it applies its damage and spawns the `plasma` impact flash; on a
  solid it is consumed by the flash. It is a real moving entity: it can be seen,
  dodged and out-run.
- **`laser`** — a hitscan whose whole range is resolved in the single tick it is
  fired. The server casts once along the shot direction to the first solid or
  the weapon `range`, records the endpoint, applies damage to the first target
  hit, spawns the `laser` impact flash at the endpoint, and the projectile is
  already gone by the next tick. There is never a travelling laser entity: the
  client renders the hit as a full-length beam for a few frames because the
  event carries the muzzle and endpoint.
- **`rocket`** — a slow, self-accelerating projectile with an afterburner trail.
  It spawns at the muzzle with a low forward speed, gains speed each tick up to
  `PROJECTILE_SPEED_MAX_ROCKET`, and is unaffected by gravity until impact.
  On first solid or target contact it detonates: it applies splash damage to
  every entity within `PROJECTILE_SPLASH_ROCKET` of the burst and spawns the
  `rocket` explosion flash. It is the first type with an *area* effect.
- **`grenade`** — a gravity-affected, ballistic projectile that loops in an arc.
  It spawns with an upward impulse (`PROJECTILE_V0_GRENADE`) and full gravity, so
  it rises and falls; it bounces off solids once per tick, losing
  `PROJECTILE_BOUNCE_GRENADE` of its vertical speed, and detonates either on its
  fuse expiring (`PROJECTILE_FUSE_GRENADE` ticks) or at its first target/solid
  contact, whichever comes first. Detonation is the same area blast as `rocket`
  (splash within `PROJECTILE_SPLASH_GRENADE`). It does not pierce.
- **`pellet`** — a hitscan *spread fan* fired in place of one aimed shot when a
  weapon says so. The single trigger spawns `PROJECTILE_PELLETS` traces inside a
  cone of half-angle `PROJECTILE_SPREAD_PELLET`, each resolved like `bullet`
  (cast to first target/solid or `range`) in the same tick. Each pellet applies
  its own damage and no pellet pierces. Rendering is a cone of short tracers and
  one muzzle flash; the pellets themselves are never separate animated sprites.
- **`droplet`** — a short-range, gravity-affected liquid projectile
  (flamethrower). It spawns at the muzzle with an outward impulse and full
  gravity, so it arcs and falls to the ground within a few ticks. On first solid
  contact it is consumed and its damage applied once at the contact point; it
  does not pierce and spawns no flash — a small ember can be drawn where it
  lands. Because it lives very few ticks, it is resolved with the same
  entity-sim collision as `plasma` but is smaller and non-lobed.

| Type | Falloff of range | Physics on path | Area | Rendering primitive |
|---|---|---|---|---|
| `bullet` | instant cast, `range` | none | single target | tracer line |
| `plasma` | travelled distance, `range` | gravity (shallow lob) | single target | animated sprite |
| `laser` | instant cast, `range` | none | single target | full-length beam |
| `rocket` | travelled distance, `range` | self-accel, no gravity | splash | sprite + trail |
| `grenade` | flight time, fuse/bounce | gravity arc + bounce | splash | sprite + arc trace |
| `pellet` | instant cast per pellet, `range` | none | single target each | tracer cone |
| `droplet` | travelled distance, short | gravity arc | contact point | small sprite, no flash |

All of them must obey the shared budget and snapshot rules: a spawn costs one
entity slot, a projectile lives at most `PROJECTILE_MAX_AGE_TICKS`, and the
splash/each-pellet cases must resolve within the same tick or the accumulated
work is a FAIL of the tick budget test.

### Numbered values (in `protocol/game_constants.json`)

`PROJECTILE_SPEED_BULLET`, `PROJECTILE_SPEED_PLASMA`, `PROJECTILE_RADIUS_PLASMA`,
`PROJECTILE_SPEED_MAX_ROCKET`, `PROJECTILE_SPLASH_ROCKET`, `PROJECTILE_V0_GRENADE`,
`PROJECTILE_BOUNCE_GRENADE`, `PROJECTILE_FUSE_GRENADE`, `PROJECTILE_SPLASH_GRENADE`,
`PROJECTILE_PELLETS`, `PROJECTILE_SPREAD_PELLET`, `PROJECTILE_MAX_AGE_TICKS`.

### Sprite requirements (only where a type needs art)

> Prototyping note: the art described below is not final. Until real sprites
> ship, `generate_projectiles.py` produces minimal geometric placeholders for
> the art-needing types under `assets/fallback/projectiles/` (parts, atlas,
> manifest, palettes). The placeholder generator follows the same asset rules,
> so the art can be swapped into place without touching the manifest contract.

- **`bullet`** — no sprite at all. The client synthesises the 1 px tracer from
  geometry; no asset is generated and no palette entry is consumed.
- **`plasma`** — one animated sprite required: a small ball, up to
  `PROJECTILE_RADIUS_PLASMA` px, with a 4-frame loop that pulses scale, brightness
  or hue. It must be a single 5-colour role palette (outline/shadow/base/accent/
  highlight), with the core a bright accent and the rim the lighter highlight, so
  it reads as energy at game scale. It is drawn centred on the entity position
  and must be bilaterally symmetric so mirroring does not distort it.
- **`laser`** — no sprite for the beam itself. The beam is drawn as a straight
  line through the muzzle and endpoint; a 4-frame impact-flash sprite at the
  endpoint is required (a small starburst, same palette rules). The beam's colour
  is taken from the firing weapon's palette accent.
- **`rocket`** — one animated sprite required: a small procedural missile, up to
  12 px, with a 4-frame afterburner flicker at its tail. Same single-palette
  rule. Its flight axis is the velocity axis, so the sprite must be authored
  facing right on the +x axis.
- **`grenade`** — one small static sprite required (an 8 px rounded capsule) and
  a 4-frame detonation flash. The static sprite can be a single frame that the
  client re-uses while airborne; no walk cycle.
- **`pellet`** — no dedicated pellet sprites; a pellet is drawn as a short tracer
  just like `bullet`, and the same packed muzzle flash is reused. Each pellet
  shares the weapon palette accent.
- **`droplet`** — one small static sprite required (2–3 px) plus an optional 4-frame
  landing ember. It must not read as a body/corpse silhouette; it is a decal, not
  an entity shape, so no solidity/hole rule applies.

Every generated projectile sprite follows the same asset contract as a weapon
part: role indices until the final `role_to_rgba`, no anti-aliasing, at most 5
colours per file, and the per-scheme palettes in `assets/palettes.json`. Art for
a type lives under the projectile type's directory and is checked into the
manifest like any part; a type listed here but missing its required sprite is a
FAIL in the validator, while a `pellet`/`bullet`/`laser` (which need no sprite)
must not be asked for one.

## Session rules

- At most 4 active players per session; a fifth join is rejected with
  `SESSION_FULL` (HTTP 409).
- A join returns a technical token; the WebSocket handshake validates it before
  the upgrade completes, so an unauthenticated socket never exists. Tokens are
  single-use and expire after `ATTACH_TIMEOUT_MS`.
- Names must be 1..24 characters after trimming; duplicates are rejected with
  `NAME_TAKEN` (HTTP 409). No registration, no persistence.
- Spawn points are `spawnX(slot + 1)`, spaced `SPAWN_SPACING_PX` apart, so a late
  joiner never spawns inside an occupied slot.
- When the last player leaves, the world stops permanently: the session is not
  recycled, its status stays readable as `STOPPED`, and any further join is
  rejected with `SESSION_CLOSED`. A fresh world requires a new session id.
- A late joiner receives the session seed, the full character config and the
  current tick inside the welcome message, followed by an immediate full snapshot.
- **Debug mode** (Stage 9, session flag): the player takes no damage. Everything
  is computed normally — projectiles spawn and travel, enemy logic runs, the
  health pool exists — but damage application to a debug-immune player is a no-op
  (the player can still fall into a pit and be repositioned, matching normal
  world rules unless a debug-specific respawn is also on). It is a debug/test
  convenience, never a shipped toggle, and it is not emitted over the wire as a
  gameplay rule; the client reads it only for HUD/overlay labelling.

## Assets

The sprite generators predate this contract and are treated as a prototype, not
as final game art. Two discrepancies are resolved here instead of by rebuilding
the assets:

1. **Race id `hive` vs directory `swarm`.** The spec race is `hive`; `swarm` is a
   unit category. The generated directory keeps the historical name so existing
   frames stay byte-identical, and `contracts/asset_alias.json` maps the spec id
   `hive` to the asset directory `swarm`. Game code must use `hive`; only asset
   paths use `swarm`.
2. **No whole-tree atlas.** The old procedural atlas and the modular player
   tree (`assets/formal/sprites/`, `assets/formal/player/`) were removed as
   artifacts of an experiment. Art is organised per sheet: parade enemy sheets
   under `assets/formal/enemies/{race-dir}/{role}/`, FX under
   `assets/formal/fx/{effect}/`, and the shipped player/projectiles/tiles under
   `assets/fallback/`. `game/content/assets.yaml` is the single registry of what
   ships; `game/asset_board.py` resolves and bakes it into
   `assets/baked_manifest.json` for the server, so there is no separate manual
   atlas step.

## Fallback assets (geometric stand-ins)

Until real art lands for a role, a frame slot or the player's A-D sheets, the
content tree is wired to geometric fallbacks generated by the same role-mask
rules (no AA, ≤5 colours per part, deterministic).

- `assets/fallback/enemies/<race-dir>/<role>/` — one directory per enemy role
  (`generate_enemy_fallbacks.py`). Every role ships `parts/`, `palette.json`,
  `anchors.json`, `report.csv` and `preview.png` in the same sheet format as the
  pipelines, so a role yaml can point `sprites.parts_dir` at it verbatim.
  Roles that carry no equipment (`runner`, `flyer`) declare `equipment: none`
  and an empty `combos: []` list, which the validator accepts instead of
  requiring a helmet+weapon combo.
- `assets/fallback/player/` — the player fallback (`generate_player_fallbacks.py`):
  18 frame PNGs in the 120x140 container, the six weapon-pool parts plus
  torso/helmet/backpack, `manifest_fallback.json` (parts with knots + a `frames`
  mapping of per-frame anchors), `palette.json`, `report.csv`, `preview.png`.
  `archetype_desantnik.yaml` names it via `sprites.fallback_dir` /
  `sprites.fallback_manifest`, and while `status: pending` the validator checks
  it without flipping the build PACKABLE (TBD-10 still requires the real sheets).
  The former formal/player tree (`generate_players.py`, the modular A-D sheet
  parts + `manifest_players.json`) was removed as an artifact of an old experiment,
  so this fallback set is the *only* player art until TBD-10.

## Sprites

The anchor file the sheet pipeline produces (`anchors_proposal.json`, then the
approved `anchors.json`) is slim by design: it stores only the coordinates a
human reviews or edits, and all derived geometry is recomputed from the parts
when the file is read back.

- Per body frame: the head centre and the item anchor.
- Per weapon: the grip and the fore-end (the shot spawn point).
- Per helmet: the anchor point on the helmet itself that must land on the
  body's head centre. The pipeline offers the rim centre as the default (that
  reproduces the historical seating), but asymmetric helmets — a crest, a visor,
  spikes — shift this anchor in the approved file, because the geometric centre
  of the helmet image is not always the correct attachment point. The assembler
  places the helmet so this anchor coincides with the head centre and never
  nudges it silently.

Silhouette solidity: a body, corpse or helmet must never contain a transparent
island fully enclosed by ink. Block-majority downscale can drop a 1-3 px
interior pixel, so the pipeline repaints such islands with the modal boundary
colour (which is already on the role palette — no new colour appears) at the
downscale stage. Phase B re-checks the approved parts: a hole left in a
body/corpse/helmet is a FAIL (a hand edit punched through the shape), while an
item with an opening stays a WARN because openings there (trigger guard, chain
links) are intentional.

## Audio (Stage 10.5)

Audio is presentation only: it consumes the server event stream and client
state, and it never feeds the simulation, the input sampler or the wire.

- **One event source.** The client decodes `EventBatch` once in `main.js` and
  hands each event to `Hud.consumeEvent()`. The audio bus is a second consumer
  of that same array, not a second decoder, so HUD and sound can never disagree
  about an event.
- **Gesture-gated context.** `AudioContext` is created or resumed only from the
  existing join-button click in `index.html`; until then the bus is inert. A
  missing or blocked `AudioContext` (headless client, server tests) makes the
  bus a no-op instead of an error.
- **Event → sound ids.** Every `GameEvent.kind` maps to a sound id or to an
  explicit "silent" decision. `EVENT_SHOT_FIRED` and `EVENT_MELEE_HIT` are
  rate-limited (cooldown plus priority) because they fire many times per
  second; `PLAYER_JOINED`, `PLAYER_LEFT`, `WORLD_STARTED`, `WORLD_STOPPED`,
  `PLAYER_DIED`, `PROP_BROKEN`, `PROJECTILE_IMPACT`, `EXPLOSION` and
  `ENEMY_DIED` are one-shot.
- **Spatialisation.** A sound with a world position is panned and attenuated by
  its offset from the camera centre and by distance; a sound without a position
  (world start/stop, player join/leave) plays centred.
- **Buses and budget.** Master gain feeds three category gains (`sfx`, `ui`,
  `music`). A fixed voice cap with priority-based stealing bounds the mix; no
  Web Audio node is allocated per tick and no sound work runs inside the 30 Hz
  input sampler.
- **Asset tiering.** Sound ids are declared in `game/content/assets.yaml` as a
  formal/fallback pair like every other asset. The fallback is a procedural
  synthesis (oscillator or noise burst), so a missing formal file degrades the
  sound instead of failing the build; the board reports the tier in
  `baked_manifest.json` and the client reads it like the art tiers.
- **Mix values are data.** Master and category gains, the voice cap, per-event
  cooldowns and the attenuation curve live in `protocol/game_constants.json`
  (mirrored in `GameConstants.java`), never in `audio.js`. Until they are fixed
  they stay in `contracts/TBD.md` (TBD-18).
- **Scope.** R1 ships event SFX only. Music and adaptive layers are deferred
  (TBD-19) and do not block R1.

## Content configuration (§13)

- What ships is decided by `game/content/`: `build.yaml` names the enabled races,
  roles, player archetype and loadouts; one yaml per race and per role carries the
  behaviour class, stats and asset paths; `player/weapons.yaml` is the weapon pool.
- The game code knows only the abstract mechanics (`ranged`, `melee`, `bash`,
  `dual_wield`, `support`) and the abstract grips/anchors. No race, role, weapon
  or part id may appear in code — a new instance of an existing mechanic is data,
  a new mechanic is a code change.
- `game/content/validator.py` runs before packing and is the only place that
  "knows about" content: FAIL stops the build, WARN is printed into
  `build_report.csv` for a human. Anything loaded at runtime without passing the
  validator is a build error, so the loader fails fast on a missing id.
- The validator also cross-checks every enabled race, role and weapon part id
  against `protocol/game_constants.json`. The config is the single source of
  truth: ids and values live in `game/content/` + `game_constants.json` as data,
  the backend reads them and hands them to the client over the wire, and Java
  code keeps no content-id literals (TBD-9). Stage 9 exports the full
  six-archetype set (`player_archetypes`), so no shipped archetype id drifts as
  an unlisted floor; the residual Java literals in `ConfigFactory`/`WeaponProfile`
  are WARN-only until they move behind config-driven loaders.
- The §13 separation itself is checked, not assumed: `check_code_separation()`
  scans the Java sources for string literals that equal a content id — races,
  roles, archetype ids, player weapon ids and parts, and enemy helmet/weapon part
  ids from `sprites.combos`. Comments are stripped first, so prose about a race
  is fine; an actual literal is a WARN naming the file, line and id.
- `stats` follow the mechanic, not one fixed key list: `ranged`/`dual_wield` need
  `fire_rate`, `melee`/`bash` do not, and `support` declares no `damage`. A new
  role therefore needs no invented numbers — that is what makes "new instance =
  data only" true in practice.
- A `ranged` role carries a random shot type: its weapon draws one projectile
  from the `projectiles` pool on the role record (a list of `projectile_types`
  ids) for every shot — never a hard-coded type. The `projectile_damage` field
  must stay well below the player's base health (`base_health = 100` in
  `game_constants.json`), so ranged enemies chip rather than one-shot; the
  validator FAILs a pool entry that is not a protocol projectile id or a damage
  at or above base health. A role that omits both fields defaults to the
  standard pool (`bullet`, `plasma`, `laser`) and a chipping `6` damage.
- A `heavy` is a melee-with-area role. Its behaviour stays `melee` (the code
  knows no extra mechanic); the area property is data: `area_melee: true`
  plus `area_radius_px` (default 48 px, ~1.5 tiles) tells the simulation to
  damage every body in the arc, not just the one in front of the fist. The
  validator FAILs a `heavy` role without `area_melee: true`.
- Every key of `build.yaml` except `races_enabled` and `archetype` is optional;
  an omitted `roles_enabled` enables all roles the race ships, and only an
  explicitly empty list is a FAIL.
- A missing anchor is a FAIL for a frame an enabled loadout actually plays (its
  grip frames plus its attack frames). Frames declared in `sprites.bodies` but
  not reached by any enabled kit may lack an anchor and only WARN, which lets the
  full 18-frame player contract be listed before every kit is enabled.
- The helmet seam is judged by the pipeline's acceptance rule (§12.3): the rim is
  wider than the shoulders, so a crouch joins ~67 % of it. A frame is a seam
  break only below 50 % joined or with a gap of 2 px under the rim; the accepted
  slope contact is reported as PASS with the frames named.
- `build_report.csv` is generated output and is not a source of truth.

## Open decisions

Values that are not fixed yet are tracked in `contracts/TBD.md` with an owner and
the stage where they block work, as required by Stage 0.

## Performance bench

Reference bench for the tick budget: desktop Chrome/Firefox on a 4-core CPU,
integrated GPU, 1920x1080, network profile 80 ms RTT with 20 ms jitter. Server
measurements use `TickMetrics` (p99 tick duration, late ticks) and
`TickAllocationTest` for the allocation profile.
