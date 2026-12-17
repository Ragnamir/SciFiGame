package com.coop.platformer.sim;

import java.util.List;

/** Immutable per-player configuration, fully reproducible from its seed. */
public record CharacterConfig(
        int configSeed,
        String archetype,
        String race,
        Weapon primary,
        Weapon secondary,
        Stats stats,
        Sprite sprite) {

    /**
     * @param autoFire true when the pattern is hold-to-fire; false fires once
     *                 per button press.  The firing pattern is a weapon
     *                 property, never a client flag.
     */
    public record Weapon(String id, String displayName, boolean twoHanded,
                         boolean autoFire, int damagePermille, int ratePermille) {
    }

    public record Stats(int health, int massGrams, int movePermille, int jumpPermille) {
    }

    public record Sprite(String race, String role, String palette, int spriteSeed, List<String> parts) {
    }
}
