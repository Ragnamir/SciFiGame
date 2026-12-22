# Stage 9 handover — camera, HUD and multiplayer UX

## Current status

Stage 9 camera, HUD and multiplayer UX implementation is in place in the
working tree and the client/server verification suites are green. This handover
is committed together with the Stage 9 changes; asset-pipeline improvements are
explicitly out of scope for this pass.

## Changed contracts and wire format

- `server/src/main/proto/game.proto`
  - `WeaponSlot`: added `magazine_size = 7` and `reload_ticks = 8` so the client
    receives the static magazine shape with the character config.
  - `EntityState`: added `primary_mag = 17`, `primary_mag_reload = 18`,
    `secondary_mag = 19`, `secondary_mag_reload = 20` and `max_health = 21` for
    the live HUD state of a player entity.
- `client/src/gen/game_pb.cjs` — regenerated from `game.proto` with the new
  fields.
- No hidden teleport was introduced for TBD-1; the server still only applies
  legal player inputs.

## Implementation summary

### Client

- `client/src/camera.js`
  - Team-centroid camera target (`planCameraTarget`).
  - Smoothed aim offset toward the averaged attack direction, clamped to
    `AIM_OFFSET_MAX_FRACTION_X/Y` of the half-viewport.
  - Zoom limits: base `1.5` (`CAMERA_ZOOM_BASE`), floor `1.0`
    (`CAMERA_ZOOM_MIN`); world horizontal clamping and root framing.
  - `catchUpDirection` plus stateful `CatchUpAssist` for TBD-1: start/release
    hysteresis (`CATCHUP_MARGIN_PX` / `CATCHUP_RELEASE_PX`), stall guard, and
    no assist for downed or corpse players.
- `client/src/main.js`
  - `Stage9Boot` uses the stateful `CatchUpAssist` and feeds the corrected aim
    and catch-up direction into the input sampler every 30 Hz tick.
- `client/src/hud.js`
  - Roster and self-health scaling use the wire `maxHealth` with `baseHealth`
    fallback.
  - `magazine(config, entity)` renders live rounds and reload countdown from the
    player entity's magazine fields (tick rate configurable via `tickHz`), while
    keeping plain labels for channels without a magazine.
- `client/src/hudview.js`
  - Tracks per-frame static drawables and clears them safely.
  - Passes the live self entity to the magazine readout and colours reloading /
    empty states.

### Server

- `server/src/main/java/com/coop/platformer/wire/FrameEncoder.java`
  - Encodes `max_health` and live primary/secondary magazine fields for
    `KIND_PLAYER`.
  - Writes both fields of a magazine channel whenever that channel has a
    magazine, so delta merges never keep a stale counter.
  - Encodes static `magazine_size` / `reload_ticks` on `WeaponSlot`.
- `server/src/main/java/com/coop/platformer/wire/ProtoMapper.java`
  - Carries magazine shape into `CharacterConfig` responses.
- `server/src/main/java/com/coop/platformer/session/PlayerLink.java`
  - Includes `maxHealth` and magazine state in per-link change detection and
    baseline resets.

## Tests added or updated

- `client/test/camera.test.mjs` — centroid, zoom floor, aim clamp, catch-up
  hysteresis, stall guard and downed/corpse exclusion.
- `client/test/hud.test.mjs` — wire `maxHealth` scaling and live magazine text.
- `server/src/test/java/com/coop/platformer/wire/FrameEncoderTest.java` —
  magazine shape in Welcome, snapshot max health/magazine values, delta on
  max-health change.
- `server/src/test/java/com/coop/platformer/wire/ProtoMapperTest.java` — new
  test for config magazine shape.

## Verification

Run from the repository root / respective project directories:

```bash
cd client && npm test
cd server && mvn -o test -q
```

Results at the time of this handover:

- Client: `90 tests`, `90 pass`, `0 fail`.
- Server: `165 tests`, `0 failures`, `0 errors`, `0 skipped` across 26 surefire
  suites (including session, integration, tick-budget and wire tests).

## Open decisions and remaining constraints

- `TBD-1` (players falling behind the team camera) — resolved as the
  client-side legal-input catch-up assist; no hidden teleport.
- `TBD-2` (all players cannot fit in frame) — resolved as zoom-out to the
  `1.0` floor plus centroid camera and HUD off-screen markers.
- `TBD-4` (base zoom `1.5`) remains provisional until a target-resolution
  playtest, as recorded in `contracts/TBD.md`.
- Final Stage 9 stage-level sign-off / playtest evidence is still the remaining
  acceptance step; functional tests and the live two-player integration test
  are passing.
- Asset pipeline work is intentionally excluded from this pass.
