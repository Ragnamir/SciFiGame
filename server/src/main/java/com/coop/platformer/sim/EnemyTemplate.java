package com.coop.platformer.sim;

/**
 * Immutable blueprint of one enemy unit: race and role indices plus the stats
 * a role plays with.  A role's behaviour (melee vs ranged) is the same for
 * every race; only the numbers and the body profile are per race.
 *
 * <p>Field layout is chosen so a template can be handed to the pooled
 * {@link Hostile} bodies at spawn time without the pool allocating anything.
 */
public final class EnemyTemplate {
    /** Index into {@link GameConstants#RACES}; the wire carries the id string. */
    public final int raceIndex;
    /** Index into {@link GameConstants#ROLES}. */
    public final int roleIndex;
    public final EnemyBehavior behavior;
    public final Mobility mobility;
    /** Body box, subpixels.  The nav agent collides with the same box. */
    public final int halfWidthSub;
    public final int bodyHeightSub;
    public final int health;
    /** Movement speed as a permille of the base player speed; 1000 = same. */
    public final int movePermille;
    public final int damage;
    /** Acquisition range of a player target, pixels. */
    public final int detectRangePx;
    /** Range of a melee strike, pixels. */
    public final int attackRangePx;
    /** Projectile delivery types a ranged unit draws from per shot. */
    public final int[] projectileTypes;
    /** Damage of one ranged hit (chips vs player base health). */
    public final int projectileDamage;
    /** Ticks between ranged shots. */
    public final int fireIntervalTicks;
    public final int armorPermille;
    /** Vertical aim offset of the muzzle from the feet, pixels. */
    public final int muzzleY;

    public EnemyTemplate(int raceIndex, int roleIndex, EnemyBehavior behavior, Mobility mobility,
                         int halfWidthSub, int bodyHeightSub, int health, int movePermille,
                         int damage, int detectRangePx, int attackRangePx,
                         int[] projectileTypes, int projectileDamage, int fireIntervalTicks,
                         int armorPermille, int muzzleY) {
        this.raceIndex = raceIndex;
        this.roleIndex = roleIndex;
        this.behavior = behavior;
        this.mobility = mobility;
        this.halfWidthSub = halfWidthSub;
        this.bodyHeightSub = bodyHeightSub;
        this.health = health;
        this.movePermille = movePermille;
        this.damage = damage;
        this.detectRangePx = detectRangePx;
        this.attackRangePx = attackRangePx;
        this.projectileTypes = projectileTypes;
        this.projectileDamage = projectileDamage;
        this.fireIntervalTicks = fireIntervalTicks;
        this.armorPermille = armorPermille;
        this.muzzleY = muzzleY;
    }
}