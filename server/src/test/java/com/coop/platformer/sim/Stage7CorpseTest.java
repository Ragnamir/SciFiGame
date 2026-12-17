package com.coop.platformer.sim;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.coop.platformer.GameConstants;
import org.junit.jupiter.api.Test;

/**
 * Stage 7 acceptance: CORPSE is a state of an existing hostile entity, not a
 * new object type.  A corpse preserves its mass and momentum, cannot attack and
 * cannot be damaged, passes projectiles through (Stage 5), reacts to blasts and
 * rams with pure movement, fades oldest-first once the global budget is
 * exceeded, and returns to the hostile pool.  A swarm (hive) corpse fades fast
 * regardless of a player never touching it.
 */
class Stage7CorpseTest {
    private static final int SUB = GameConstants.SUBPIXELS_PER_PIXEL;
    private static final int TILE_SUB = GameConstants.TILE_PX * SUB;
    private static final int GROUND = GameConstants.GROUND_Y;

    @Test
    void corpseTakesNoMoreDamageAndEmitsBlood() {
        World world = World.generate(50);
        Simulation sim = new Simulation(world);
        PlayerState p = sim.player(0);
        Hostile h = sim.spawnHostile(900, p.posX / SUB + 200,
                GROUND, 14, 80, 40, 0);
        sim.damageHostile(h, 10_000, h.posX, h.posY, 0, 0, false, 0);
        assertEquals(Hostile.STATE_CORPSE, h.state, "a dead body is a corpse");
        assertTrue(sim.particleCount() > 0, "a death must emit blood into the unified pool");

        int id = h.entityId;
        int healthAfterDeath = h.health;
        // A dead body must never animate, attack or take further hits, so
        // stepping the tick loop must not move it out of the corpse state nor
        // lower the (already fatal) health.
        for (int i = 0; i < Math.min(10, GameConstants.CORPSE_LINGER_TICKS / 2); i++) {
            sim.step();
            assertEquals(Hostile.STATE_CORPSE, h.state, "a corpse never leaves the corpse state");
            assertEquals(healthAfterDeath, h.health, "a corpse takes no further damage");
        }
        assertEquals(id, h.entityId, "a corpse keeps its entity id");
    }

    @Test
    void airborneKillFallsThenRestsAndShowsStaticFrame() {
        World world = World.generate(60);
        Simulation sim = new Simulation(world);
        Hostile h = sim.spawnEnemy(910,
                EnemyTemplates.of(index("hive"), index("flyer")),
                (world.minX() + 200) / GameConstants.TILE_PX * GameConstants.TILE_PX,
                GROUND / SUB);
        // Push it well into the air and kill it mid-flight.
        h.posY += 6 * TILE_SUB;
        h.ai.grounded = false;
        sim.damageHostile(h, 10_000, h.posX, h.posY, 0, 0, false, 0);
        assertEquals(Hostile.STATE_CORPSE, h.state);
        assertTrue(h.corpseFalling, "a body killed mid-air must start in the fall stage");

        boolean landed = false;
        for (int tick = 0; tick < GameConstants.TICK_HZ * 3; tick++) {
            sim.step();
            if (!h.corpseFalling) {
                landed = true;
                break;
            }
        }
        assertTrue(landed, "an airborne corpse must fall to its resting surface");
        assertFalse(h.corpseFalling, "after landing the fall stage is over");
        assertEquals(Hostile.STATE_CORPSE, h.state);
        assertTrue(h.corpseTicks > 0, "the corpse remains visible while resting");
    }

    @Test
    void corpseReactsToBlastWithMovementButNoDamage() {
        // Flatten a corridor closed by a wall so a rocket detonates beside the
        // corpse and shoves it (movement), without ever damaging it.
        World world = World.generate(70);
        int startCol = world.spawnX(1) / GameConstants.TILE_PX;
        for (int c = startCol; c <= startCol + 12; c++) {
            world.setTile(c, Section.GROUND_ROW, Section.SOLID);
            for (int r = 0; r <= 4; r++) {
                if (world.tile(c, r) != Section.AIR) {
                    world.setTile(c, r, Section.AIR);
                }
            }
        }
        int wallCol = startCol + 8;
        for (int r = 0; r < 6; r++) {
            world.setTile(wallCol, r, Section.SOLID);
        }
        Simulation sim = new Simulation(world);
        // The corpse rests one tile before the wall: well inside the 48 px
        // splash radius of a rocket detonating on the wall.
        int corpseX = wallCol * GameConstants.TILE_PX - 40;
        Hostile h = sim.spawnHostile(920, corpseX, GROUND, 14, 80, 40, 0);
        sim.damageHostile(h, 10_000, h.posX, h.posY, 0, 0, false, 0);
        assertTrue(h.state == Hostile.STATE_CORPSE);
        int afterDeathHealth = h.health;
        // Let any initial slide settle.
        for (int i = 0; i < 20; i++) {
            sim.step();
        }
        int beforeX = h.posX;

        // A rocket fired toward the wall from the open side passes the inert
        // corpse (a corpse never blocks a round), slams into the wall and its
        // blast shoves the corpse — movement without any impact damage.
        sim.launchProjectile(WeaponProfile.TYPE_ROCKET,
                beforeX / SUB - 30, GROUND + 2 * SUB, 22 * SUB, 0, false);
        int guard = GameConstants.TICK_HZ;
        while (sim.projectileCount() > 0 && guard-- > 0) {
            sim.step();
        }
        assertEquals(0, sim.projectileCount(), "the rocket must have detonated");
        assertTrue(h.posX != beforeX, "a close blast must shove the corpse");
        assertEquals(afterDeathHealth, h.health, "a corpse takes no impact damage");
        assertEquals(Hostile.STATE_CORPSE, h.state);
    }

    @Test
    void rammingBodyShovesTheCorpseAlongTheGround() {
        World world = World.generate(75);
        Simulation sim = new Simulation(world);
        int levelX = (world.minX() + 120) / GameConstants.TILE_PX * GameConstants.TILE_PX;
        // A live melee runner (AI present so the tick loop walks its contacts)
        // parked with a corpse lying a few pixels in front of its leading edge.
        Hostile mover = sim.spawnEnemy(940,
                EnemyTemplates.of(index("rebels"), index("runner")),
                levelX, GROUND / SUB);
        Hostile corpse = sim.spawnHostile(941, mover.posX / SUB + 3, GROUND, 14, 80, 40, 0);
        sim.damageHostile(corpse, 500, corpse.posX, corpse.posY, 0, 0, false, 0);
        assertEquals(Hostile.STATE_CORPSE, corpse.state, "the target must be a corpse");
        assertFalse(corpse.corpseFalling, "a grounded corpse is inert until shoved");
        int afterDeathHealth = corpse.health;
        int beforeX = corpse.posX;

        // Give the mover horizontal speed toward the corpse.  With no player in
        // detect range the AI holds position (its route is recomputed elsewhere),
        // so the shove is the only thing that moves the body.
        mover.velX = 3 * SUB;
        boolean moved = false;
        for (int i = 0; i < GameConstants.TICK_HZ; i++) {
            sim.step();
            if (corpse.posX != beforeX) {
                moved = true;
                break;
            }
        }
        assertTrue(moved, "a body ramming a corpse must shove it along the floor");
        assertTrue(corpse.posX > beforeX, "the shove must push the corpse forward");
        assertEquals(afterDeathHealth, corpse.health, "a ram shoves, it never damages");
        assertEquals(Hostile.STATE_CORPSE, corpse.state, "the corpse stays a corpse");
    }

    @Test
    void corpseBudgetFadesOldestFirstAndReturnsToPool() {
        World world = World.generate(80);
        Simulation sim = new Simulation(world);
        int left = world.minX() / GameConstants.TILE_PX * GameConstants.TILE_PX;
        int total = GameConstants.CORPSE_LIMIT + 20;
        assertTrue(total <= GameConstants.MAX_HOSTILES);
        for (int i = 0; i < total; i++) {
            int x = left + (i % 20) * GameConstants.TILE_PX + GameConstants.TILE_PX / 2;
            Hostile h = sim.spawnHostile(1000 + i, x, GROUND, 10, 60, 50, 0);
            sim.damageHostile(h, 500, h.posX, h.posY, 0, 0, false, 0);
            assertEquals(Hostile.STATE_CORPSE, h.state);
        }
        assertEquals(total, sim.corpseCountForTest(), "every kill produced a corpse");

        // Run past the fade window: the overflow must be evicted back to the
        // pool while the entity count converges to the budget.
        for (int i = 0; i < GameConstants.CORPSE_FADE_TICKS + GameConstants.CORPSE_LIMIT + 20;
             i++) {
            sim.step();
        }
        int live = sim.hostileCount();
        assertTrue(live <= GameConstants.CORPSE_LIMIT,
                "corpse budget must bound the entity count (live=" + live
                        + ", cap=" + GameConstants.CORPSE_LIMIT + ")");
        assertTrue(live < total, "the overflow must have been recycled into the pool");
        assertTrue(sim.corpseCountForTest() <= GameConstants.CORPSE_LIMIT,
                "the solid-corpse count must sit under the budget after the eviction");

        Hostile fresh = sim.spawnHostile(9999, left + GameConstants.TILE_PX,
                GROUND, 10, 60, 50, 0);
        assertTrue(fresh != null, "a recycled slot must accept a new spawn");
        assertEquals(Hostile.STATE_ALIVE, fresh.state);
    }

    @Test
    void hiveCorpseFadesFastRegardlessOfBudget() {
        World world = World.generate(90);
        Simulation sim = new Simulation(world);
        Hostile hive = sim.spawnEnemy(950,
                EnemyTemplates.of(index("hive"), index("runner")),
                (world.minX() + 100) / GameConstants.TILE_PX * GameConstants.TILE_PX,
                GROUND / SUB);
        Hostile rebel = sim.spawnEnemy(951,
                EnemyTemplates.of(index("rebels"), index("runner")),
                hive.posX / SUB + 20, GROUND / SUB);
        sim.damageHostile(hive, 10_000, hive.posX, hive.posY, 0, 0, false, 0);
        sim.damageHostile(rebel, 10_000, rebel.posX, rebel.posY, 0, 0, false, 0);
        assertEquals(GameConstants.CORPSE_SWARM_LINGER_TICKS, hive.corpseTicks,
                "a swarm corpse gets the fast-linger budget");
        assertEquals(GameConstants.CORPSE_LINGER_TICKS, rebel.corpseTicks,
                "a normal corpse gets the regular linger budget");

        int hiveGone = -1;
        int rebelGone = -1;
        for (int i = 0; i < GameConstants.CORPSE_LINGER_TICKS
                + GameConstants.CORPSE_FADE_TICKS + 10; i++) {
            sim.step();
            if (hiveGone < 0 && hive.state != Hostile.STATE_CORPSE) {
                hiveGone = i;
            }
            if (rebelGone < 0 && rebel.state != Hostile.STATE_CORPSE) {
                rebelGone = i;
            }
        }
        assertTrue(hiveGone >= 0, "the hive corpse must eventually recycle");
        assertTrue(rebelGone >= 0, "the rebel corpse must eventually recycle");
        assertTrue(hiveGone < rebelGone,
                "the swarm corpse must fade before the normal one (hive=" + hiveGone
                        + " rebel=" + rebelGone + ")");
    }

    @Test
    void corpseKeepsRaceRoleAndStateForTheStaticFrameRenderer() {
        World world = World.generate(100);
        Simulation sim = new Simulation(world);
        Hostile h = sim.spawnEnemy(42,
                EnemyTemplates.of(index("rebels"), index("shooter")),
                (world.minX() + 150) / GameConstants.TILE_PX * GameConstants.TILE_PX,
                GROUND / SUB);
        int id = h.entityId;
        int race = h.raceIndex;
        int role = h.roleIndex;
        sim.damageHostile(h, 500, h.posX, h.posY, 0, 0, false, 0);
        assertEquals(Hostile.STATE_CORPSE, h.state);
        assertEquals(id, h.entityId, "a corpse keeps its entity id");
        assertEquals(race, h.raceIndex, "a corpse keeps its race for the dead frame");
        assertEquals(role, h.roleIndex, "a corpse keeps its role for the dead frame");
        assertEquals("rebels", GameConstants.RACES[h.raceIndex]);
    }

    private static int index(String value) {
        for (int i = 0; i < GameConstants.RACES.length; i++) {
            if (GameConstants.RACES[i].equals(value)) {
                return i;
            }
        }
        for (int i = 0; i < GameConstants.ROLES.length; i++) {
            if (GameConstants.ROLES[i].equals(value)) {
                return i;
            }
        }
        throw new IllegalArgumentException("unknown id " + value);
    }
}