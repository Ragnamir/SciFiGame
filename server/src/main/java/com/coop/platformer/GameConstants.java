package com.coop.platformer;

/**
 * Single versioned source of truth for contract values shared by the server,
 * the headless client and the asset generators.  The exported copy lives in
 * protocol/game_constants.json and is cross-checked by ConstantsContractTest.
 */
public final class GameConstants {
    private GameConstants() {
    }

    public static final int PROTOCOL_VERSION = 1;
    public static final int TICK_HZ = 30;
    public static final long TICK_NANOS = 1_000_000_000L / TICK_HZ;
    public static final int MAX_PLAYERS = 4;

    /** Fixed point: 16 subpixels per world pixel, y axis points up. */
    public static final int SUBPIXELS_PER_PIXEL = 16;
    public static final int MAX_ENTITIES = 64;
    public static final int COMMAND_QUEUE_CAPACITY = 4096;
    public static final int MAX_COMMANDS_PER_TICK = 512;
    public static final int MAX_INPUTS_PER_TICK = 3;
    public static final int FULL_SNAPSHOT_INTERVAL_TICKS = TICK_HZ * 5;
    public static final int TIME_SYNC_INTERVAL_TICKS = TICK_HZ;
    public static final int ATTACH_TIMEOUT_TICKS = TICK_HZ * 10;
    /** Wall-clock budget for an HTTP join to reach a WebSocket and attach. */
    public static final long ATTACH_TIMEOUT_MS = 10_000L;
    /**
     * How long a stopped session stays in the registry so a client can still
     * read its final {@code STOPPED} status.  After this window the world is
     * released; without it every finished session would pin a world forever.
     */
    public static final long STOPPED_SESSION_RETENTION_MS = 300_000L;
    public static final int OUTBOUND_SLOTS = 4;
    public static final int OUTBOUND_SLOT_BYTES = 8192;
    public static final int OUTBOUND_FLUSH_INTERVAL_MS = 5;
    public static final int TICK_METRIC_WINDOW = 2048;
    public static final int MAX_FRAME_BYTES = 64 * 1024;

    public static final int PLAYER_HITBOX_WIDTH = 28;
    public static final int PLAYER_HITBOX_STANDING = 88;
    public static final int PLAYER_HITBOX_CROUCH = 44;

    /**
     * The world is endless, so there is no global x range: the loaded window
     * reported in {@code WorldInfo.minX/maxX} is the only horizontal bound.
     */
    public static final int GROUND_Y = 0;
    public static final int MOVE_SPEED_PX = 240;
    public static final int GRAVITY_PX = 1800;
    public static final int JUMP_SPEED_PX = 620;

    /**
     * Stage 0 tuning.  Jump apex is derived from speed and gravity, so
     * {@code JUMP_BASE_PX} is the guaranteed apex and {@code COVER_STD_PX} is
     * deliberately higher: a base jump can never clear standard cover.
     */
    public static final int JUMP_BASE_PX = 106;
    public static final int JUMP_HEAVY_PX = 192;
    public static final int COVER_STD_PX = 128;
    public static final int CROUCH_TRANSITION_TICKS = 6;
    /** Crouched horizontal speed: 50 % of the standing base. */
    public static final int CROUCH_SPEED_PERMILLE = 500;
    /** Highest forward ledge a vault can clear, in pixels. */
    public static final int VAULT_MAX_LIP_PX = 48;
    /** Duration of the committed vault state, in ticks. */
    public static final int VAULT_TICKS = 12;
    /** How many ticks a rancevik jet burst can burn after the jump boost. */
    public static final int JET_FUEL_TICKS = 5;
    /** Vertical acceleration of the jet while burning. */
    public static final int JET_THRUST_ACCEL_PX = 3600;
    /** Clamp on vertical speed while the jet burns, so a burst is finite. */
    public static final int JET_MAX_VEL_PX = 700;
    // Archetype mechanics (mirrored from protocol/game_constants.json).
    /** Rounds a ranged weapon holds before a reload; total ammo is unlimited. */
    public static final int MAGAZINE_CAPACITY = 30;
    /** Reload duration; a weapon cannot fire while reloading. */
    public static final int MAGAZINE_RELOAD_TICKS = 90;
    /** Terminator teleport replaces jump: reach and cooldown. */
    public static final int TELEPORT_RANGE_PX = 120;
    public static final int TELEPORT_COOLDOWN_TICKS = 120;
    /** Terminator power field eats this much fixed damage, then goes off-line. */
    public static final int POWER_FIELD_ABSORB = 25;
    public static final int POWER_FIELD_OFF_TICKS = 300;
    /** Terminator is the heavy outlier: a bigger health pool, slower movement. */
    public static final int TERMINATOR_HEALTH = 180;
    /** Terminator move budget, permille of the base move speed. */
    public static final int BASE_MOVE_TERMINATOR_PERMILLE = 550;
    /** Terminator jump budget, permille of the base jump; teleport replaces it. */
    public static final int BASE_JUMP_TERMINATOR_PERMILLE = 460;
    /** Stage 9 pins the base camera zoom at 1.5x until a playtest says otherwise. */
    public static final int ZOOM_BASE_PERMILLE = 1500;
    public static final int SECTION_SIZE_PX = 1024;
    public static final int PREGENERATION_DEPTH = 3;

    /** Stage 5 projectile tuning (TBD-17 provisional values, first playtest pass). */
    public static final int PROJECTILE_SPEED_BULLET_PX = 900;
    public static final int PROJECTILE_SPEED_PLASMA_PX = 320;
    public static final int PROJECTILE_RADIUS_PLASMA_PX = 8;
    public static final int PROJECTILE_SPEED_MAX_ROCKET_PX = 480;
    public static final int PROJECTILE_SPLASH_ROCKET_PX = 48;
    public static final int PROJECTILE_V0_GRENADE_PX = 380;
    public static final int PROJECTILE_BOUNCE_GRENADE_PERMILLE = 450;
    public static final int PROJECTILE_FUSE_GRENADE_TICKS = 90;
    public static final int PROJECTILE_SPLASH_GRENADE_PX = 40;
    public static final int PROJECTILE_PELLETS = 5;
    public static final int PROJECTILE_SPREAD_PELLET_MILLI_RAD = 90;
    public static final int PROJECTILE_MAX_AGE_TICKS = 120;
    /** Homing missiles acquire a target within this radius, px. */
    public static final int PROJECTILE_HOMING_ACQUIRE_PX = 200;
    /** Max course change of a homing missile per tick, milli-radians. */
    public static final int PROJECTILE_HOMING_TURN_MILLI_RAD = 120;
    /** How many droplets one flame-thrower shot emits into its cone. */
    public static final int PROJECTILE_FLAME_DROPLETS = 3;
    /** Full cone angle of a flame-jet burst, milli-radians. */
    public static final int PROJECTILE_SPREAD_FLAME_MILLI_RAD = 90;
    /** How much a flame-jet body still moves while slowed, permille. */
    public static final int SLOW_FLAME_PERMILLE = 500;
    /** How long one flame-jet slow application lasts, ticks. */
    public static final int SLOW_FLAME_TICKS = 30;

    /** Stage 5 armor and penetration. */
    public static final int ARMOR_MITIGATION_PERMILLE = 15;
    /** Spacial hash cell size for neighbor, ray and blast queries. */
    public static final int SPATIAL_CELL_PX = 64;
    /** Upper bound on live projectiles (the Stage 5 load bench uses 200-400). */
    public static final int MAX_PROJECTILES = 512;
    /** Upper bound on active hostiles for hit queries (the load bench uses 500). */
    public static final int MAX_HOSTILES = 512;

    /**
     * Stage 7 corpse budget (accepted values, see PLAN §7).  Global corpse cap:
     * when the count exceeds this, the oldest bodies are faded over
     * {@link #CORPSE_FADE_TICKS} and returned to the hostile pool, so a long
     * fight never grows the entity count past MAX_HOSTILES.
     */
    public static final int CORPSE_LIMIT = 48;
    /** How long a normal corpse lies visible before its fade-out starts, ticks. */
    public static final int CORPSE_LINGER_TICKS = 90;
    /** Duration of the corpse fade-out (~0.5 s at 30 Hz). */
    public static final int CORPSE_FADE_TICKS = TICK_HZ / 2;
    /** How long a hive (swarm) corpse lies before its fast fade, ticks. */
    public static final int CORPSE_SWARM_LINGER_TICKS = TICK_HZ;
    /** Horizontal shove a ramming body gives a corpse it runs into, px/s. */
    public static final int CORPSE_RAM_SPEED_PX = 140;
    /** Ground drag on a sliding corpse, permille of speed kept per tick. */
    public static final int CORPSE_SLIDE_FRICTION_PERMILLE = 860;
    /** Upper bound on live particles (blood, sparks, debris) in the pool. */
    public static final int MAX_PARTICLES = 256;

    /** Stage 5 cover: a low wall below the crouched eye line. */
    public static final int COVER_LOW_PX = 64;
    /** Melee sector half-angle in milli-radians (a wide forearm sweep). */
    public static final int MELEE_ARC_MILLI_RAD = 1200;
    /** How much a frontal shield block absorbs, in permille. */
    public static final int SHIELD_BLOCK_PERMILLE = 700;
    /** Knock-back applied by a shield bash, px/s. */
    public static final int SHIELD_BASH_KNOCKBACK_PX = 420;

    public static final int PROJECTILE_SPEED_BULLET_SUB_PER_TICK =
            PROJECTILE_SPEED_BULLET_PX * SUBPIXELS_PER_PIXEL / TICK_HZ;
    public static final int PROJECTILE_SPEED_PLASMA_SUB_PER_TICK =
            PROJECTILE_SPEED_PLASMA_PX * SUBPIXELS_PER_PIXEL / TICK_HZ;
    public static final int PROJECTILE_SPEED_MAX_ROCKET_SUB_PER_TICK =
            PROJECTILE_SPEED_MAX_ROCKET_PX * SUBPIXELS_PER_PIXEL / TICK_HZ;
    public static final int PROJECTILE_V0_GRENADE_SUB_PER_TICK =
            PROJECTILE_V0_GRENADE_PX * SUBPIXELS_PER_PIXEL / TICK_HZ;
    public static final int PROJECTILE_SPLASH_ROCKET_SUB = PROJECTILE_SPLASH_ROCKET_PX * SUBPIXELS_PER_PIXEL;
    public static final int PROJECTILE_SPLASH_GRENADE_SUB = PROJECTILE_SPLASH_GRENADE_PX * SUBPIXELS_PER_PIXEL;
    public static final int SHIELD_BASH_KNOCKBACK_SUB_PER_TICK =
            SHIELD_BASH_KNOCKBACK_PX * SUBPIXELS_PER_PIXEL / TICK_HZ;

    /** Stage 2 tile grid: sections are stitched from square tiles. */
    public static final int TILE_PX = 32;
    public static final int SECTION_TILES = SECTION_SIZE_PX / TILE_PX;
    public static final int WORLD_HEIGHT_TILES = 20;
    /**
     * Navigation tuning.  A climb is a step up of at most two tiles; anything
     * higher needs a jump (three tiles, just under the 106 px apex), and a gap
     * wider than four tiles cannot be crossed at all.
     */
    public static final int NAV_CLIMB_TILES = 2;
    public static final int NAV_JUMP_TILES = 3;
    public static final int NAV_GAP_TILES = 4;
    /** Empty tiles needed above a surface for a standing creature (88 px). */
    public static final int STAND_HEADROOM_TILES = 3;
    /** A swarm creature fits through a one-tile passage. */
    public static final int SWARM_HEADROOM_TILES = 1;

    public static final int STAT_JITTER_PERMILLE = 300;
    /** Base stat line before the +/-30% jitter in {@code ConfigFactory}. */
    public static final int BASE_HEALTH = 100;
    public static final int BASE_MASS_GRAMS = 80_000;
    public static final int BASE_MOVE_PERMILLE = 1000;
    public static final int BASE_JUMP_PERMILLE = 1000;
    public static final int SPAWN_SPACING_PX = 96;
    public static final int MAX_NAME_LENGTH = 24;
    public static final int DEFAULT_SEED = 1;
    public static final int EVENT_RING_CAPACITY = 256;

    public static final String[] RACES =
            {"rebels", "hive", "mech", "xenos", "undying"};
    public static final String[] ROLES =
            {"runner", "melee", "shooter", "flyer", "shield", "heavy"};
    public static final String[] PLAYER_ARCHETYPES =
            {"desantnik", "rancevik", "terminator", "bibliarius", "tehdesantnik", "medik"};
    /**
     * Archetype weights out of 1000, mirrored from archetype_weights_permille.
     * Stage 11 R1 gates generation to the two shipping archetypes; the other
     * four stay published in the roster but carry weight zero until a later
     * stage flips them on.
     */
    public static final int DESANTNIK_WEIGHT_PERMILLE = 600;
    public static final int RANCEVIK_WEIGHT_PERMILLE = 400;
    public static final String[] ENTITY_STATES = {"ALIVE", "VAULT", "DOWNED", "CORPSE"};
    /**
     * Ranged ammunition types.  The only thing code knows about ammo — a weapon's
     * choice of type is loadout data, adding a type is a code and contract change.
     */
    public static final String[] PROJECTILE_TYPES =
            {"bullet", "plasma", "laser", "rocket", "grenade", "pellet", "droplet"};
    public static final String[] WEAPONS = {
            "bolt_pistol", "plasma_pistol", "las_pistol", "sword", "shield",
            "bolter", "plasma_gun", "lasgun", "flamethrower"};
    public static final String[] SPRITE_PARTS = {
            "torso_stand", "torso_2h", "torso_crouch", "torso_crouch_2h", "torso_stand_t1",
            "torso_stand_t2", "torso_2h_t1", "torso_2h_t2", "helmet_closed", "helmet_visor",
            "helmet_light", "backpack_empty", "backpack_pack", "backpack_jet", "bolt_pistol",
            "plasma_pistol", "las_pistol", "sword", "shield", "bolter", "plasma_gun", "lasgun",
            "flamethrower"};

    /** GameEvent.kind values; mirrored by the client's event dispatcher. */
    public static final int EVENT_PLAYER_JOINED = 1;
    public static final int EVENT_PLAYER_LEFT = 2;
    public static final int EVENT_WORLD_STARTED = 3;
    public static final int EVENT_WORLD_STOPPED = 4;
    public static final int EVENT_PLAYER_DIED = 5;
    public static final int EVENT_PROP_BROKEN = 6;
    public static final int EVENT_SHOT_FIRED = 7;
    /** A projectile impacted a solid or a target; carries position and type. */
    public static final int EVENT_PROJECTILE_IMPACT = 8;
    /** An area blast resolved (rocket/grenade); carries centre and radius. */
    public static final int EVENT_EXPLOSION = 9;
    /** A melee swing connected; carries the target entity id. */
    public static final int EVENT_MELEE_HIT = 10;
    /** A hostile died; carries its entity id and the death position. */
    public static final int EVENT_ENEMY_DIED = 11;

    public static final int SPEED_SUB_PER_TICK = MOVE_SPEED_PX * SUBPIXELS_PER_PIXEL / TICK_HZ;
    public static final int GRAVITY_SUB_PER_TICK2 =
            GRAVITY_PX * SUBPIXELS_PER_PIXEL / (TICK_HZ * TICK_HZ);
    public static final int JUMP_SUB_PER_TICK = JUMP_SPEED_PX * SUBPIXELS_PER_PIXEL / TICK_HZ;
    public static final int JET_THRUST_SUB_PER_TICK2 =
            JET_THRUST_ACCEL_PX * SUBPIXELS_PER_PIXEL / (TICK_HZ * TICK_HZ);
    public static final int JET_MAX_VEL_SUB_PER_TICK =
            JET_MAX_VEL_PX * SUBPIXELS_PER_PIXEL / TICK_HZ;

    /**
     * Stage 10.5 audio mix (TBD-18).  Values are data: the client reads the
     * same numbers from {@code audio} in protocol/game_constants.json, and
     * ConstantsContractTest enforces the mirror.  Tuning happens in the JSON,
     * never in audio.js.
     */
    /** Master bus gain before category gains, permille. */
    public static final int AUDIO_MASTER_GAIN_PERMILLE = 900;
    /** SFX bus gain applied on top of the master, permille. */
    public static final int AUDIO_SFX_GAIN_PERMILLE = 1000;
    /** UI bus gain applied on top of the master, permille. */
    public static final int AUDIO_UI_GAIN_PERMILLE = 900;
    /** Music bus gain applied on top of the master, permille. */
    public static final int AUDIO_MUSIC_GAIN_PERMILLE = 800;
    /** Simultaneous-voice cap: soft-stop the loudest voice when exceeded. */
    public static final int AUDIO_VOICE_CAP = 16;
    /** Cooldown between EVENT_SHOT_FIRED sounds, ticks. */
    public static final int AUDIO_SHOT_FIRED_COOLDOWN_TICKS = 4;
    /** Cooldown between EVENT_MELEE_HIT sounds, ticks. */
    public static final int AUDIO_MELEE_HIT_COOLDOWN_TICKS = 6;
    /** Distance below which a sound plays at full volume, px. */
    public static final int AUDIO_FULL_DIST_PX = 100;
    /** Distance beyond which a sound is silent, px. */
    public static final int AUDIO_MAX_DIST_PX = 1200;
    /** Horizontal offset beyond which panning is clamped to hard left/right, px. */
    public static final int AUDIO_PAN_MAX_PX = 800;
}
