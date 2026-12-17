package com.coop.platformer.sim;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.coop.platformer.GameConstants;
import java.util.HashSet;
import java.util.Set;
import org.junit.jupiter.api.Test;

/**
 * Stage 9 mechanism tests plus their Stage 11 R1 acceptance: generation rolls
 * only the two shipping archetypes (desantnik and rancevik) on their weights,
 * while the four unfinished archetypes stay published at weight zero and never
 * roll; a ranged weapon drains its magazine and reloads, the terminator blinks
 * instead of jumping and carries a power field, and the rancevik keeps its
 * dual-only rule.  Configs are built deterministically per archetype rather
 * than sampled, so a mechanic that stops firing fails here instead of passing
 * vacuously.
 */
class Stage9ArchetypeTest {

    /** Terminator: heavy, teleport jump, power-field off hand, rocket-pod primary. */
    private static CharacterConfig terminator() {
        return new CharacterConfig(
                0, "terminator", "rebels",
                new CharacterConfig.Weapon("rocket_pod", "Rocket Pod", true, true, 1200, 30_000),
                new CharacterConfig.Weapon("power_field", "Power Field", false, false, 0, 0),
                new CharacterConfig.Stats(GameConstants.TERMINATOR_HEALTH, 80_000,
                        GameConstants.BASE_MOVE_TERMINATOR_PERMILLE,
                        GameConstants.BASE_JUMP_TERMINATOR_PERMILLE),
                sprite());
    }

    /** Desantnik with a magazine (semi bolt_pistol). */
    private static CharacterConfig desantnik() {
        return new CharacterConfig(
                0, "desantnik", "rebels",
                new CharacterConfig.Weapon("bolt_pistol", "Bolt Pistol", false, false, 800, 420),
                new CharacterConfig.Weapon("shield", "Shield", false, false, 1500, 0),
                new CharacterConfig.Stats(100, 80_000, 1000, 1000),
                sprite());
    }

    private static CharacterConfig.Sprite sprite() {
        return new CharacterConfig.Sprite("rebels", "shooter", "palette", 0,
                java.util.List.of("torso_stand", "helmet_closed"));
    }

    @Test
    void onlyShippingArchetypesRollOverTheirWeights() {
        int desantnik = 0;
        int rancevik = 0;
        Set<String> seen = new HashSet<>();
        int total = 0;
        for (int seed = 0; seed < 20_000; seed++) {
            String id = ConfigFactory.build(seed).archetype();
            seen.add(id);
            if (ConfigFactory.DESANTNIK.equals(id)) {
                desantnik++;
            } else if (ConfigFactory.RANCEVIK.equals(id)) {
                rancevik++;
            }
            total++;
        }
        // Stage 11 R1 gating: only the two shipping archetypes roll; the four
        // unfinished archetypes stay published at weight zero and never
        // generate.
        assertEquals(Set.of(ConfigFactory.DESANTNIK, ConfigFactory.RANCEVIK), seen,
                "only desantnik and rancevik may roll");
        assertTrue(desantnik > 0, "desantnik must roll");
        // Weights 600/400: the jetpacker stays near its 40% share.
        double rancevikRatio = (double) rancevik / total;
        assertTrue(rancevikRatio > 0.36 && rancevikRatio < 0.44,
                "rancevik should stay near its 40% weight, got " + rancevikRatio);
    }

    @Test
    void terminatorIsHeavyAndSpawnsWithPowerField() {
        Simulation sim = new Simulation(World.generate(20));
        sim.spawn(0, 1, terminator());
        PlayerState p = sim.player(0);
        assertTrue(p.heavy, "terminator is heavy");
        assertTrue(p.powerField, "terminator spawns with its power field up");
        assertTrue(GameConstants.PLAYER_ARCHETYPES.length >= 6,
                "the archetype list carries six entries");
    }

    @Test
    void terminatorBlinkMovesForwardOnGroundInsteadOfRising() {
        Simulation sim = new Simulation(World.generate(21));
        sim.spawn(0, 1, terminator());
        PlayerState p = sim.player(0);
        int beforeY = p.posY;
        int startX = p.posX;
        p.teleportCooldown = 0;
        sim.applyInput(0, 1, 1, 0, Simulation.Buttons.JUMP);
        sim.step();
        assertTrue(p.posX > startX, "a blink moves forward");
        assertEquals(beforeY, p.posY, "a blink never leaves the ground");
        assertTrue(p.teleportCooldown > 0, "a blink starts its cooldown");
        assertTrue(p.grounded, "the heavy body stays grounded after a blink");
    }

    @Test
    void powerFieldAbsorbsFixedDamageThenDropsOffLine() {
        Simulation sim = new Simulation(World.generate(22));
        sim.spawn(0, 1, terminator());
        PlayerState p = sim.player(0);
        assertTrue(p.powerField);
        // A hit at or under the absorb cap costs nothing and keeps the field.
        sim.damagePlayer(0, GameConstants.POWER_FIELD_ABSORB, 0, 0, 1, 1, 99);
        assertEquals(p.maxHealth, p.health, "a capped hit is fully absorbed");
        assertTrue(p.powerField, "field stays up while it has capacity");
        // An over-cap hit breaks through: the field eats its cap, the rest
        // reaches health, and the field drops off-line for cooldown.
        sim.damagePlayer(0, GameConstants.POWER_FIELD_ABSORB + 1, 0, 0, 1, 1, 99);
        assertFalse(p.powerField, "an over-cap hit drops the field");
        assertTrue(p.powerFieldCooldown > 0, "the field cools down after exhaustion");
        assertEquals(p.maxHealth - 1, p.health,
                "only the exceed-over-cap damage reaches health");
    }

    @Test
    void upperBoundFieldNeverDropsBelowZeroHealth() {
        Simulation sim = new Simulation(World.generate(23));
        sim.spawn(0, 1, terminator());
        // Disable the field so a raw lethal hit is truly lethal.
        sim.player(0).powerField = false;
        sim.damagePlayer(0, 9999, 0, 0, 1, 1, 99);
        assertEquals(0, sim.player(0).health, "the body dies but never goes negative");
        assertEquals(PlayerState.STATE_CORPSE, sim.player(0).state);
    }

    @Test
    void magazineDrainsAndReloadsAfterTheCapacity() {
        // An auto bolter (rate 3000 -> cooldown 10 ticks) empties its six-round
        // magazine quickly without a trigger re-press per shot.
        CharacterConfig auto = new CharacterConfig(
                0, "desantnik", "rebels",
                new CharacterConfig.Weapon("bolter", "Bolter", true, true, 1200, 3000),
                null,
                new CharacterConfig.Stats(100, 80_000, 1000, 1000),
                sprite());
        Simulation sim = new Simulation(World.generate(24));
        sim.spawn(0, 1, auto);
        PlayerState p = sim.player(0);
        int cap = WeaponProfile.magazineCapacity(p.primaryId);
        assertTrue(cap == 6, "bolter holds six rounds, got " + cap);
        int reload = WeaponProfile.reloadTicks(p.primaryId);
        assertTrue(reload == GameConstants.MAGAZINE_RELOAD_TICKS,
                "default reload ticks apply when the id maps to the base constant");

        // Hold the trigger long enough to empty the magazine and start reload.
        for (int i = 0; i < cap * 3 + reload + 40; i++) {
            sim.applyInput(0, 1 + i, 0, 0, Simulation.Buttons.FIRE);
            sim.step();
        }
        // It cannot produce more than `cap` shots across a reload boundary that
        // hasn't finished: events before the first reload complete cap at the
        // magazine size, and the reload window suppresses further fire.
        assertTrue(p.primaryMag == 0 || p.primaryReload > 0,
                "once empty the channel is either at zero or reloading");
        // Advancing past the reload window refills the magazine back to the top.
        sim.applyInput(0, 999, 0, 0, 0);
        for (int i = 0; i < reload + 2; i++) {
            sim.step();
        }
        assertEquals(cap, p.primaryMag,
                "the magazine refills after the reload window");
    }

    @Test
    void rancevikNeverGetsATwoHandedWeaponPrimary() {
        for (int seed = 0; seed < 1000; seed++) {
            CharacterConfig config = ConfigFactory.build(seed);
            if ("rancevik".equals(config.archetype())) {
                assertFalse(config.primary().twoHanded(), "rancevik leads with a hand weapon");
            }
        }
    }

    @Test
    void specialistArchetypesStayWithOneHandedRangedOnly() {
        // R1 gates the specialists out of the generation pool (weight zero), so
        // the loadout rule is checked by hand rather than sampled: a fed
        // two-handed primary must be rejected no matter who asks.
        for (String archetype : java.util.List.of("bibliarius", "tehdesantnik", "medik")) {
            CharacterConfig twoHanded = new CharacterConfig(
                    0, archetype, "rebels",
                    new CharacterConfig.Weapon("bolter", "Bolter", true, true, 1200, 600),
                    null, stats(), sprite());
            assertFalse(ConfigFactory.isLegal(twoHanded),
                    archetype + " must reject a two-handed primary");
            assertTrue(ConfigFactory.oneHandedRangedOnly(archetype),
                    archetype + " stays in the v1 one-handed-ranged profile");
        }
    }

    private static CharacterConfig.Stats stats() {
        return new CharacterConfig.Stats(100, 80_000, 1000, 1000);
    }
}