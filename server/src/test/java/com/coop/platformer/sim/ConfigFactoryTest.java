package com.coop.platformer.sim;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.List;
import org.junit.jupiter.api.Test;

/**
 * Stage 4 acceptance for config generation: the loadout rules are enforced on
 * any hand-fed config (a modified client cannot smuggle one in) and the same
 * seed always rebuilds the identical character.
 */
class ConfigFactoryTest {

    @Test
    void sameSeedRebuildsIdenticalConfig() {
        for (int seed : new int[] {0, 1, 7, 42, 99_999}) {
            CharacterConfig a = ConfigFactory.build(seed);
            CharacterConfig b = ConfigFactory.build(seed);
            assertEquals(a.archetype(), b.archetype());
            assertEquals(a.primary().id(), b.primary().id());
            assertEquals(a.secondary() == null ? null : a.secondary().id(),
                    b.secondary() == null ? null : b.secondary().id());
            assertEquals(a.stats(), b.stats());
            assertEquals(a.sprite(), b.sprite());
            assertTrue(ConfigFactory.isLegal(a), "generator output must be legal");
        }
    }

    @Test
    void bothArchetypesAppearOverAGenerationSweep() {
        boolean sawDesantnik = false;
        boolean sawRancevik = false;
        for (int seed = 0; seed < 500; seed++) {
            String archetype = ConfigFactory.build(seed).archetype();
            sawDesantnik |= ConfigFactory.DESANTNIK.equals(archetype);
            sawRancevik |= ConfigFactory.RANCEVIK.equals(archetype);
        }
        assertTrue(sawDesantnik, "desantnik must appear in the sweep");
        assertTrue(sawRancevik, "rancevik must appear in the sweep");
    }

    @Test
    void rancevikNeverGetsATwoHandedPrimaryOnAnySeed() {
        for (int seed = 0; seed < 1000; seed++) {
            CharacterConfig config = ConfigFactory.build(seed);
            if (ConfigFactory.RANCEVIK.equals(config.archetype())) {
                assertFalse(config.primary().twoHanded(),
                        "rancevik leads with a hand weapon on seed " + seed);
                assertFalse(ConfigFactory.allowsTwoHanded(config.archetype()));
            }
        }
    }

    @Test
    void illegalLoadoutsAreRejectedEvenWhenHandFed() {
        // A jetpacker with a two-handed primary.
        CharacterConfig twoHandedRancevik = new CharacterConfig(1, ConfigFactory.RANCEVIK,
                "rebels", new CharacterConfig.Weapon("bolter", "Bolter", true, true, 1200, 600),
                null, stats(), sprite());
        assertFalse(ConfigFactory.isLegal(twoHandedRancevik));

        // A jetpacker leading with a shield is forbidden.
        CharacterConfig shieldedRancevik = new CharacterConfig(1, ConfigFactory.RANCEVIK,
                "rebels", new CharacterConfig.Weapon("shield", "Shield", false, false, 1500, 0),
                new CharacterConfig.Weapon("bolt_pistol", "Bolt Pistol", false, false, 800, 420),
                stats(), sprite());
        assertFalse(ConfigFactory.isLegal(shieldedRancevik));

        // A shield can never share a hand with another shield.
        CharacterConfig twoShields = new CharacterConfig(1, ConfigFactory.DESANTNIK,
                "rebels", new CharacterConfig.Weapon("shield", "Shield", false, false, 1500, 0),
                new CharacterConfig.Weapon("shield", "Shield", false, false, 1500, 0),
                stats(), sprite());
        assertFalse(ConfigFactory.isLegal(twoShields));

        // A two-handed melee occupies both slots; a secondary is then illegal.
        CharacterConfig swordPlusPistol = new CharacterConfig(1, ConfigFactory.DESANTNIK,
                "rebels", new CharacterConfig.Weapon("sword", "Sword", true, false, 1500, 200),
                new CharacterConfig.Weapon("bolt_pistol", "Bolt Pistol", false, false, 800, 420),
                stats(), sprite());
        assertFalse(ConfigFactory.isLegal(swordPlusPistol));

        // Null or missing primary is always illegal.
        assertFalse(ConfigFactory.isLegal(null));
    }

    @Test
    void twinPistolsAreLegal() {
        CharacterConfig twin = new CharacterConfig(1, ConfigFactory.DESANTNIK,
                "rebels", new CharacterConfig.Weapon("bolt_pistol", "A", false, false, 800, 420),
                new CharacterConfig.Weapon("bolt_pistol", "B", false, false, 800, 420),
                stats(), sprite());
        assertTrue(ConfigFactory.isLegal(twin));
    }

    @Test
    void seedForIncludesSessionPlayerAndName() {
        assertNotEquals(ConfigFactory.seedFor(1, 2, "a"), ConfigFactory.seedFor(2, 2, "a"));
        assertNotEquals(ConfigFactory.seedFor(1, 2, "a"), ConfigFactory.seedFor(1, 3, "a"));
        assertNotEquals(ConfigFactory.seedFor(1, 2, "a"), ConfigFactory.seedFor(1, 2, "b"));
    }

    private static CharacterConfig.Stats stats() {
        return new CharacterConfig.Stats(100, 80_000, 1000, 1000);
    }

    private static CharacterConfig.Sprite sprite() {
        return new CharacterConfig.Sprite("rebels", "melee", "palette", 1,
                List.of("torso_stand"));
    }
}