package com.coop.platformer.sim;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.coop.platformer.GameConstants;
import java.util.List;
import org.junit.jupiter.api.Test;

/**
 * End-to-end Stage 5 acceptance: projectiles spawned from a fire channel reach
 * a hostile, armor drains the penetration reserve (accelerated quenching),
 * corpses pass projectiles through, melee never passes cover and a vaulted
 * attack lands.  The load bench pins the spatial hash: 300 projectiles against
 * 500 hostiles must settle in bounded time without a full pairwise scan.
 */
class Stage5CombatTest {
    private static final int SUB = GameConstants.SUBPIXELS_PER_PIXEL;

    private Simulation sim;
    private Hostile target;

    private void setup() {
        sim = new Simulation(World.generate(5));
        CharacterConfig config = ConfigFactory.build(ConfigFactory.seedFor(5, 1, "p"));
        sim.spawn(0, 1, config);
        // A player whose primary is a pistol fires horizontally.
        // Put a hostile 240 px in front of the muzzle.
        target = sim.spawnHostile(100, sim.player(0).posX / SUB + 240,
                GameConstants.GROUND_Y, 14, 80, 40, 0);
    }

    @Test
    void travellingBulletHitsAndDamagesHostile() {
        setup();
        PlayerState p = sim.player(0);
        // Override the slot to a bolt_pistol primary for a deterministic shot.
        p.primaryId = "bolt_pistol";
        p.primaryDamage = 10;
        p.primaryRatePermille = 1000;
        p.aimX = 1;
        p.aimY = 0;
        int before = target.health;
        for (int i = 0; i < 90 && target.health == before; i++) {
            stepFiring();
        }
        assertTrue(target.health < before, "the bullet must damage the hostile");
        for (int i = 0; i < 200; i++) {
            sim.step();
        }
        assertEquals(0, sim.projectileCount(), "the spent round must leave the pool");
    }

    /** One tick: press fire, step, release fire (so semi resets). */
    private void stepFiring() {
        PlayerState p = sim.player(0);
        sim.applyInput(0, p.lastInputSeq + 1, 1, 0, Simulation.Buttons.FIRE);
        sim.step();
        sim.applyInput(0, p.lastInputSeq + 1, 1, 0, 0);
        sim.step();
    }

    /** Fires in place: the player stands still so a precisely placed target
     * does not drift out of geometry. */
    private void stepFiringStationary() {
        PlayerState p = sim.player(0);
        sim.applyInput(0, p.lastInputSeq + 1, 0, 0, Simulation.Buttons.FIRE);
        sim.step();
        sim.applyInput(0, p.lastInputSeq + 1, 0, 0, 0);
        sim.step();
    }

    @Test
    void armorQuenchesPenetrationAccelerated() {
        setup();
        PlayerState p = sim.player(0);
        p.primaryId = "bolt_pistol";
        p.primaryDamage = 10;
        p.primaryRatePermille = 1000;
        target.armorPermille = 1000; // fully armored
        target.health = 100000;      // survives any number of hits

        // Fire a stream: each hit on an armored body costs 3 penetration, so a
        // 100-reserve round is quenched after ~33 hits and never passes
        // through.  Only mitigated damage lands.
        int before = target.health;
        fireTicks(200);
        int mitigation = GameConstants.ARMOR_MITIGATION_PERMILLE;
        int expectedPerHit = 10 * (1000 - mitigation) / 1000;
        int total = before - target.health;
        int hits = total / expectedPerHit;
        assertTrue(hits >= 20, "armored target must take many mitigated hits, got " + hits);
        assertTrue(hits <= 100 / 3 + 3, "penetration must be quenched by armor, got " + hits
                + " hits from a 100-reserve round");
    }

    @Test
    void corpsesDoNotBlockProjectiles() {
        setup();
        PlayerState p = sim.player(0);
        p.primaryId = "bolt_pistol";
        p.primaryDamage = 100;       // one-shot the first body
        p.primaryRatePermille = 2000; // fire fast enough for two bodies
        p.aimX = 1;
        p.aimY = 0;
        target.health = 20;
        target.massGrams = Integer.MAX_VALUE / 2; // kill in place, no knock-back

        // Fire until the first body dies and becomes a corpse.
        for (int i = 0; i < 120 && target.state != Hostile.STATE_CORPSE; i++) {
            stepFiring();
        }
        assertEquals(Hostile.STATE_CORPSE, target.state, "the first body must die");
        int corpseX = target.posX;

        // A second hostile directly behind the corpse must still be reachable.
        Hostile behind = sim.spawnHostile(101, corpseX / SUB + 80,
                GameConstants.GROUND_Y, 14, 80, 1000, 0);
        behind.massGrams = Integer.MAX_VALUE / 2;
        int before = behind.health;
        for (int i = 0; i < 120 && behind.health == before; i++) {
            stepFiring();
        }
        assertTrue(behind.health < before, "a corpse must not block a later projectile");
    }

    @Test
    void meleeDoesNotHitThroughCover() {
        sim = new Simulation(World.generate(6));
        sim.spawn(0, 1, ConfigFactory.build(ConfigFactory.seedFor(6, 1, "p")));
        PlayerState p = sim.player(0);
        p.primaryId = "sword";
        p.primaryDamage = 22;
        p.primaryRatePermille = 1000;
        p.facing = 1;
        p.aimX = 1;
        p.aimY = 0;
        p.posX = 320 * SUB; // centre of tile 10

        // The target stands 40 px ahead: inside the 48 px melee range on open
        // ground, but the same column is occupied by the wall when it exists.
        Hostile h = sim.spawnHostile(110, 0, GameConstants.GROUND_Y, 14, 80, 400, 0);
        h.posX = p.posX + 40 * SUB;
        h.massGrams = Integer.MAX_VALUE / 2;

        // First confirm the sword connects on open ground.
        int openBefore = h.health;
        fireTicks(40);
        assertTrue(h.health < openBefore, "a sword must hit a body 40 px ahead");

        // Now drop a wall in the tile between muzzle and target centre and
        // confirm the same swing is blocked by cover.
        int wallCol = 11; // x 352..384, the target centre 360 is inside it
        for (int r = 0; r < 3; r++) {
            sim.world().setTile(wallCol, r, Section.SOLID);
        }
        int blockedBefore = h.health;
        fireTicks(40);
        assertEquals(blockedBefore, h.health, "a sword must not reach through a wall");
    }

    @Test
    void attackAfterVaultWorks() {
        World world = World.generate(7);
        int tile = GameConstants.TILE_PX * SUB;
        // Build a flat corridor exactly like the Stage 4 reference: solid floor
        // (generation may cut pits), air above, and a one-tile curb.
        int startCol = world.spawnX(1) / GameConstants.TILE_PX;
        for (int c = startCol; c <= startCol + 12; c++) {
            world.setTile(c, Section.GROUND_ROW, Section.SOLID);
            for (int row = 0; row <= 4; row++) {
                if (world.tile(c, row) != Section.AIR) {
                    world.setTile(c, row, Section.AIR);
                }
            }
        }
        int curbCol = startCol + 8;
        world.setTile(curbCol, 0, Section.SOLID);

        sim = new Simulation(world);
        // Fixed desantnik exactly as Stage 4 uses: no jitter, so the vault
        // geometry is deterministic.
        CharacterConfig config = new CharacterConfig(
                0, "desantnik", "rebels",
                new CharacterConfig.Weapon("bolter", "Bolter", true, true, 1200, 3000),
                null,
                new CharacterConfig.Stats(100, 80_000, 1000, 1000),
                new CharacterConfig.Sprite("rebels", "shooter", "palette", 0,
                        List.of("torso_stand", "helmet_closed")));
        sim.spawn(0, 1, config);
        PlayerState p = sim.player(0);
        p.posX = startCol * tile + 2 * SUB;
        p.posY = 0;
        p.facing = 1;
        p.aimX = 1;
        p.aimY = 0;

        // Walk into the curb until the vault commits.
        boolean began = false;
        for (int i = 0; i < 200 && !began; i++) {
            sim.applyInput(0, p.lastInputSeq + 1, 1, 0, 0);
            sim.step();
            began = p.vaulting();
        }
        assertTrue(began, "a one-tile curb must start a vault");

        // Finish the vault: legs land on the curb top.
        for (int i = 0; i < GameConstants.VAULT_TICKS + 10; i++) {
            sim.applyInput(0, p.lastInputSeq + 1, 0, 0, 0);
            sim.step();
        }
        assertTrue(p.grounded, "vault must complete and the body rests on the curb");

        // A hostile past the curb; the bolter (range 420) must reach.
        Hostile h = sim.spawnHostile(120, curbCol * GameConstants.TILE_PX + 6 * 32,
                GameConstants.GROUND_Y, 14, 80, 1000, 0);
        h.massGrams = Integer.MAX_VALUE / 2;
        int before = h.health;
        for (int i = 0; i < 120 && h.health == before; i++) {
            sim.applyInput(0, p.lastInputSeq + 1, 1, 0, Simulation.Buttons.FIRE);
            sim.step();
        }
        assertTrue(h.health < before, "a player must be able to attack after a vault");
    }

    @Test
    void loadBenchProjectilesVsHostilesStaysSpatial() {
        sim = new Simulation(World.generate(8));
        // 500 pooled hostiles spread over the loaded window.
        int ground = GameConstants.GROUND_Y;
        for (int i = 0; i < 500; i++) {
            int col = World.sectionOf(i) * Section.COLS + i % Section.COLS;
            int x = col * GameConstants.TILE_PX;
            Hostile h = sim.spawnHostile(1000 + i, x, ground, 10, 60, 50, i % 2 == 0 ? 0 : 500);
            assertNotNull(h);
        }
        // Fire 300 rounds from a player slot standing at the window centre.
        sim.spawn(0, 1, ConfigFactory.build(ConfigFactory.seedFor(8, 1, "p")));
        PlayerState p = sim.player(0);
        p.primaryId = "plasma_gun";
        p.primaryAuto = true;
        p.primaryRatePermille = 1000;
        p.aimX = 1;
        p.aimY = 0;
        int fired = 0;
        long start = System.nanoTime();
        for (int i = 0; i < 200; i++) {
            p.buttons = Simulation.Buttons.FIRE;
            sim.step();
            fired += sim.projectileCount();
        }
        long elapsed = System.nanoTime() - start;
        assertTrue(sim.projectileCount() <= GameConstants.MAX_PROJECTILES,
                "pool must stay bounded");
        // 500 hostiles x 300 projectiles pairwise would be 150k ops per tick;
        // the spatial hash keeps a tick well under a millisecond in aggregate.
        assertTrue(elapsed < 2_000_000_000L,
                "200 ticks with 500 hostiles took " + elapsed / 1_000_000 + "ms");
        assertTrue(fired > 0, "the load bench must actually fire rounds");
    }

    private void fireTicks(int ticks) {
        for (int i = 0; i < ticks; i++) {
            stepFiring();
        }
    }

    @Test
    void homingRocketSteersTowardTheNearestBody() {
        sim = new Simulation(World.generate(9));
        // y grows up and the floor is at GROUND_Y=0, so positive heights float
        // in air, out of tile collision.  The rocket starts 140 px left of and
        // 80 px below the body's centre: a ~30 deg climb, far past the turn
        // limit, so the velocity must rotate upward.
        int rocketY = 120;
        int bodyFeetY = 200;
        Hostile h = sim.spawnHostile(140, 240, bodyFeetY, 6, 40, 500, 0);
        h.massGrams = Integer.MAX_VALUE / 2;

        int startX = 100;
        int startY = rocketY;
        Projectile pr = sim.launchProjectile(WeaponProfile.TYPE_ROCKET, startX, startY,
                20, 0, true);
        assertNotNull(pr, "a rocket must launch");
        assertEquals(-1, pr.homingTarget, "no acquisition before the first step");

        boolean turned = false;
        for (int i = 0; i < 12 && pr.state == Projectile.STATE_ALIVE; i++) {
            sim.step();
            if (pr.homingTarget >= 0 && pr.velY > 0) {
                turned = true;
                break;
            }
        }
        assertTrue(pr.homingTarget >= 0, "the rocket must acquire the body");
        assertTrue(turned, "homing must turn the velocity upward toward the body");

        // Non-homing rockets never acquire.
        Projectile dumb = sim.launchProjectile(WeaponProfile.TYPE_ROCKET, startX, startY,
                20, 0, false);
        for (int i = 0; i < 10; i++) {
            sim.step();
        }
        assertFalse(dumb.homing, "a non-homing round must not switch to homing");
    }

    @Test
    void flameDropletSlowsAndBurnsTheBodyItSticksTo() {
        sim = new Simulation(World.generate(10));
        int ballast = GameConstants.GROUND_Y - 120;
        Hostile h = sim.spawnHostile(150, 260, ballast, 6, 40, 1000, 0);
        h.massGrams = Integer.MAX_VALUE / 2;
        int before = h.health;

        // A droplet flying right into the body at the same height.
        Projectile drop = sim.launchProjectile(WeaponProfile.TYPE_DROPLET, 100, ballast,
                30, 0, false);
        assertNotNull(drop);
        for (int i = 0; i < 240 && h.state == Hostile.STATE_ALIVE && h.burnTicks == 0; i++) {
            sim.step();
        }
        assertTrue(h.health < before, "a stuck droplet must burn the body");
        assertTrue(h.burnTicks > 0, "the droplet must ignite a burn");
        assertTrue(h.slowTicks > 0 && h.slowPermille < 1000,
                "the droplet must slow the body while it burns");
    }

    @Test
    void flameJetEmitsAConeOfDropletsPerShot() {
        sim = new Simulation(World.generate(11));
        sim.spawn(0, 1, ConfigFactory.build(ConfigFactory.seedFor(11, 1, "p")));
        PlayerState p = sim.player(0);
        p.primaryId = "flamethrower";
        p.primaryDamage = 6;
        p.primaryRatePermille = 1000;
        p.aimX = 1;
        p.aimY = 0;

        int fired = 0;
        for (int i = 0; i < 4; i++) {
            stepFiring();
            fired += sim.projectileCount();
        }
        int dropletsExpected = GameConstants.PROJECTILE_FLAME_DROPLETS * 4;
        assertTrue(fired >= dropletsExpected,
                "each flame shot must emit a cone of droplets, got " + fired
                        + " vs expected " + dropletsExpected);
        for (int i = 0; i < sim.projectileCount(); i++) {
            assertEquals(WeaponProfile.TYPE_DROPLET, sim.projectile(i).type,
                    "every jet round must be a droplet");
        }
    }
}