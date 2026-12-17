package com.coop.platformer.sim;

/** Mutable simulation state of one pooled projectile, reused across shots. */
public final class Projectile {
    public static final byte STATE_ALIVE = 0;
    public static final byte STATE_DEAD = 1;

    public int poolIndex;
    public int entityId;
    /** {@link WeaponProfile#TYPE_BULLET} etc. */
    public byte type;
    /** Owning player entity id; 0 for an enemy-launched round. */
    public int ownerEntityId;
    /** Faction of the launcher: 1 = players, 2 = hostiles (friendly fire off). */
    public int friendly;
    /** Centre position, subpixels. */
    public int posX;
    public int posY;
    public int velX;
    public int velY;
    /** Rocket acceleration cap in subpixels per tick; 0 = no accel. */
    public int maxSpeedSub;
    /** Damage of one direct hit. */
    public int damage;
    /** Range remaining in subpixels before the round self-despawns. */
    public int rangeLeft;
    /** Penetration reserve; hits drain it and a hit that empties it stops. */
    public int penetration;
    /** Fuse ticks left for grenades; -1 when not fusing. */
    public int fuseTicks;
    /** How much vertical speed a grenade bounce keeps, permille. */
    public int bouncePermille;
    /** True for a homing delivery: steers toward the nearest live body. */
    public boolean homing;
    /** Pool index of the acquired target, or -1 while still searching. */
    public int homingTarget = -1;
    public byte state = STATE_ALIVE;
    /** Age in ticks; a hard cap recycles stale rounds. */
    public int ageTicks;

    /** Hit radius of this delivery in subpixels (collision and splash). */
    public int radiusSub() {
        return WeaponProfile.radiusSub(type);
    }

    public void reset() {
        poolIndex = 0;
        entityId = 0;
        type = 0;
        ownerEntityId = 0;
        friendly = 0;
        posX = 0;
        posY = 0;
        velX = 0;
        velY = 0;
        maxSpeedSub = 0;
        damage = 0;
        rangeLeft = 0;
        penetration = 0;
        fuseTicks = -1;
        bouncePermille = 0;
        homing = false;
        homingTarget = -1;
        state = STATE_ALIVE;
        ageTicks = 0;
    }
}
