# Stage 1 handover

## Changed contracts

- `protocol/game_constants.json` — added `archetype_weights_permille`
  (`desantnik 600 / rancevik 400`), mirroring the Stage 1 generation weights that
  were previously a literal `60` inside `ConfigFactory`.
- `server/.../GameConstants.java` — added `DESANTNIK_WEIGHT_PERMILLE`.
  `ConfigFactory` now draws the archetype from this constant instead of a magic
  number, so the weights live in the contract.
- `server/.../session/Session.java` — added a package-private `ownerThread()`
  accessor used only by diagnostics and the allocation profile.
- No wire-format change: `game.proto` and `FrameEncoder` field numbers are
  untouched, so a client built against the previous build still decodes.

## Verification commands

```bash
cd /workspace/project/server && mvn -o test          # 50 tests
cd /workspace/project && python3 verify_assets.py    # independent asset check
```

## Results

- `mvn -o test`: 50 tests, 0 failures, 0 errors, `BUILD SUCCESS`.
- `verify_assets.py`: PASS, 0 problems. Now also covers the player-parts atlas
  (23 parts, 512x244, 2 px padding, 6 schemes / 29 colours) and cross-checks
  race, role, weapon and sprite-part ids against `protocol/game_constants.json`
  through `contracts/asset_alias.json`.

## Stage 1 acceptance evidence

| Criterion | Test |
|---|---|
| Four clients join and leave without a world restart | `SessionTest.fourPlayersJoinAndLeaveWithoutRestart`, `ServerIntegrationTest.createJoinAndPlay` |
| A late joiner gets seed, full config and a consistent snapshot | `SessionTest.lateJoinGetsSeedConfigAndConsistentSnapshot`, `ServerIntegrationTest` |
| The world stops after the last player and is not recycled | `SessionTest.fourPlayersJoinAndLeaveWithoutRestart`, `ServerIntegrationTest.lastPlayerLeavingStopsTheWorld` |
| No JSON or Java serialization on the tick | `TickPathPurityTest` (source) and `CompiledTickPathTest` (bytecode constant pool) |
| No session state read or written off the Netty threads | `SessionConcurrencyTest`, `SessionTickBudgetTest.lifecycleRequestsAreOnlyAppliedByTheSessionThread` |
| No application allocation in the hot tick after warmup | `TickAllocationTest` (simulation + delta encoding), `SessionTickBudgetTest` (real session loop, 4 clients) |
| The server holds the tick period under the baseline load | `SessionLoadTest` (4 clients at 30 Hz, p99 duration < 33 ms, 0 late ticks) |

## Remaining constraints

- `Simulation` implements movement only; combat, damage and death are later
  stages, so `EntityStateCode` values above `ALIVE` are defined but unused.
- `World.generate` is a single flat platform layout, not the sectioned infinite
  world of Stage 2. It is deterministic and hashed, which is what Stage 1 needs.
- `FULL_SNAPSHOT_INTERVAL_TICKS = 150` (5 s at 30 Hz) is a provisional resync
  interval; it is not yet tuned against a real client's packet loss.
- `TBD-1`, `TBD-2` and `TBD-4` (camera, catch-up, zoom) still block Stage 9
  acceptance (all still open/provisional); `TBD-3` (death/director) is since
  resolved and recorded in `CONTRACTS.md` §Wave director and difficulty. `TBD-5`
  (unified atlas) blocks the Stage 3 client build step.
- The allocation bound is 64 bytes/tick, measured on this container. It is a
  regression guard, not a hardware claim.
