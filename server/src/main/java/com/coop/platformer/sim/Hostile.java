package com.coop.platformer.sim;

import com.coop.platformer.GameConstants;
import com.coop.platformer.sim.ai.NavAgent;

/**
 * Mutable simulation state of one pooled hostile body.  The Stage 5 half is
 * the collision body (spatial hash, armour, burn, slow); the Stage 6 half is
 * the AI: race/role/behavior, a {@link NavAgent} that owns ground movement,
 * and the target/attack state an enemy brain reads and writes each tick.
 *
 * <p>A hostile is either an AI unit ({@link #ai} set at spawn) or a static
 * Stage 5 hit box ({@code ai == null}); the simulation steps only the former,
 * so the combat benches keep their inert targets.
 */
public final class Hostile {
    public static final byte STATE_ALIVE = 0;
    public static final byte STATE_CORPSE = 3;

    public int poolIndex;
    public int entityId;
    /** Feet-centre x, subpixels. */
    public int posX;
    /** Feet y, subpixels; body spans {@code [posY, posY+heightSub)}. */
    public int posY;
    public int halfWidthSub;
    public int heightSub;
    /** Horizontal velocity, subpixels/tick (AI movement sync). */
    public int velX;
    /** Vertical velocity, subpixels/tick (AI movement sync). */
    public int velY;
    /** Armor rating 0..1000; drains penetration and mitigates damage. */
    public int armorPermille;
    public int health;
    public int maxHealth;
    public byte state = STATE_ALIVE;
    /** Body mass in grams; heavier bodies take less knock-back. */
    public int massGrams = GameConstants.BASE_MASS_GRAMS;
    /** Facing +1/-1; a corpse keeps its last facing. */
    public int facing = 1;
    /**
     * Ticks a corpse body persists before recycle (fade).  The hostile pool
     * count never grows past {@code MAX_HOSTILES} and the corpse budget
     * {@code CORPSE_LIMIT} fades the oldest bodies first, so a long fight
     * keeps the entity count bounded.
     */
    public int corpseTicks;
    /**
     * Monotonic death order for the corpse budget.  0 while alive; incremented
     * per killHostile so {@link Simulation#enforceCorpseBudget} can evict the
     * oldest corpses first when the count exceeds {@code CORPSE_LIMIT}.
     */
    public long deathOrder;
    /** True while an airborne kill is still falling to its resting spot. */
    public boolean corpseFalling;
    /** True while the fade-out window ({@code CORPSE_FADE_TICKS}) is running. */
    public boolean corpseFading;
    /** Ticks left in the fade-out; 0 while the corpse is solid on the ground. */
    public int corpseFadeTicks;
    /** Remaining damage-over-time (burn) applications. */
    public int burnTicks;
    /** Damage of one burn application, already armor-mitigated. */
    public int burnPerTick;
    /** How many ticks between burn applications (1 = every tick). */
    public int burnIntervalTicks;
    private int burnCooldown;
    /** Remaining slow (flame jet) applications; 0 = moving freely. */
    public int slowTicks;
    /** How much speed the body keeps while slowed, permille. */
    public int slowPermille;

    // ---- Stage 6 AI ----
    /** Ground movement owner; null for a static Stage 5 hit box. */
    public NavAgent ai;
    /** Index into {@link GameConstants#RACES}; the wire sends {@code RACES[raceIndex]}. */
    public int raceIndex;
    /** Index into {@link GameConstants#ROLES}. */
    public int roleIndex;
    /** Role behaviour shared across races. */
    public EnemyBehavior behavior;
    /** Owning simulation, for the brain to reach players and launch rounds. */
    public Simulation sim;

    /** Speed permille vs the base player speed (1000 = same). */
    public int movePermille = 1000;
    /** Melee damage. */
    public int damage;
    /** Acquisition range in pixels. */
    public int detectRangePx;
    /** Melee strike range in pixels. */
    public int attackRangePx;
    /** Delivery types a ranged unit cycles through per shot. */
    public int[] projectileTypes;
    /** Damage of one ranged hit. */
    public int projectileDamage;
    /** Ticks between ranged shots. */
    public int fireIntervalTicks;
    /** Vertical muzzle offset from the feet, pixels. */
    public int muzzleY;

    /** Slot of the currently targeted player, or -1. */
    public int targetSlot = -1;
    /** Ticks until the melee strike can connect again. */
    public int attackCooldown;
    /** Ticks until the next ranged shot. */
    public int fireCooldown;
    /** Stagger before re-planning after a failed path (path-loss). */
    public int repathCooldown;

    public void reset() {
        poolIndex = 0;
        entityId = 0;
        posX = 0;
        posY = 0;
        halfWidthSub = 0;
        heightSub = 0;
        velX = 0;
        velY = 0;
        armorPermille = 0;
        health = 0;
        maxHealth = 0;
        massGrams = GameConstants.BASE_MASS_GRAMS;
        state = STATE_ALIVE;
        facing = 1;
        corpseTicks = 0;
        deathOrder = 0;
        corpseFalling = false;
        corpseFading = false;
        corpseFadeTicks = 0;
        burnTicks = 0;
        burnPerTick = 0;
        burnIntervalTicks = 1;
        burnCooldown = 0;
        slowTicks = 0;
        slowPermille = 1000;
        ai = null;
        raceIndex = 0;
        roleIndex = 0;
        behavior = null;
        sim = null;
        movePermille = 1000;
        damage = 0;
        detectRangePx = 0;
        attackRangePx = 0;
        projectileTypes = null;
        projectileDamage = 0;
        fireIntervalTicks = 0;
        muzzleY = 0;
        targetSlot = -1;
        attackCooldown = 0;
        fireCooldown = 0;
        repathCooldown = 0;
    }

    /** Applies or refreshes a slow; the strongest slow wins. */
    public void applySlow(int permille, int ticks) {
        int p = Math.max(0, Math.min(1000, permille));
        if (p < this.slowPermille) {
            this.slowPermille = p;
        }
        this.slowTicks = Math.max(this.slowTicks, Math.max(0, ticks));
    }

    /** Decrements one slow tick; returns true while the body is slowed. */
    public boolean tickSlow() {
        if (slowTicks <= 0) {
            slowTicks = 0;
            slowPermille = 1000;
            return false;
        }
        slowTicks--;
        if (slowTicks <= 0) {
            slowTicks = 0;
            slowPermille = 1000;
            return false;
        }
        return slowPermille < 1000;
    }

    /** Applies one burn tick; returns the damage dealt (0 when not burning). */
    public int tickBurn() {
        if (burnTicks <= 0) {
            return 0;
        }
        if (burnCooldown > 0) {
            burnCooldown--;
            return 0;
        }
        burnTicks--;
        burnCooldown = Math.max(0, burnIntervalTicks - 1);
        int dealt = Math.max(0, Math.min(health, burnPerTick));
        health -= dealt;
        return dealt;
    }

    /** Ignites or extends a burn; never stacks above a few seconds. */
    public void applyBurn(int perTick, int ticks, int intervalTicks) {
        this.burnPerTick = Math.max(0, perTick);
        this.burnIntervalTicks = Math.max(1, intervalTicks);
        this.burnTicks = Math.min(6 * GameConstants.TICK_HZ / Math.max(1, intervalTicks),
                burnTicks + Math.max(0, ticks));
        this.burnCooldown = 0;
    }

    /** True when y is inside the body's vertical span. */
    public boolean containsY(int y) {
        return y >= posY && y < posY + heightSub;
    }
}
