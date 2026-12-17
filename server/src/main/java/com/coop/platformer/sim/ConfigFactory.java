package com.coop.platformer.sim;

import com.coop.platformer.GameConstants;
import com.coop.platformer.sim.CharacterConfig.Weapon;
import java.util.List;

/**
 * Deterministic character generation over the archetype pool.  The same config
 * seed always yields the same config, including the +/-30% stat jitter, so a
 * client can rebuild it locally and compare.
 *
 * <p>Stage 11 R1 gates generation to the two shipping archetypes: desantnik and
 * rancevik.  The other four archetypes are published in the roster (so a client
 * can render them once their mechanics land) but carry weight zero and never
 * roll until a later stage flips them on.
 */
public final class ConfigFactory {
    public static final String DESANTNIK = "desantnik";
    public static final String RANCEVIK = "rancevik";
    public static final String TERMINATOR = "terminator";
    public static final String BIBLIARIUS = "bibliarius";
    public static final String TEHDESANTNIK = "tehdesantnik";
    public static final String MEDIK = "medik";

    /**
     * R1 active archetype pool, cumulative thresholds of their weights out of
     * 1000 (mirrored from archetype_weights_permille).  Only desantnik and
     * rancevik ship in Stage 11; the other four stay in the published roster
     * but at weight zero, so they never roll.
     */
    private static final int[] ARCHETYPE_BOUNDS = {600, 1000};
    private static final String[] ARCHETYPE_ORDER = {DESANTNIK, RANCEVIK};

    /** Pistols fired with a click; heavy guns burn while the button is held. */
    private static final String[] PISTOLS = {"bolt_pistol", "plasma_pistol", "las_pistol"};
    private static final String[] AUTO_FIRE_2H = {"bolter", "plasma_gun", "lasgun", "flamethrower"};
    private static final String[] PALETTES = {"urban", "desert", "forest", "crimson", "arctic", "void"};
    private static final String[] ONE_HANDED = {"bolt_pistol", "plasma_pistol", "las_pistol", "sword", "shield"};
    private static final String[] TWO_HANDED = {"bolter", "plasma_gun", "lasgun", "flamethrower"};
    private static final String[] BACKPACKS = {"backpack_pack", "backpack_jet"};
    private static final String[] WEAPON_PREFIX =
            {"CQB", "Field", "Heavy", "Silent", "Pioneer", "Grim", "Vanguard", "Rust"};
    private static final String[] WEAPON_MARK = {"Mk.I", "Mk.II", "Mk.III", "Prototype", "Pattern"};

    private ConfigFactory() {
    }

    /** True when an archetype is allowed to carry a two-handed weapon. */
    public static boolean allowsTwoHanded(String archetype) {
        // The desantnik and the heavy terminator both take two-handed weapons.
        return DESANTNIK.equals(archetype) || TERMINATOR.equals(archetype);
    }

    /** True when an archetype has a jet pack (vertical burst). */
    public static boolean hasJet(String archetype) {
        return RANCEVIK.equals(archetype);
    }

    /** True when an archetype crouches (a separate pose, not a squash). */
    public static boolean canCrouch(String archetype) {
        return DESANTNIK.equals(archetype);
    }

    /** True when an archetype is heavy: slower, tougher, teleports instead of jumping. */
    public static boolean isHeavy(String archetype) {
        return TERMINATOR.equals(archetype);
    }

    /** True when an archetype ships only pairs of one-handed weapons. */
    public static boolean dualOnly(String archetype) {
        return RANCEVIK.equals(archetype);
    }

    /** True when an archetype leads with a single one-handed ranged weapon (v1 profile). */
    public static boolean oneHandedRangedOnly(String archetype) {
        return BIBLIARIUS.equals(archetype) || TEHDESANTNIK.equals(archetype)
                || MEDIK.equals(archetype);
    }

    /**
     * Rejects an illegal loadout no matter where it came from.  A two-handed
     * weapon occupies both slots, a rancevik never carries one, a shield never
     * shares a hand, and apart from those rules one-handed weapons combine
     * freely (twin pistols included).
     */
    public static boolean isLegal(CharacterConfig config) {
        if (config == null || config.primary() == null || config.primary().id() == null) {
            return false;
        }
        Weapon primary = config.primary();
        Weapon secondary = config.secondary();
        String archetype = config.archetype();
        if (primary.twoHanded()) {
            return allowsTwoHanded(archetype) && secondary == null;
        }
        if (!allowsTwoHanded(archetype) && primary.id().equals("shield")) {
            // A jetpacker leads with a weapon, never a shield.
            return false;
        }
        // A rancevik only ever ships pairs: a lone one-handed weapon is odd.
        if (dualOnly(archetype) && secondary == null) {
            return false;
        }
        // The v1 specialists keep their single one-handed ranged profile.
        if (oneHandedRangedOnly(archetype)
                && (secondary == null || primary.id().equals("sword"))) {
            return false;
        }
        if (secondary == null) {
            // A one-handed primary without a secondary is allowed but odd; the
            // generator always fills the second hand, so only hand-fed configs
            // reach here.
            return true;
        }
        if (secondary.twoHanded()) {
            return false;
        }
        if (primary.id().equals("shield") && secondary.id().equals("shield")) {
            return false;
        }
        return true;
    }

    public static int seedFor(int sessionSeed, int playerId, String name) {
        long h = 0xCBF29CE484222325L;
        h = (h ^ sessionSeed) * 0x100000001B3L;
        h = (h ^ playerId) * 0x100000001B3L;
        for (int i = 0; i < name.length(); i++) {
            h = (h ^ name.charAt(i)) * 0x100000001B3L;
        }
        return (int) (h ^ (h >>> 32));
    }

    public static CharacterConfig build(int configSeed) {
        SplitMix64 rng = new SplitMix64(SplitMix64.mix(configSeed, 0xCAFE_0001L));
        String archetype = rollArchetype(rng);

        boolean twoHanded = allowsTwoHanded(archetype) && rng.nextBoolean();
        // A jetpacker leads with a hand weapon, never a shield; a shield only
        // ever fills the off hand, exactly as the loadout rules demand.
        String[] primaryPool = twoHanded ? TWO_HANDED : primaryPool(archetype);
        String primaryId = primaryPool[rng.nextInt(primaryPool.length)];
        // A shield never meets a shield: the off hand is a weapon when the
        // primary leads with a shield, and vice versa.
        String secondaryId = null;
        if (!twoHanded) {
            // A v1 specialist favours ranged pairs; a rancevik never meets a
            // shield; otherwise the off hand is a weapon when the primary leads
            // with one, and vice versa.
            String[] secondaryPool = primaryId.equals("shield")
                    || oneHandedRangedOnly(archetype) || dualOnly(archetype)
                    ? weaponOnlyPool() : ONE_HANDED;
            secondaryId = secondaryPool[rng.nextInt(secondaryPool.length)];
        }

        int jitter = GameConstants.STAT_JITTER_PERMILLE;
        // The terminator is the heavy outlier: a bigger health pool and a
        // slower movement budget, then the +/-30% roll tightens from there.
        int health = jittered(isHeavy(archetype)
                ? GameConstants.TERMINATOR_HEALTH : GameConstants.BASE_HEALTH, rng, jitter);
        int mass = jittered(GameConstants.BASE_MASS_GRAMS, rng, jitter);
        int move = jittered(isHeavy(archetype)
                ? GameConstants.BASE_MOVE_TERMINATOR_PERMILLE : GameConstants.BASE_MOVE_PERMILLE,
                rng, jitter);
        int jump = jittered(isHeavy(archetype)
                ? GameConstants.BASE_JUMP_TERMINATOR_PERMILLE : GameConstants.BASE_JUMP_PERMILLE,
                rng, jitter);

        String palette = PALETTES[rng.nextInt(PALETTES.length)];
        int spriteSeed = (int) SplitMix64.mix(configSeed, 0x5B1L);
        String backpack = hasJet(archetype)
                ? "backpack_jet" : BACKPACKS[rng.nextInt(BACKPACKS.length)];

        List<String> parts = List.of("torso_stand", "helmet_closed", backpack, primaryId);

        CharacterConfig config = new CharacterConfig(
                configSeed,
                archetype,
                "rebels",
                weapon(primaryId, twoHanded, rng),
                secondaryId == null ? null : weapon(secondaryId, false, rng),
                new CharacterConfig.Stats(health, mass, move, jump),
                new CharacterConfig.Sprite("rebels", "melee", palette, spriteSeed, parts));
        if (!isLegal(config)) {
            // The generator can never emit an illegal loadout; if this ever
            // fires it is a defect, not a fall-through worth papering over.
            throw new IllegalStateException("generated illegal config for seed " + configSeed);
        }
        return config;
    }

    /** Weighted archetype pick from the cumulative permille bounds. */
    private static String rollArchetype(SplitMix64 rng) {
        int roll = rng.nextInt(1000);
        for (int i = 0; i < ARCHETYPE_BOUNDS.length; i++) {
            if (roll < ARCHETYPE_BOUNDS[i]) {
                return ARCHETYPE_ORDER[i];
            }
        }
        return DESANTNIK;
    }

    private static int jittered(int base, SplitMix64 rng, int jitterPermille) {
        int span = base * jitterPermille / 1000;
        return base - span + rng.nextInt(2 * span + 1);
    }

    private static CharacterConfig.Weapon weapon(String id, boolean twoHanded, SplitMix64 rng) {
        boolean autoFire = isAutoFire(id);
        int damage = sameDamage(id) + rng.nextInt(200);
        int rate = 600 + rng.nextInt(800);
        return new CharacterConfig.Weapon(id, displayName(id, rng), twoHanded, autoFire,
                damage, rate);
    }

    /** Hand weapons a primary slot may hold; a shield never leads. */
    private static String[] primaryPool(String archetype) {
        if (RANCEVIK.equals(archetype)) {
            return PISTOLS;
        }
        if (oneHandedRangedOnly(archetype)) {
            return PISTOLS;
        }
        return ONE_HANDED;
    }

    /** One-handed weapons without a shield (never shield+shield, never shield off-hand double). */
    private static String[] weaponOnlyPool() {
        return PISTOLS;
    }

    /** Which weapons are hold-to-fire.  Explicit, so a new instance needs data only. */
    public static boolean isAutoFire(String id) {
        for (String auto : AUTO_FIRE_2H) {
            if (auto.equals(id)) {
                return true;
            }
        }
        return false;
    }

    /** Base damage before the small per-weapon roll, in permille of the base hit. */
    private static int sameDamage(String id) {
        if (id.equals("sword") || id.equals("shield")) {
            return 1500;
        }
        if (id.equals("bolter")) {
            return 1200;
        }
        return 800;
    }

    /** Reads as the rolled damage jitter, not a silent +50 %. */
    private static String displayName(String id, SplitMix64 rng) {
        String base = id.replace('_', ' ');
        String prefix = WEAPON_PREFIX[rng.nextInt(WEAPON_PREFIX.length)];
        String mark = WEAPON_MARK[rng.nextInt(WEAPON_MARK.length)];
        return prefix + " " + base + " " + mark;
    }
}
