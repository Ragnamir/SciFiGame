package com.coop.platformer.sim;

import com.coop.platformer.GameConstants;

/**
 * One pooled particle (blood, spark or debris) reused across the tick loop.
 * Stage 7 routes every "juice" effect — the blood of a dying body, the sparks
 * of an impact, the debris of a shove — through the same pool, so the client
 * owns a single particle layer and the server stays allocation free.
 *
 * <p>Like projectiles, particles are a wholesale-replaced wire layer: no
 * per-link delta baseline, the client redraws them from each frame.
 */
public final class Particle {
    /** Blood droplets burst from a dying body (dark red, short lived). */
    public static final int TYPE_BLOOD = 0;
    /** Spark flashes at a projectile/melee impact point. */
    public static final int TYPE_SPARK = 1;
    /** Small debris chunks thrown by a hard shove or blast. */
    public static final int TYPE_DEBRIS = 2;

    /** Ticks after which the particle fades and returns to the pool. */
    public static final int TICKS_BLOOD = 18;
    public static final int TICKS_SPARK = 8;
    public static final int TICKS_DEBRIS = 14;

    public int poolIndex;
    public int entityId;
    public byte type;
    /** Centre position, subpixels (y grows up). */
    public int posX;
    public int posY;
    public int velX;
    public int velY;
    /** Ticks left before the particle recycles. */
    public int lifeTicks;

    public void reset() {
        poolIndex = 0;
        entityId = 0;
        type = 0;
        posX = 0;
        posY = 0;
        velX = 0;
        velY = 0;
        lifeTicks = 0;
    }

    /** Lifetime in ticks for a particle kind. */
    public static int lifetimeFor(int type) {
        switch (type) {
            case TYPE_BLOOD:
                return TICKS_BLOOD;
            case TYPE_SPARK:
                return TICKS_SPARK;
            case TYPE_DEBRIS:
            default:
                return TICKS_DEBRIS;
        }
    }

    /** Drag on horizontal velocity, permille kept per tick. */
    public static int dragPermille(int type) {
        return type == TYPE_BLOOD ? 700 : 860;
    }

    /** Whether the kind is subject to gravity. */
    public static boolean gravity(int type) {
        return type == TYPE_BLOOD || type == TYPE_DEBRIS;
    }
}