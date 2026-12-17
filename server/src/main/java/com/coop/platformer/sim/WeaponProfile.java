package com.coop.platformer.sim;

import com.coop.platformer.GameConstants;

/**
 * Static per-weapon combat profile: the delivery type, practical range and
 * base damage.  A weapon is loadout data and the projectile type is the only
 * thing combat code knows about ammunition, so this is the single place a
 * weapon id resolves to a delivery entity.
 *
 * <p>Ids mirror the player weapon pool in {@code game/content/player/weapons.yaml}
 * and the {@code GameConstants.WEAPONS} list.  Values keep the small damage
 * numbers of the yaml (10 for a pistol, 22 for a sword) so a hit reads as a
 * chip against the player's 100 health, plus the weapon's own roll.
 */
public final class WeaponProfile {
    public static final int TYPE_BULLET = 0;
    public static final int TYPE_PLASMA = 1;
    public static final int TYPE_LASER = 2;
    public static final int TYPE_ROCKET = 3;
    public static final int TYPE_GRENADE = 4;
    public static final int TYPE_PELLET = 5;
    public static final int TYPE_DROPLET = 6;
    /** Not a projectile: a melee swing resolved on the spot. */
    public static final int TYPE_MELEE = -1;
    /** Not a projectile: a directional shield block / bash. */
    public static final int TYPE_BLOCK = -2;

    private WeaponProfile() {
    }

    /** Delivery type for a weapon id; unknown ids fall back to a bolt_pistol. */
    public static int deliveryType(String id) {
        if (id == null) {
            return TYPE_BULLET;
        }
        switch (id) {
            case "plasma_pistol":
            case "plasma_gun":
                return TYPE_PLASMA;
            case "las_pistol":
            case "lasgun":
                return TYPE_LASER;
            case "bolter":
                return TYPE_PELLET;
            case "flamethrower":
                return TYPE_DROPLET;
            case "sword":
                return TYPE_MELEE;
            case "shield":
                return TYPE_BLOCK;
            case "power_field":
                return TYPE_BLOCK; // utility option: never a projectile
            case "rocket_pod":
                return TYPE_ROCKET;
            case "heavy_weapon":
                return TYPE_BULLET; // big-bore slug, long range, high damage
            default:
                return TYPE_BULLET;
        }
    }

    /** True when the delivery is a travelling projectile entity. */
    public static boolean isProjectile(int type) {
        return type >= TYPE_BULLET && type <= TYPE_DROPLET;
    }

    /** Practical range of the delivery in world pixels. */
    public static int rangePx(String id) {
        if (id == null) {
            return 320;
        }
        switch (id) {
            case "sword":
                return 48;
            case "shield":
                return 0;
            case "power_field":
                return 0;
            case "rocket_pod":
                return 520;
            case "heavy_weapon":
                return 480;
            case "bolter":
                return 180;
            case "flamethrower":
                return 120;
            case "plasma_gun":
                return 360;
            case "lasgun":
                return 420;
            default:
                return 320;
        }
    }

    /** Base damage of one direct hit, in the same units as player health. */
    public static int baseDamage(String id) {
        if (id == null) {
            return 10;
        }
        switch (id) {
            case "sword":
                return 22;
            case "rocket_pod":
                return 30;
            case "heavy_weapon":
                return 24;
            case "bolter":
                return 18;
            case "plasma_gun":
                return 14;
            case "lasgun":
                return 12;
            case "flamethrower":
                return 6;
            default:
                return 10;
        }
    }

    /** True when the weapon is a sword (melee sector attack). */
    public static boolean isMelee(String id) {
        return "sword".equals(id);
    }

    /** True when the weapon is a shield (directional block + bash). */
    public static boolean isShield(String id) {
        return "shield".equals(id);
    }

    /**
     * Rounds a ranged weapon holds before a reload.  Ids are the contract part
     * ids a config actually carries (like WeaponProfile.deliveryType), so the
     * runtime reads magazines from the same id space as the deliveries.  Melee
     * and utility feelers have no magazine (unlimited) and a null slot counts
     * as zero so a missing weapon never fires.  Total ammo is unlimited — only
     * the burst between reloads is capped.
     */
    public static int magazineCapacity(String id) {
        if (id == null) {
            return 0;
        }
        switch (id) {
            case "bolt_pistol":
                return 12;
            case "lasgun":
                return 30;
            case "bolter":
                return 6;
            case "plasma_gun":
                return 20;
            case "las_pistol":
            case "plasma_pistol":
                return 12;
            case "flamethrower":
                return 60;
            case "heavy_weapon":
                return 40;
            case "rocket_pod":
                return 4;
            default:
                return 0; // melee, shield, field — no magazine
        }
    }

    /** Reload duration in ticks for a ranged weapon; 0 when it has no magazine. */
    public static int reloadTicks(String id) {
        if (magazineCapacity(id) <= 0) {
            return 0;
        }
        return MAGAZINE_RELOAD_BY_ID.getOrDefault(id, GameConstants.MAGAZINE_RELOAD_TICKS);
    }

    /** True when the weapon is the terminator heavy-weapon category. */
    public static boolean isHeavyWeapon(String id) {
        return "heavy_weapon".equals(id);
    }

    /** True when the weapon is the terminator rocket pod (rocket delivery). */
    public static boolean isRocketPod(String id) {
        return "rocket_pod".equals(id);
    }

    /** True when the weapon is the terminator power-field option. */
    public static boolean isPowerField(String id) {
        return "power_field".equals(id);
    }

    private static final java.util.Map<String, Integer> MAGAZINE_RELOAD_BY_ID =
            java.util.Map.ofEntries(
                    java.util.Map.entry("bolt_pistol", 60),
                    java.util.Map.entry("las_pistol", 60),
                    java.util.Map.entry("plasma_pistol", 60),
                    java.util.Map.entry("lasgun", 90),
                    java.util.Map.entry("bolter", 90),
                    java.util.Map.entry("plasma_gun", 75),
                    java.util.Map.entry("flamethrower", 120),
                    java.util.Map.entry("heavy_weapon", 120),
                    java.util.Map.entry("rocket_pod", 150)
            );

    /** Initial penetration reserve for a delivery type, in internal units. */
    public static int penetration(int type) {
        switch (type) {
            case TYPE_BULLET:
            case TYPE_LASER:
            case TYPE_PELLET:
                return 100;
            case TYPE_PLASMA:
                return 40;
            default:
                return 1;
        }
    }

    /** Hit radius of a delivery in subpixels (vertical extent for cover). */
    public static int radiusSub(int type) {
        int sub = GameConstants.SUBPIXELS_PER_PIXEL;
        switch (type) {
            case TYPE_PLASMA:
                return GameConstants.PROJECTILE_RADIUS_PLASMA_PX * sub;
            case TYPE_ROCKET:
                return 6 * sub;
            case TYPE_GRENADE:
                return 4 * sub;
            case TYPE_DROPLET:
                return 3 * sub;
            case TYPE_BULLET:
            case TYPE_LASER:
            case TYPE_PELLET:
            default:
                return 2 * sub;
        }
    }

    /**
     * Direct-hit damage of one delivery, scaled by the weapon's damage
     * permille (the per-instance roll from the config).  A null slot (no
     * weapon) contributes zero damage rather than a phantom hit.
     */
    public static int scaledDamage(CharacterConfig.Weapon weapon) {
        if (weapon == null) {
            return 0;
        }
        int base = baseDamage(weapon.id());
        int permille = weapon.damagePermille();
        return Math.max(1, base * Math.max(0, permille) / 1000);
    }

    /**
     * Horizontal launch speed of a travelling delivery in subpixels per tick.
     * Hitscan types (laser, pellet) return 0 because they resolve instantly.
     */
    public static int speedSubPerTick(int type) {
        switch (type) {
            case TYPE_BULLET:
                return GameConstants.PROJECTILE_SPEED_BULLET_SUB_PER_TICK;
            case TYPE_PLASMA:
                return GameConstants.PROJECTILE_SPEED_PLASMA_SUB_PER_TICK;
            case TYPE_ROCKET:
                return GameConstants.PROJECTILE_SPEED_MAX_ROCKET_SUB_PER_TICK;
            case TYPE_GRENADE:
                return GameConstants.PROJECTILE_V0_GRENADE_SUB_PER_TICK;
            case TYPE_DROPLET:
                return 3 * GameConstants.TILE_PX * GameConstants.SUBPIXELS_PER_PIXEL
                        / GameConstants.TICK_HZ;
            default:
                return 0;
        }
    }

    /** Max flight ticks before a travelling delivery self-despawns. */
    public static int maxAgeTicks(int type) {
        switch (type) {
            case TYPE_GRENADE:
                return GameConstants.PROJECTILE_FUSE_GRENADE_TICKS + 30;
            default:
                return GameConstants.PROJECTILE_MAX_AGE_TICKS;
        }
    }
}