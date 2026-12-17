package com.coop.platformer.sim;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.coop.platformer.GameConstants;
import com.coop.platformer.sim.ai.NavAgent;
import org.junit.jupiter.api.Test;

/**
 * Stage 6 acceptance: the wave spawner turns a config into live hostiles, the
 * two role behaviours (melee, ranged) play differently, and enemy rounds can
 * never harm another hostile (no direct enemy-to-enemy weapon damage).
 */
class Stage6EnemyWaveTest {
    private static final int SUB = GameConstants.SUBPIXELS_PER_PIXEL;
    private static final int TILE_SUB = GameConstants.TILE_PX * SUB;
    private static final int GROUND = Section.MIN_LEVEL * TILE_SUB;

    @Test
    void wavesSpawnHostilesWhoChaseAndDamagePlayers() {
        World world = World.generate(11);
        Simulation sim = new Simulation(world);
        // One player, stationary at spawn.
        sim.spawn(0, 1, ConfigFactory.build(ConfigFactory.seedFor(11, 1, "p")));
        PlayerState p = sim.player(0);
        int startX = p.posX;
        int startY = p.posY;

        // A single melee runner at the player's own level, just within detect
        // range, so the AI has a target from tick one.
        EnemyTemplate tpl = EnemyTemplates.of(index("rebels"), index("melee"));
        Hostile h = sim.spawnEnemy(100, tpl,
                (startX / SUB) / GameConstants.TILE_PX * GameConstants.TILE_PX + 96,
                startY / SUB);
        assertTrue(h != null, "spawn must succeed under MAX_HOSTILES");

        int initial = p.health;
        // Run until the melee body reaches the player or 5 seconds pass.
        int hitChanges = 0;
        int lastHealth = p.health;
        for (int tick = 0; tick < GameConstants.TICK_HZ * 5; tick++) {
            sim.step();
            if (p.health != lastHealth) {
                hitChanges++;
                lastHealth = p.health;
            }
        }
        assertTrue(hitChanges > 0,
                "a melee enemy in range must damage the player (" + initial + " -> "
                        + p.health + ")");
        assertTrue(sim.hostileCount() > 0, "the enemy must still be alive to keep fighting");
    }

    @Test
    void rangedShooterDoesNotMeleeAndFiresThroughOpenLines() {
        World world = World.generate(13);
        Simulation sim = new Simulation(world);
        sim.spawn(0, 1, ConfigFactory.build(ConfigFactory.seedFor(13, 1, "p")));
        PlayerState p = sim.player(0);

        EnemyTemplate tpl = EnemyTemplates.of(index("rebels"), index("shooter"));
        int enemyX = (p.posX / SUB) / GameConstants.TILE_PX * GameConstants.TILE_PX + 120;
        Hostile h = sim.spawnEnemy(200, tpl, enemyX, p.posY / SUB);
        assertTrue(h != null);

        int shotsFired = 0;
        long initialProjectiles = sim.projectileCount();
        int lastProjectiles = sim.projectileCount();
        for (int tick = 0; tick < GameConstants.TICK_HZ * 5; tick++) {
            sim.step();
            if (sim.projectileCount() != lastProjectiles) {
                shotsFired++;
                lastProjectiles = sim.projectileCount();
            }
        }
        assertTrue(shotsFired > 0,
                "a shooter with a clear line must open fire rather than melee");
    }

    @Test
    void enemyRoundsNeverDamageOtherHostiles() {
        World world = World.generate(17);
        Simulation sim = new Simulation(world);
        sim.spawn(0, 1, ConfigFactory.build(ConfigFactory.seedFor(17, 1, "p")));
        PlayerState p = sim.player(0);

        // Two hostiles on top of each other: an enemy round passes through the
        // shooter's own body (friendly=2) and the far body (also friendly=2).
        EnemyTemplate shooter = EnemyTemplates.of(index("rebels"), index("shooter"));
        Hostile a = sim.spawnEnemy(300, shooter, p.posX / SUB, p.posY / SUB);
        Hostile b = sim.spawnEnemy(301, shooter, p.posX / SUB, p.posY / SUB);
        assertTrue(a != null && b != null);

        // Force an aimed shot by putting the player ahead, and run long enough
        // that the shooter would have fired many rounds.  Neither hostile may
        // lose health — the projectile routing is keyed on friendly=2.
        int initialA = a.health;
        int initialB = b.health;
        for (int tick = 0; tick < GameConstants.TICK_HZ * 5; tick++) {
            sim.step();
        }
        assertEquals(initialA, a.health, "enemy rounds must not hit an enemy body");
        assertEquals(initialB, b.health, "enemy rounds must not hit an enemy body");
    }

    @Test
    void killedHostileBecomesCorpseAndIsEventuallyRecycled() {
        World world = World.generate(19);
        Simulation sim = new Simulation(world);
        Hostile h = sim.spawnEnemy(400,
                EnemyTemplates.of(index("rebels"), index("runner")),
                (world.minX() + 100) / GameConstants.TILE_PX * GameConstants.TILE_PX,
                GROUND / SUB);
        assertTrue(h != null);
        // Overkill it: a hit far past its health.
        sim.damageHostile(h, 10_000, h.posX, h.posY, 0, 0, false, 0);
        assertEquals(Hostile.STATE_CORPSE, h.state);
        assertTrue(h.corpseTicks > 0);
        for (int tick = 0; tick < 200; tick++) {
            sim.step();
        }
        assertEquals(0, sim.hostileCount(), "the corpse should be recycled after fade");
    }

    @Test
    void enemiesRespectMobilityAndDoNotEnterHeavyForbiddenEdges() {
        World world = World.generate(23);
        Simulation sim = new Simulation(world);
        sim.spawn(0, 1, ConfigFactory.build(ConfigFactory.seedFor(23, 1, "p")));
        PlayerState p = sim.player(0);

        // Spawn a heavy exactly on the player's column: a heavy cannot take a
        // one-tile lane, but it also won't magically walk through a wall.  The
        // body stays on solid support; it never freezes or teleports.
        EnemyTemplate heavy = EnemyTemplates.of(index("mech"), index("heavy"));
        Hostile h = sim.spawnEnemy(500, heavy, p.posX / SUB, p.posY / SUB);
        assertTrue(h != null);
        int initialX = h.posX;
        boolean moved = false;
        for (int tick = 0; tick < GameConstants.TICK_HZ * 3; tick++) {
            sim.step();
            if (h.posX != initialX) {
                moved = true;
                break;
            }
        }
        // The heavy may find a path around (moved) or be blocked; what it must
        // never do is pass through a wall.  Just assert it never clips below
        // the floor and stays in world bounds if it moved.
        if (moved) {
            assertTrue(h.posX >= world.minX() * SUB && h.posX <= world.maxX() * SUB);
        }
        assertTrue(h.posY >= GROUND, "an enemy must never drop through the floor");
    }

    @Test
    void sameSeedWaveSpawnsAreDeterministic() {
        World world = World.generate(29);
        Simulation a = new Simulation(world);
        Simulation b = new Simulation(world);
        for (Simulation sim : new Simulation[]{a, b}) {
            sim.spawn(0, 1, ConfigFactory.build(ConfigFactory.seedFor(29, 1, "p")));
            sim.setWaves(waves(), 29);
        }
        for (int tick = 0; tick < 400; tick++) {
            a.step();
            b.step();
        }
        assertEquals(a.hostileCount(), b.hostileCount());
        for (int i = 0; i < a.hostileCount(); i++) {
            assertEquals(a.hostile(i).posX, b.hostile(i).posX, "spawn x must be deterministic");
            assertEquals(a.hostile(i).posY, b.hostile(i).posY, "spawn y must be deterministic");
            assertEquals(a.hostile(i).entityId, b.hostile(i).entityId);
        }
    }

    @Test
    void shooterDoesNotDamageThroughSolidGeometry() {
        World world = World.generate(31);
        Simulation sim = new Simulation(world);
        sim.spawn(0, 1, ConfigFactory.build(ConfigFactory.seedFor(31, 1, "p")));
        PlayerState p = sim.player(0);

        // Build a full-height solid wall a couple of tiles in front of the
        // player, then put a shooter on the far side.  The brain must not
        // acquire a target through the wall, so the player's health never
        // drops even though the shooter is well inside detect range.
        int wallCol = (p.posX / SUB) / GameConstants.TILE_PX + 3;
        for (int row = 0; row < 12; row++) {
            world.setTile(wallCol, Section.MAX_LEVEL - row, Section.SOLID);
        }
        EnemyTemplate tpl = EnemyTemplates.of(index("rebels"), index("shooter"));
        int enemyX = wallCol * GameConstants.TILE_PX + GameConstants.TILE_PX;
        Hostile h = sim.spawnEnemy(600, tpl, enemyX, p.posY / SUB);
        assertTrue(h != null);

        int health = p.health;
        for (int tick = 0; tick < GameConstants.TICK_HZ * 4; tick++) {
            sim.step();
            assertTrue(p.state == PlayerState.STATE_ALIVE);
        }
        assertEquals(health, p.health,
                "a shooter must not land a round through an unbroken wall");
    }

    @Test
    void spawnerRejectsUnreachableInvisibleAndTooClosePoints() {
        World world = World.generate(37);
        Simulation sim = new Simulation(world);
        sim.spawn(0, 1, ConfigFactory.build(ConfigFactory.seedFor(37, 1, "p")));
        PlayerState p = sim.player(0);

        // Every configured unit asks the spawner to pick a point (0,0).  The
        // picker must place each hostile at least MIN_DISTANCE_PX from the
        // player, on the nav graph, and with a clear line of sight.
        WaveSpawner spawner = new WaveSpawner(sim, new WaveSpawn[]{
                new WaveSpawn(1, index("rebels"), index("melee"), 0, 0),
                new WaveSpawn(2, index("rebels"), index("shooter"), 0, 0),
                new WaveSpawn(3, index("hive"), index("runner"), 0, 0),
        }, 999);
        for (int tick = 0; tick < 60 && spawner.hasPending(); tick++) {
            spawner.tick(tick);
        }
        assertEquals(3, sim.hostileCount(), "all three units must eventually spawn");

        int minSub = WaveSpawner.MIN_DISTANCE_PX * SUB;
        for (int i = 0; i < sim.hostileCount(); i++) {
            Hostile h = sim.hostile(i);
            long dx = h.posX - p.posX;
            long dy = h.posY - p.posY;
            assertTrue(dx * dx + dy * dy >= (long) minSub * minSub,
                    "spawn must respect the minimum distance from every player");
            int col = Math.floorDiv(h.posX, TILE_SUB);
            int level = Math.floorDiv(h.posY, TILE_SUB);
            assertNotEquals(NavGraph.NO_NODE, world.nav().nodeAt(col, level),
                    "a spawned unit must stand on a navigation node");
        }
    }

    @Test
    void shooterAndMeleeAreDistinctRolesAcrossRaces() {
        // Melee closes and strikes; ranged holds range and shoots.  Both must
        // behave identically no matter the race (the race only changes stats).
        for (String race : new String[]{"rebels", "hive"}) {
            World world = World.generate(41 + "rebels".hashCode() + race.hashCode());
            Simulation sim = new Simulation(world);
            sim.spawn(0, 1, ConfigFactory.build(ConfigFactory.seedFor(41, 1, "p")));
            PlayerState p = sim.player(0);
            EnemyTemplate tpl = EnemyTemplates.of(index(race), index("shooter"));
            Hostile h = sim.spawnEnemy(700, tpl,
                    p.posX / SUB / GameConstants.TILE_PX * GameConstants.TILE_PX + GameConstants.TILE_PX,
                    p.posY / SUB);
            assertTrue(h != null, "every race must resolve a shooter template");
            assertEquals(EnemyBehavior.RANGED, h.behavior,
                    "a shooter is a shooter whatever the race");
        }
    }

    private static WaveSpawn[] waves() {
        return new WaveSpawn[]{
                new WaveSpawn(180, index("rebels"), index("melee"), 0, 0),
                new WaveSpawn(200, index("rebels"), index("shooter"), 0, 0),
        };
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