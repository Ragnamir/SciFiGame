package com.coop.platformer.sim;

/**
 * Mutable simulation state of one player slot.  Reused across joins so a
 * session never grows its working set.
 */
public final class PlayerState {
    public static final byte STATE_ALIVE = 0;
    public static final byte STATE_VAULT = 1;
    public static final byte STATE_DOWNED = 2;
    public static final byte STATE_CORPSE = 3;

    public int slot;
    public int playerId;
    public int entityId;
    public boolean active;

    public int configSeed;
    public int movePermille = 1000;
    public int jumpPermille = 1000;
    public int maxHealth = 100;

    public int posX;
    public int posY;
    public int velX;
    public int velY;
    public int facing = 1;
    public int health = 100;
    public byte state = STATE_ALIVE;
    public int lastInputSeq;

    public int moveX;
    public boolean jumpRequested;
    public boolean grounded;
    /** Mouse aim vector in world pixels (protobuf: aim_x/aim_y). */
    public int aimX;
    public int aimY;
    /** Latest raw buttons word the client sent this tick. */
    public int buttons;
    /** Jump button was held on the previous tick (rising edge detection). */
    public boolean prevJump;

    /** Desired crouch pose from the input buttons; the pose eases in over ticks. */
    public boolean crouchRequested;
    /** True while the hitbox is the crouch box (fully eased down). */
    public boolean crouching;
    /** Ticks remaining in the elastic crouch transition. */
    public int crouchTicks;
    /** Current hitbox height during and after the crouch ease. */
    public int crouchHeightSub;

    /** Ticks left in the committed vault; 0 while not vaulting. */
    public int vaultTicks;
    /** Subpixel x of the feet centre when the vault began. */
    public int vaultFromX;
    /** Subpixel x of the feet centre when the vault lands. */
    public int vaultToX;
    /** Subpixel feet height when the vault began. */
    public int vaultFromY;
    /** Subpixel feet height when the vault lands (the lip surface). */
    public int vaultToY;
    /** Total vault ticks this arc (stable snapshot of the constant). */
    public int vaultTotal;

    /** True when the archetype has a jet pack. */
    public boolean hasJet;
    /** Ticks of jet fuel left this burst; 0 unless airborne and burning. */
    public int jetFuel;

    /** True when the archetype owns a crouch pose (a separate hitbox, not squash). */
    public boolean canCrouch;

    /** True when the archetype is heavy (terminator): slow, tough, teleport jump. */
    public boolean heavy;
    /** Ticks until the teleport-jump is ready again (0 means ready). */
    public int teleportCooldown;
    /** True while the terminator power field is up and absorbing. */
    public boolean powerField;
    /** Ticks the power field stays off-line after it has been exhausted. */
    public int powerFieldCooldown;

    /** True while the committed vault arc is in flight. */
    public boolean vaulting() {
        return vaultTicks > 0;
    }

    /** True when the primary weapon is hold-to-fire. */
    public boolean primaryAuto;
    /** True when the secondary weapon is hold-to-fire. */
    public boolean secondaryAuto;
    /** Rate of the primary channel, permille of the base rate; 0 when absent. */
    public int primaryRatePermille;
    /** Rate of the secondary channel, permille of the base rate; 0 when absent. */
    public int secondaryRatePermille;
    /** True when the config actually carries a secondary weapon. */
    public boolean hasSecondary;
    /** Weapon id of the primary channel (delivery type lookup). */
    public String primaryId;
    /** Weapon id of the secondary channel; null when absent. */
    public String secondaryId;
    /** Damage of the primary hit, scaled by the config's damage permille. */
    public int primaryDamage;
    /** Damage of the secondary hit, scaled by the config's damage permille. */
    public int secondaryDamage;
    /** Primary button was held on the previous tick (click edge detection). */
    public boolean prevPrimary;
    /** Secondary button was held on the previous tick (click edge detection). */
    public boolean prevSecondary;
    /** Cooldown in ticks before the primary channel may fire again. */
    public int primaryCooldown;
    /** Cooldown in ticks before the secondary channel may fire again. */
    public int secondaryCooldown;
    /** Shots left in the primary magazine before a reload is required. */
    public int primaryMag;
    /** Shots left in the secondary magazine before a reload is required. */
    public int secondaryMag;
    /** Ticks of reload remaining on the primary channel (0 = not reloading). */
    public int primaryReload;
    /** Ticks of reload remaining on the secondary channel (0 = not reloading). */
    public int secondaryReload;
    /** Total shots attempted by each channel since spawn (for events/tests). */
    public int primaryShots;
    public int secondaryShots;

    public void reset() {
        playerId = 0;
        entityId = 0;
        active = false;
        configSeed = 0;
        movePermille = 1000;
        jumpPermille = 1000;
        maxHealth = 100;
        posX = 0;
        posY = 0;
        velX = 0;
        velY = 0;
        facing = 1;
        health = 100;
        state = STATE_ALIVE;
        lastInputSeq = 0;
        moveX = 0;
        jumpRequested = false;
        grounded = true;
        aimX = 0;
        aimY = 0;
        buttons = 0;
        prevJump = false;
        crouchRequested = false;
        crouching = false;
        crouchTicks = 0;
        crouchHeightSub = 0;
        vaultTicks = 0;
        vaultFromX = 0;
        vaultToX = 0;
        vaultFromY = 0;
        vaultToY = 0;
        vaultTotal = 0;
        hasJet = false;
        jetFuel = 0;
        canCrouch = false;
        heavy = false;
        teleportCooldown = 0;
        powerField = false;
        powerFieldCooldown = 0;
        primaryAuto = false;
        secondaryAuto = false;
        primaryRatePermille = 0;
        secondaryRatePermille = 0;
        hasSecondary = false;
        primaryId = null;
        secondaryId = null;
        primaryDamage = 0;
        secondaryDamage = 0;
        prevPrimary = false;
        prevSecondary = false;
        primaryCooldown = 0;
        secondaryCooldown = 0;
        primaryMag = 0;
        secondaryMag = 0;
        primaryReload = 0;
        secondaryReload = 0;
        primaryShots = 0;
        secondaryShots = 0;
    }
}
