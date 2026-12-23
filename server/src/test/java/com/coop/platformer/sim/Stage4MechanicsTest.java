package com.coop.platformer.sim;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.coop.platformer.GameConstants;
import java.util.List;
import org.junit.jupiter.api.Test;

/**
 * Stage 4 acceptance for the player mechanics that came after the Stage 1
 * handover: the separate crouch pose, the committed ledge vault, the rancevik
 * jet burst and two independent fire channels.  Every config is constructed
 * deterministically for the archetype under test, never sampled from the seed
 * pool, so a rule that stops firing fails here instead of passing vacuously.
 */
class Stage4MechanicsTest {

    /** Desantnik: crouches, no jet, bolt_pistol primary (semi) + shield off hand. */
    private static CharacterConfig desantnik() {
        return new CharacterConfig(
                0, "desantnik", "rebels",
                new CharacterConfig.Weapon("bolt_pistol", "Bolt Pistol", false, false, 800, 420),
                new CharacterConfig.Weapon("shield", "Shield", false, false, 1500, 0),
                new CharacterConfig.Stats(100, 80_000, 1000, 1000),
                sprite());
    }

    /** Desantnik with two live off-hands: both fire channels must work. */
    private static CharacterConfig twinPistols() {
        return new CharacterConfig(
                0, "desantnik", "rebels",
                new CharacterConfig.Weapon("bolt_pistol", "Bolt Pistol", false, false, 800, 420),
                new CharacterConfig.Weapon("plasma_pistol", "Plasma Pistol", false, false, 800, 3000),
                new CharacterConfig.Stats(100, 80_000, 1000, 1000),
                sprite());
    }

    /** Rancevik: jet, no crouch, single plasma_pistol (semi, fast). */
    private static CharacterConfig rancevik() {
        return new CharacterConfig(
                0, "rancevik", "rebels",
                new CharacterConfig.Weapon("plasma_pistol", "Plasma Pistol", false, false, 800, 3000),
                null,
                new CharacterConfig.Stats(100, 80_000, 1000, 1000),
                sprite());
    }

    private static CharacterConfig.Sprite sprite() {
        return new CharacterConfig.Sprite("rebels", "shooter", "palette", 0,
                List.of("torso_stand", "helmet_closed"));
    }

    @Test
    void crouchSettlesToShortHitboxAndHalvesSpeed() {
        Simulation sim = new Simulation(World.generate(11));
        sim.spawn(0, 1, desantnik());
        PlayerState p = sim.player(0);
        assertTrue(p.canCrouch);

        // Standing velocity at full movePermille.
        sim.applyInput(0, 1, 1, 0, 0);
        sim.step();
        int standingVel = p.velX;

        // Crouch and let the pose settle past the transition window.
        for (int i = 0; i < GameConstants.CROUCH_TRANSITION_TICKS + 3; i++) {
            sim.applyInput(0, 2 + i, 1, 0, Simulation.Buttons.CROUCH);
            sim.step();
        }
        int crouchBox = GameConstants.PLAYER_HITBOX_CROUCH * GameConstants.SUBPIXELS_PER_PIXEL;
        assertEquals(crouchBox, p.crouchHeightSub, "pose settles to the crouch hitbox");
        assertTrue(p.crouching);
        int crouchVel = p.velX;
        assertEquals(standingVel / 2, crouchVel,
                "crouched speed is exactly half the standing speed");
    }

    @Test
    void rancevikJetReachesHigherThanPlainJumpAndThenLands() {
        // Same config and world; first the pack is disabled to measure the
        // plain jump apex on this exact geometry, then the jet must beat it.
        Simulation plain = new Simulation(World.generate(12));
        plain.spawn(0, 1, rancevik());
        plain.player(0).hasJet = false;
        int basePeak = peakWhileHoldingJump(plain);

        Simulation jet = new Simulation(World.generate(12));
        jet.spawn(0, 1, rancevik());
        PlayerState jp = jet.player(0);
        assertTrue(jp.hasJet);
        assertFalse(jp.canCrouch);
        int jetPeak = peakWhileHoldingJump(jet);

        int sub = GameConstants.SUBPIXELS_PER_PIXEL;
        assertTrue(basePeak < GameConstants.COVER_STD_PX * sub,
                "plain jump must stay below standard cover, got "
                        + (basePeak / sub) + " px");
        assertTrue(jetPeak >= GameConstants.JUMP_HEAVY_PX * sub,
                "jet must reach the heavy-jump range, got " + (jetPeak / sub) + " px");
        assertTrue(jetPeak > basePeak,
                "jet apex must exceed the plain jump on the same ground, got "
                        + jetPeak + " vs " + basePeak);
        assertTrue(jp.grounded, "fuel runs out and the body lands back on the ground");
        assertTrue(jp.jetFuel > 0, "fuel refills once grounded again");
    }

    private static int peakWhileHoldingJump(Simulation sim) {
        int peak = 0;
        for (int i = 0; i < 120; i++) {
            sim.applyInput(0, 1 + i, 0, 0, Simulation.Buttons.JUMP);
            sim.step();
            peak = Math.max(peak, sim.player(0).posY);
        }
        return peak;
    }

    /**
     * Regression: a jetpack must not keep burning after the jump button is
     * released.  Tapping jump once used to leave the fuel at full, so the
     * thrust gate (fuel &gt; 0 &amp;&amp; airborne) held forever and the body
     * climbed out of the world at the jet speed clamp.
     */
    @Test
    void releasedJumpButtonStopsTheJetAndTheBodyLandsBack() {
        Simulation sim = new Simulation(World.generate(12));
        sim.spawn(0, 1, rancevik());
        PlayerState p = sim.player(0);
        assertTrue(p.hasJet);

        // One tick of jump: the rising edge starts the leap, then release.
        sim.applyInput(0, 1, 0, 0, Simulation.Buttons.JUMP);
        sim.step();
        int fuelAfterTap = p.jetFuel;
        int peak = p.posY;
        for (int i = 0; i < 90; i++) {
            sim.applyInput(0, 2 + i, 0, 0, 0);
            sim.step();
            peak = Math.max(peak, p.posY);
            if (!p.grounded) {
                assertEquals(fuelAfterTap, p.jetFuel,
                        "a released button must not burn fuel tick " + i);
            }
        }
        assertTrue(p.grounded, "the body lands back once the button is released");
        assertTrue(peak < GameConstants.JUMP_HEAVY_PX * GameConstants.SUBPIXELS_PER_PIXEL,
                "a released jet cannot climb into jet range, got "
                        + (peak / GameConstants.SUBPIXELS_PER_PIXEL) + " px");
    }

    @Test
    void vaultClimbsATileHighCurbAndLandsOnTop() {
        World world = World.generate(16);
        int sub = GameConstants.SUBPIXELS_PER_PIXEL;
        int tile = GameConstants.TILE_PX * sub;
        // Build a flat corridor: solid floor (generation may cut pits in the
        // ground band), air above, and a one-tile curb the body must vault.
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

        Simulation sim = new Simulation(world);
        sim.spawn(0, 1, desantnik());
        PlayerState p = sim.player(0);
        p.posX = startCol * tile + 2 * sub;
        p.posY = 0;

        boolean began = false;
        for (int i = 0; i < 200; i++) {
            sim.applyInput(0, i + 1, 1, 0, 0);
            sim.step();
            if (p.state == PlayerState.STATE_VAULT) {
                began = true;
                break;
            }
        }
        assertTrue(began, "a one-tile curb must start a vault");
        // Let the committed vault finish without new forward input: the body
        // must rest on the curb top rather than walk off the far side.
        for (int i = 0; i < GameConstants.VAULT_TICKS + 10; i++) {
            sim.applyInput(0, 201 + i, 0, 0, 0);
            sim.step();
        }
        int curbTopSub = 1 * tile; // row 0 solid, top surface at 32 px
        assertEquals(curbTopSub, p.posY, "vault lands the feet on the curb top");
        assertTrue(p.grounded);
    }

    @Test
    void vaultSuppressesWeaponsUntilItCompletes() {
        World world = World.generate(17);
        int sub = GameConstants.SUBPIXELS_PER_PIXEL;
        int tile = GameConstants.TILE_PX * sub;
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

        Simulation sim = new Simulation(world);
        sim.spawn(0, 1, autoConfig());
        PlayerState p = sim.player(0);
        p.posX = startCol * tile + 2 * sub;
        p.posY = 0;

        // Walk into the curb while holding fire; the auto weapon fires on the
        // approach, then vault begins and no further shots may land mid-air.
        int tick = 0;
        int beforeVault = 0;
        boolean began = false;
        for (; tick < 200; tick++) {
            sim.applyInput(0, tick + 1, 1, 0, Simulation.Buttons.FIRE);
            sim.step();
            if (p.state == PlayerState.STATE_VAULT) {
                began = true;
                beforeVault = sim.shootEventCount();
                tick++;
                break;
            }
        }
        assertTrue(began, "curb must start a vault");
        // Hold fire throughout the committed arc: shots are suppressed for the
        // whole climb (the completion tick is the first ALIVE tick again).
        for (int i = 0; i < GameConstants.VAULT_TICKS - 1; i++) {
            sim.applyInput(0, tick + i + 1, 1, 0, Simulation.Buttons.FIRE);
            sim.step();
        }
        assertEquals(beforeVault, sim.shootEventCount(),
                "a vaulting body must not fire");
        assertTrue(p.state == PlayerState.STATE_VAULT,
                "a vault is still committed before the last tick");
        // Finish the vault: legs regain the deck and weapons come back online.
        for (int i = GameConstants.VAULT_TICKS - 1; i < GameConstants.VAULT_TICKS + 5; i++) {
            sim.applyInput(0, tick + i + 1, 0, 0, Simulation.Buttons.FIRE);
            sim.step();
        }
        assertTrue(p.grounded, "vault completes and the body rests on the curb");
        assertTrue(sim.shootEventCount() > beforeVault,
                "weapons fire again once the vault is done");
    }

    @Test
    void autoWeaponFiresContinuouslyAndSemiFiresOnce() {
        // bolt_pistol rate 420/min, semi-auto in this config -> cooldown 71 ticks.
        Simulation semi = new Simulation(World.generate(13));
        semi.spawn(0, 1, desantnik());
        for (int i = 0; i < 30; i++) {
            semi.applyInput(0, 1 + i, 0, 0, Simulation.Buttons.FIRE);
            semi.step();
        }
        assertTrue(semi.shootEventCount() <= 1,
                "a held semi-auto button fires once, got " + semi.shootEventCount());

        // An auto bolter (rate 3000 -> cooldown 10 ticks) fires every cooldown.
        Simulation auto = new Simulation(World.generate(14));
        auto.spawn(0, 1, autoConfig());
        for (int i = 0; i < 25; i++) {
            auto.applyInput(0, 1 + i, 0, 0, Simulation.Buttons.FIRE);
            auto.step();
        }
        assertTrue(auto.shootEventCount() >= 2,
                "a held auto weapon fires repeatedly, got " + auto.shootEventCount());
    }

    @Test
    void primaryAndSecondaryChannelsAreIndependent() {
        Simulation sim = new Simulation(World.generate(15));
        sim.spawn(0, 1, twinPistols());
        // Both held on the same tick: each channel drains its own cooldown.
        for (int i = 0; i < 10; i++) {
            sim.applyInput(0, 1 + i, 0, 0,
                    Simulation.Buttons.FIRE | Simulation.Buttons.ALT_FIRE);
            sim.step();
        }
        assertTrue(sim.shootEventCount() >= 2, "both channels fired");
        boolean sawPrimary = false;
        boolean sawSecondary = false;
        for (int i = 0; i < sim.shootEventCount(); i++) {
            if (sim.shootEventEntity(i) == sim.player(0).entityId) {
                sawPrimary = true;
            } else {
                sawSecondary = true;
            }
        }
        assertTrue(sawPrimary && sawSecondary, "events carry both an entity id and its off hand");
    }

    private static CharacterConfig autoConfig() {
        return new CharacterConfig(
                0, "desantnik", "rebels",
                new CharacterConfig.Weapon("bolter", "Bolter", true, true, 1200, 3000),
                null,
                new CharacterConfig.Stats(100, 80_000, 1000, 1000),
                sprite());
    }
}