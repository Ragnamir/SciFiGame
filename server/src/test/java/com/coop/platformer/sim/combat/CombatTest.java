package com.coop.platformer.sim;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.coop.platformer.GameConstants;
import org.junit.jupiter.api.Test;

/**
 * Numeric unit tests for every Stage 5 combat formula: armor mitigation,
 * penetration cost, splash falloff, melee sector, shield block and tile
 * line-of-sight with cover.  Each formula lives in {@link Combat} as a pure
 * function, so a value that changes breaks here instead of silently in the
 * tick loop.
 */
class CombatTest {

    @Test
    void unarmoredTakesFullDamage() {
        assertEquals(100, Combat.armorDamage(100, 0));
        assertEquals(0, Combat.armorDamage(0, 1000));
        assertEquals(0, Combat.armorDamage(-5, 0));
    }

    @Test
    void armorMitigatesUpToTheContractCap() {
        // A fully armored body loses ARMOR_MITIGATION_PERMILLE of the raw hit.
        int cap = GameConstants.ARMOR_MITIGATION_PERMILLE;
        int raw = 100;
        int expected = raw * (1000 - cap) / 1000;
        assertEquals(expected, Combat.armorDamage(raw, 1000));
        // Half armor mitigates half the cap.
        assertEquals(raw * (1000 - cap / 2) / 1000, Combat.armorDamage(raw, 500));
        // Over/under armor clamps to the valid range.
        assertEquals(Combat.armorDamage(raw, 1000), Combat.armorDamage(raw, 2000));
        assertEquals(Combat.armorDamage(raw, 0), Combat.armorDamage(raw, -10));
    }

    @Test
    void unarmoredPenetrationCostIsOneAndArmoredIsThree() {
        assertEquals(1, Combat.penetrationCost(0));
        assertEquals(1, Combat.penetrationCost(499));
        assertEquals(2, Combat.penetrationCost(500));
        assertEquals(3, Combat.penetrationCost(1000));
        assertEquals(3, Combat.penetrationCost(5000));
    }

    @Test
    void splashFallsOffLinearlyFromTheCentre() {
        int radius = 400;
        int max = 100;
        // Dead center: full damage.
        assertEquals(max, Combat.splashDamage(0, 0, 0, 0, radius, max));
        // Halfway: half damage (integer truncation).
        assertEquals(max / 2, Combat.splashDamage(0, 0, radius / 2, 0, radius, max));
        // At the edge and beyond: zero.
        assertEquals(0, Combat.splashDamage(0, 0, radius, 0, radius, max));
        assertEquals(0, Combat.splashDamage(0, 0, radius + 1, 0, radius, max));
        // Zero or negative radius never damages.
        assertEquals(0, Combat.splashDamage(0, 0, 0, 0, 0, max));
    }

    @Test
    void meleeSectorHitsInFrontWithinTheArc() {
        int range = 800;
        int half = GameConstants.MELEE_ARC_MILLI_RAD;
        // Directly ahead.
        assertTrue(Combat.sectorHits(0, 0, 1, range, 0, range, half));
        // Slightly up/ahead within the arc.
        assertTrue(Combat.sectorHits(0, 0, 1, 300, 200, range, half));
        // Behind is never hit.
        assertFalse(Combat.sectorHits(0, 0, 1, -300, 0, range, half));
        // Out of range.
        assertFalse(Combat.sectorHits(0, 0, 1, range + 1, 0, range, half));
        // Left facing mirrors the arc.
        assertTrue(Combat.sectorHits(0, 0, -1, -300, 0, range, half));
        assertFalse(Combat.sectorHits(0, 0, -1, 300, 0, range, half));
        // An identical position always hits.
        assertTrue(Combat.sectorHits(0, 0, 1, 0, 0, range, half));
    }

    @Test
    void frontalBlockOnlyWhenAttackerIsOnTheDefendersFacingSide() {
        assertTrue(Combat.frontalBlock(100, 0, 1));
        assertFalse(Combat.frontalBlock(-100, 0, 1));
        assertTrue(Combat.frontalBlock(-100, 0, -1));
        assertFalse(Combat.frontalBlock(100, 0, -1));
        assertFalse(Combat.frontalBlock(0, 0, 1));
        assertFalse(Combat.frontalBlock(100, 0, 0));
    }

    @Test
    void lineOfSightIsBlockedBySolidTiles() {
        int sub = GameConstants.SUBPIXELS_PER_PIXEL;
        int ground = GameConstants.GROUND_Y * sub;
        World world = clearCourse(11);
        world.setTile(6, 0, Section.SOLID); // a one-tile wall on the ground
        int[] hit = new int[2];
        // Horizontal ray at one subpixel above the floor enters the wall.
        boolean blocked = Combat.lineHitsSolid(world, 2 * 32 * sub, ground + sub,
                10 * 32 * sub, ground + sub, false, hit);
        assertTrue(blocked, "a horizontal ray at floor level must block on a wall");
        assertTrue(hit[0] >= 6 * 32 * sub && hit[0] <= 6 * 32 * sub + sub * 32,
                "impact must be at the wall column, got x=" + hit[0]);
    }

    @Test
    void dotTotalSumsPerTickDamageOverTicks() {
        assertEquals(0, Combat.dotTotal(0, 10));
        assertEquals(0, Combat.dotTotal(10, 0));
        assertEquals(0, Combat.dotTotal(-4, 10));
        assertEquals(50, Combat.dotTotal(5, 10));
        assertEquals(300, Combat.dotTotal(15, 20));
    }

    @Test
    void knockbackGrowsWithDamageAndShrinksWithMass() {
        int heavy = GameConstants.BASE_MASS_GRAMS;
        int sub = GameConstants.SUBPIXELS_PER_PIXEL;
        // No damage -> no shove.
        assertEquals(0, Combat.knockbackSub(0, heavy, 1_000_000));
        // Heavier bodies are pushed less than the base mass.
        int base = Combat.knockbackSub(20, heavy, 1_000_000);
        assertTrue(base > 0);
        assertTrue(Combat.knockbackSub(20, heavy * 4, 1_000_000) < base);
        // More damage pushes further.
        assertTrue(Combat.knockbackSub(100, heavy, 1_000_000) > base);
        // The maximum clamp applies regardless of the raw formula.
        assertEquals(1000, Combat.knockbackSub(1000, heavy, 1000));
        // At base mass the push is a whole number of tile-subpixel units:
        // damage 20 gives 1 + 20/10 = 3 tiles of push.
        assertEquals(3 * GameConstants.TILE_PX * sub, Combat.knockbackSub(20, heavy, 1_000_000));
    }

    @Test
    void rayAboveCoverPassesWhileRayThroughItIsBlocked() {
        int sub = GameConstants.SUBPIXELS_PER_PIXEL;
        int ground = GameConstants.GROUND_Y * sub;
        // Muzzle heights measured from the floor (y=0 is the surface).
        int crouchMuzzle = (GameConstants.PLAYER_HITBOX_CROUCH * 3 / 4) * sub;
        int standMuzzle = (GameConstants.PLAYER_HITBOX_STANDING * 3 / 4) * sub;
        int fromX = 4 * 32 * sub;
        int targetEnd = 12 * 32 * sub;

        World low = clearCourse(10);
        for (int r = 0; r < 2; r++) {
            low.setTile(8, r, Section.SOLID); // 2 tiles = 64 px low cover
        }
        int[] hit = new int[2];
        boolean crouchThroughLow = Combat.lineHitsSolid(low, fromX, crouchMuzzle,
                targetEnd, crouchMuzzle, false, hit);
        boolean standOverLow = Combat.lineHitsSolid(low, fromX, standMuzzle,
                targetEnd, standMuzzle, false, hit);

        World std = clearCourse(12);
        for (int r = 0; r < 4; r++) {
            std.setTile(8, r, Section.SOLID); // 128 px standard cover
        }
        boolean standThroughStd = Combat.lineHitsSolid(std, fromX, standMuzzle,
                targetEnd, standMuzzle, false, hit);

        assertTrue(crouchThroughLow, "a crouched muzzle at " + (crouchMuzzle / sub)
                + "px must be blocked by 64px cover");
        assertFalse(standOverLow, "a standing muzzle at " + (standMuzzle / sub)
                + "px must clear 64px cover");
        assertTrue(standThroughStd, "a standing muzzle must still be blocked by 128px cover");
    }

    /**
     * A deterministic flat course: the generated world with every tile above
     * the ground cleared in the columns used by the cover tests, so a wall
     * placed later is the only geometry in the way.
     */
    private static World clearCourse(int seed) {
        World world = World.generate(seed);
        for (int col = 3; col <= 13; col++) {
            for (int row = 0; row <= 10; row++) {
                if (world.tile(col, row) != Section.AIR) {
                    world.setTile(col, row, Section.AIR);
                }
            }
        }
        return world;
    }
}