package com.coop.platformer.sim;

import com.coop.platformer.GameConstants;
import com.coop.platformer.sim.ai.NavAgent;

/**
 * Fixed-step authoritative simulation.  The body walks, climbs and falls on the
 * same tile geometry the navigation graph is built from, and the Stage 4 player
 * mechanics live here: a separate crouch pose, the committed ledge vault, the
 * rancevik jet burst and two independent fire channels.
 *
 * <p>{@link #step()} allocates nothing: every tile query is an array lookup into
 * the already generated window and every scratch value is a field.
 */
public final class Simulation {
    private static final int SUB = GameConstants.SUBPIXELS_PER_PIXEL;
    private static final int TILE_SUB = GameConstants.TILE_PX * SUB;
    private static final int HALF_WIDTH = GameConstants.PLAYER_HITBOX_WIDTH * SUB / 2;
    private static final int STAND_HEIGHT = GameConstants.PLAYER_HITBOX_STANDING * SUB;
    private static final int CROUCH_HEIGHT = GameConstants.PLAYER_HITBOX_CROUCH * SUB;
    private static final int FLOOR_Y = Section.MIN_LEVEL * TILE_SUB;
    private static final int CROUCH_STEP = (STAND_HEIGHT - CROUCH_HEIGHT)
            / Math.max(1, GameConstants.CROUCH_TRANSITION_TICKS);
    private static final int CROUCH_STEP_REM = (STAND_HEIGHT - CROUCH_HEIGHT)
            - CROUCH_STEP * Math.max(1, GameConstants.CROUCH_TRANSITION_TICKS);

    private final World world;
    private final PlayerState[] players = new PlayerState[GameConstants.MAX_PLAYERS];
    private final Projectile[] projectiles = new Projectile[GameConstants.MAX_PROJECTILES];
    private final Hostile[] hostiles = new Hostile[GameConstants.MAX_HOSTILES];
    private final NavAgent[] pooledAgents = new NavAgent[GameConstants.MAX_HOSTILES];
    /** Stage 7 unified particle pool: blood, sparks and debris share it. */
    private final Particle[] particles = new Particle[GameConstants.MAX_PARTICLES];
    private final SpatialHash spatial = new SpatialHash();
    private int projectileCount;
    private int hostileCount;
    private int particleCount;
    private int nextEntityId = 1;
    private long tick;
    private int nodeCapacity;
    private WaveSpawner waveSpawner;
    /** Number of bodies currently in {@code STATE_CORPSE} in the hostile pool. */
    private int corpseCount;
    /** Monotonic death counter; {@link Hostile#deathOrder} values come from it. */
    private long corpseOrder;
    /** Cheap LCG for particle spread (the movement tick needs no allocation). */
    private long particleLcg = 0x9E37_79B9_7F4A_7C15L;
    private static final int PARTICLE_RAM_SUB =
            GameConstants.CORPSE_RAM_SPEED_PX * SUB / GameConstants.TICK_HZ;
    /**
     * Index of the hive (swarm) race in {@link GameConstants#RACES}; swarm
     * bodies recycle faster than the other races (a "cheap chaff" readability
     * rule).  The race array is ordered literal, so the position is stable.
     */
    private static final int RACE_HIVE_INDEX = indexOf(GameConstants.RACES, "hive");
    /** Entity ids below this floor are not particles (players, hostiles, shots). */
    static final int PARTICLE_BASE_ID = 100_000;

    /** Shot event ring; reused every tick so a fire channel never allocates. */
    private static final int EVENT_CAPACITY = GameConstants.EVENT_RING_CAPACITY;
    private final int[] shootEventKind = new int[EVENT_CAPACITY];
    private final int[] shootEventTick = new int[EVENT_CAPACITY];
    private final int[] shootEventEntity = new int[EVENT_CAPACITY];
    private final int[] shootEventOther = new int[EVENT_CAPACITY];
    private final int[] shootEventX = new int[EVENT_CAPACITY];
    private final int[] shootEventY = new int[EVENT_CAPACITY];
    private int shootEventCount;

    public Simulation(World world) {
        this.world = world;
        for (int i = 0; i < players.length; i++) {
            players[i] = new PlayerState();
            players[i].slot = i;
            players[i].reset();
        }
        for (int i = 0; i < projectiles.length; i++) {
            projectiles[i] = new Projectile();
            projectiles[i].poolIndex = i;
        }
        for (int i = 0; i < hostiles.length; i++) {
            hostiles[i] = new Hostile();
            hostiles[i].poolIndex = i;
        }
        for (int i = 0; i < particles.length; i++) {
            particles[i] = new Particle();
            particles[i].poolIndex = i;
        }
        this.nodeCapacity = world.nav().nodeCapacity();
    }

    public World world() {
        return world;
    }

    public long tick() {
        return tick;
    }

    public PlayerState player(int slot) {
        return players[slot];
    }

    public PlayerState spawn(int slot, int playerId, CharacterConfig config) {
        PlayerState p = players[slot];
        p.reset();
        p.active = true;
        p.playerId = playerId;
        p.entityId = nextEntityId++;
        p.configSeed = config.configSeed();
        p.maxHealth = config.stats().health();
        p.health = p.maxHealth;
        p.movePermille = config.stats().movePermille();
        p.jumpPermille = config.stats().jumpPermille();
        p.posX = world.spawnX(slot + 1) * SUB;
        p.posY = GameConstants.GROUND_Y;
        p.facing = 1;
        p.grounded = true;
        p.crouchHeightSub = STAND_HEIGHT;
        p.canCrouch = ConfigFactory.canCrouch(config.archetype());
        p.hasJet = ConfigFactory.hasJet(config.archetype());
        p.jetFuel = 0;
        p.primaryAuto = config.primary() != null && config.primary().autoFire();
        p.primaryRatePermille = config.primary() == null ? 0 : config.primary().ratePermille();
        p.hasSecondary = config.secondary() != null;
        p.secondaryAuto = config.secondary() != null && config.secondary().autoFire();
        p.secondaryRatePermille = config.secondary() == null ? 0 : config.secondary().ratePermille();
        p.primaryId = config.primary() == null ? null : config.primary().id();
        p.secondaryId = config.secondary() == null ? null : config.secondary().id();
        p.primaryDamage = WeaponProfile.scaledDamage(config.primary());
        p.secondaryDamage = WeaponProfile.scaledDamage(config.secondary());
        p.primaryCooldown = 0;
        p.secondaryCooldown = 0;
        p.heavy = ConfigFactory.isHeavy(config.archetype());
        p.teleportCooldown = 0;
        // A heavy body may spawn with its power field up (loadout option); the
        // field tech is a terminator-only trait, everyone else starts with it
        // off and cannot raise it.
        p.powerField = p.heavy && WeaponProfile.isPowerField(
                config.secondary() == null ? config.primary().id()
                        : config.secondary().id());
        p.powerFieldCooldown = 0;
        p.primaryMag = WeaponProfile.magazineCapacity(p.primaryId);
        p.primaryReload = 0;
        p.secondaryMag = WeaponProfile.magazineCapacity(p.secondaryId);
        p.secondaryReload = 0;
        return p;
    }

    public void despawn(int slot) {
        players[slot].reset();
    }

    /** Legacy convenience: mouse aim defaults to a forward horizontal vector. */
    public void applyInput(int slot, int seq, int moveX, int moveY, int buttons) {
        applyInput(slot, seq, moveX, moveY, moveX != 0 ? moveX : 1, 0, buttons);
    }

    public void applyInput(int slot, int seq, int moveX, int moveY,
                       int aimX, int aimY, int buttons) {
        PlayerState p = players[slot];
        if (!p.active || seq <= p.lastInputSeq) {
            return;
        }
        p.lastInputSeq = seq;
        p.moveX = Math.max(-1, Math.min(1, moveX));
        if (p.moveX != 0) {
            p.facing = p.moveX;
        }
        p.aimX = aimX;
        p.aimY = aimY;
        p.buttons = buttons;
        p.crouchRequested = (buttons & Buttons.CROUCH) != 0 && p.canCrouch;
    }

    /** Advances one fixed tick.  Allocation free apart from a section slide. */
    public void step() {
        tick++;
        rebuildSpatial();
        for (int i = 0; i < players.length; i++) {
            PlayerState p = players[i];
            if (!p.active) {
                continue;
            }
            updatePose(p);
            updateVault(p);
            updateJet(p);
            updateFireChannels(p);
            int speed = speedFor(p);
            p.velX = p.moveX * speed;
            boolean jumpPressed = (p.buttons & Buttons.JUMP) != 0;
            if (jumpPressed && !p.prevJump && p.grounded) {
                if (p.heavy && p.teleportCooldown == 0) {
                    // The terminator's jump input is a short blink: it teleports
                    // forward instead of leaving the ground, then cools down.
                    teleportBlink(p);
                } else {
                    p.velY = GameConstants.JUMP_SUB_PER_TICK * p.jumpPermille / 1000;
                    p.grounded = false;
                }
            }
            if (p.teleportCooldown > 0) {
                p.teleportCooldown--;
            }
            if (p.powerFieldCooldown > 0) {
                p.powerFieldCooldown--;
                if (p.powerFieldCooldown == 0 && p.heavy) {
                    // The field comes back up from its overload downtime.
                    p.powerField = true;
                }
            }
            p.prevJump = jumpPressed;
            if (!p.vaulting()) {
                p.velY -= GameConstants.GRAVITY_SUB_PER_TICK2;
            }
            // The burst only pushes while airborne and the jump button is held:
            // a released button stops the burn, and a grounded body keeps its
            // fuel full and must not hover off the deck on a held button.
            if (p.jetFuel > 0 && !p.grounded && jumpPressed) {
                p.velY += GameConstants.JET_THRUST_SUB_PER_TICK2;
                if (p.velY > GameConstants.JET_MAX_VEL_SUB_PER_TICK) {
                    p.velY = GameConstants.JET_MAX_VEL_SUB_PER_TICK;
                }
            }

            p.posX += p.velX;
            resolveHorizontal(p);

            int previousY = p.posY;
            p.posY += p.velY;
            resolveVertical(p, previousY);
            if (p.posY < FLOOR_Y) {
                p.posY = FLOOR_Y;
                p.velY = 0;
                p.grounded = true;
            }
            if (!p.vaulting()) {
                slideWindow(p);
            }
            clampToWindow(p);
        }
        stepCombat();
        stepEnemies();
        stepCorpses();
        stepParticles();
        enforceCorpseBudget();
        stepWaves();
    }

    /** Crouch eases the hitbox down (a real pose, never a squash). */
    private void updatePose(PlayerState p) {
        if (!p.canCrouch) {
            p.crouching = false;
            p.crouchTicks = 0;
            p.crouchHeightSub = STAND_HEIGHT;
            return;
        }
        if (p.crouchRequested && !p.crouching) {
            p.crouching = true;
            p.crouchTicks = GameConstants.CROUCH_TRANSITION_TICKS;
        } else if (!p.crouchRequested && p.crouching) {
            p.crouching = false;
            p.crouchTicks = GameConstants.CROUCH_TRANSITION_TICKS;
        }
        if (p.crouchTicks > 0) {
            p.crouchTicks--;
            int target = p.crouching ? CROUCH_HEIGHT : STAND_HEIGHT;
            if (p.crouchHeightSub < target) {
                p.crouchHeightSub = Math.min(target,
                        p.crouchHeightSub + CROUCH_STEP + CROUCH_STEP_REM);
            } else if (p.crouchHeightSub > target) {
                p.crouchHeightSub = Math.max(target,
                        p.crouchHeightSub - CROUCH_STEP - CROUCH_STEP_REM);
            }
        } else {
            p.crouchHeightSub = p.crouching ? CROUCH_HEIGHT : STAND_HEIGHT;
        }
    }

    private int speedFor(PlayerState p) {
        int permille = p.crouching ? GameConstants.CROUCH_SPEED_PERMILLE : 1000;
        return GameConstants.SPEED_SUB_PER_TICK * p.movePermille * permille / 1_000_000;
    }

    /**
     * Committed ledge vault.  The state is entered when a grounded body walks
     * into a wall whose top is at most {@code VAULT_MAX_LIP_PX} above the feet:
     * the top of that blocking wall is the lip.  The arc is a straight lerp so
     * the hitbox never clips, and the rest of the simulation treats a vaulting
     * body as untargetable-weapons off.
     */
    private void updateVault(PlayerState p) {
        if (p.vaulting()) {
            p.vaultTicks--;
            if (p.vaultTicks <= 0) {
                p.posX = p.vaultToX;
                p.posY = p.vaultToY;
                p.state = PlayerState.STATE_ALIVE;
                p.vaultTicks = 0;
                p.grounded = true;
                return;
            }
            int t = p.vaultTotal - p.vaultTicks;
            int total = Math.max(1, p.vaultTotal);
            p.posX = p.vaultFromX + (p.vaultToX - p.vaultFromX) * t / total;
            p.posY = p.vaultFromY + (p.vaultToY - p.vaultFromY) * t / total;
            return;
        }
        if (p.state != PlayerState.STATE_ALIVE || !p.grounded) {
            return;
        }
        int dir = p.moveX != 0 ? p.moveX : p.facing;
        if (dir == 0) {
            return;
        }
        int col = Math.floorDiv(p.posX + dir * HALF_WIDTH, TILE_SUB);
        int feetRow = Math.floorDiv(p.posY, TILE_SUB);
        int chestRow = Math.floorDiv(p.posY + p.crouchHeightSub / 2, TILE_SUB);
        int lipSub = GameConstants.VAULT_MAX_LIP_PX * SUB;
        // The wall the feet are blocked by; climb its face to the real top,
        // which is the lip a vault lands on.  A tall wall then fails the rise
        // check instead of embedding the body at the base tile.
        int firstSolid = -1;
        for (int row = feetRow; row <= chestRow; row++) {
            if (world.solid(col, row)) {
                firstSolid = row;
                break;
            }
        }
        if (firstSolid < 0) {
            return;
        }
        int wallTopRow = firstSolid;
        while (wallTopRow + 1 <= Section.MAX_ROW && world.solid(col, wallTopRow + 1)) {
            wallTopRow++;
        }
        int lipTopSub = (wallTopRow + 1) * TILE_SUB;
        int riseSub = lipTopSub - p.posY;
        if (riseSub > 0 && riseSub <= lipSub) {
            p.state = PlayerState.STATE_VAULT;
            p.vaultTicks = GameConstants.VAULT_TICKS;
            p.vaultTotal = GameConstants.VAULT_TICKS;
            p.vaultFromX = p.posX;
            p.vaultToX = p.posX + dir * (TILE_SUB + HALF_WIDTH / 2);
            p.vaultFromY = p.posY;
            p.vaultToY = lipTopSub;
        }
    }

    /** Rancevik jet: a short vertical burst, refilled only on the ground. */
    private void updateJet(PlayerState p) {
        if (p.hasJet) {
            if (p.grounded) {
                p.jetFuel = GameConstants.JET_FUEL_TICKS;
            } else if (p.jetFuel > 0 && (p.buttons & Buttons.JUMP) != 0) {
                p.jetFuel--;
            }
        }
    }

    /**
     * Terminator blink-jump: instant lateral teleport in the facing direction,
     * capped by the teleport range and clamped so the body cannot embed in a
     * wall.  It replaces the jump input entirely — a heavy body never rises.
     */
    private void teleportBlink(PlayerState p) {
        int dir = p.facing;
        int rangeSub = GameConstants.TELEPORT_RANGE_PX * SUB;
        int target = p.posX + dir * rangeSub;
        target = Math.max(world.minX() * SUB + HALF_WIDTH,
                Math.min(world.maxX() * SUB - HALF_WIDTH, target));
        // Refuse a blink that would put the body inside a solid (the scan
        // checks the feet column and one above it at the destination).
        int col = Math.floorDiv(target, TILE_SUB);
        int row = Math.floorDiv(p.posY, TILE_SUB);
        if (world.solid(col, row) || world.solid(Math.floorDiv(target, TILE_SUB)
                + (dir > 0 ? -1 : 1), row)) {
            return;
        }
        p.posX = target;
        p.teleportCooldown = GameConstants.TELEPORT_COOLDOWN_TICKS;
    }

    /**
     * Two fire channels, keyed off the weapon pattern not the client.  A
     * semi-auto weapon needs a fresh button press; an auto weapon fires every
     * tick its cooldown allows while held.  A ranged weapon drains its magazine
     * and, when empty, starts a reload during which it cannot fire; total ammo
     * is unlimited, so a reload only costs time (the burst between reloads is
     * what defines a magazine).
     */
    private void updateFireChannels(PlayerState p) {
        if (p.vaulting()) {
            return;
        }
        if (p.primaryCooldown > 0) {
            p.primaryCooldown--;
        }
        if (p.secondaryCooldown > 0) {
            p.secondaryCooldown--;
        }
        advanceReload(p);
        boolean fire = (p.buttons & Buttons.FIRE) != 0;
        boolean alt = (p.buttons & Buttons.ALT_FIRE) != 0;
        if (p.primaryRatePermille > 0) {
            boolean semi = !p.primaryAuto;
            boolean allowed = semi ? (fire && !p.prevPrimary) : fire;
            if (allowed && p.primaryCooldown == 0 && p.primaryReload == 0) {
                if (p.primaryMag > 0) {
                    p.primaryShots++;
                    p.primaryMag--;
                    p.primaryCooldown = cooldownFor(p.primaryRatePermille);
                    fireWeapon(p, p.primaryId, p.primaryDamage, p.entityId, false);
                } else {
                    startReload(p, true);
                }
            }
        }
        if (p.hasSecondary && p.secondaryRatePermille > 0) {
            boolean semi = !p.secondaryAuto;
            boolean allowed = semi ? (alt && !p.prevSecondary) : alt;
            if (allowed && p.secondaryCooldown == 0 && p.secondaryReload == 0) {
                if (p.secondaryMag > 0) {
                    p.secondaryShots++;
                    p.secondaryMag--;
                    p.secondaryCooldown = cooldownFor(p.secondaryRatePermille);
                    fireWeapon(p, p.secondaryId, p.secondaryDamage, p.entityId + 1000, true);
                } else {
                    startReload(p, false);
                }
            }
        }
        p.prevPrimary = fire;
        p.prevSecondary = alt;
    }

    /** Counts down any active reload; a finished reload refills the magazine. */
    private void advanceReload(PlayerState p) {
        if (p.primaryReload > 0) {
            if (--p.primaryReload == 0) {
                p.primaryMag = WeaponProfile.magazineCapacity(p.primaryId);
            }
        }
        if (p.secondaryReload > 0) {
            if (--p.secondaryReload == 0) {
                p.secondaryMag = WeaponProfile.magazineCapacity(p.secondaryId);
            }
        }
    }

    /** Begins a reload on the given channel; a weapon with no magazine is a no-op. */
    private void startReload(PlayerState p, boolean primary) {
        String id = primary ? p.primaryId : p.secondaryId;
        int ticks = WeaponProfile.reloadTicks(id);
        if (ticks <= 0) {
            return;
        }
        if (primary) {
            p.primaryReload = ticks;
        } else {
            p.secondaryReload = ticks;
        }
    }

    /**
     * Fires a weapon from a player slot.  The delivery is decided here, on the
     * server: a hitscan type is resolved as an instant ray, a melee weapon as
     * a sector swing, a shield as a bash, and everything else spawns a
     * travelling projectile from the pool.  The shot event is always pushed so
     * the client sees the muzzle flash even for an instant cast.
     */
    private void fireWeapon(PlayerState p, String weaponId, int damage, int eventEntityId,
                            boolean alt) {
        int type = WeaponProfile.deliveryType(weaponId);
        int muzzleX = p.posX + p.facing * (HALF_WIDTH + 6 * SUB);
        int muzzleY = p.posY + Math.max(CROUCH_HEIGHT / 2, p.crouchHeightSub * 3 / 4);
        int aimX = p.aimX;
        int aimY = p.aimY;
        if (aimX == 0 && aimY == 0) {
            aimX = p.facing;
            aimY = 0;
        }
        long len = (long) Math.sqrt((long) aimX * aimX + (long) aimY * aimY);
        if (len == 0) {
            len = 1;
        }
        int ux = (int) (aimX * 1000 / len);
        int uy = (int) (aimY * 1000 / len);

        switch (type) {
            case WeaponProfile.TYPE_LASER:
            case WeaponProfile.TYPE_PELLET:
                resolveInstant(p, type, weaponId, damage, muzzleX, muzzleY, ux, uy, eventEntityId);
                break;
            case WeaponProfile.TYPE_MELEE:
                resolveMelee(p, weaponId, damage, muzzleX, muzzleY);
                break;
            case WeaponProfile.TYPE_BLOCK:
                resolveShieldBash(p, weaponId, muzzleX, muzzleY);
                break;
            case WeaponProfile.TYPE_DROPLET:
                spawnFlameJet(p, weaponId, damage, muzzleX, muzzleY, ux, uy, eventEntityId);
                break;
            default:
                spawnProjectile(p, type, weaponId, damage, muzzleX, muzzleY, ux, uy, eventEntityId);
                break;
        }
        pushShootEvent(p, eventEntityId, p.posX, p.posY);
    }

    /**
     * Flame jet: a cone of droplets.  Each shot emits
     * {@code PROJECTILE_FLAME_DROPLETS} droplets spread across
     * {@code PROJECTILE_SPREAD_FLAME_MILLI_RAD}, so the burst covers a swath
     * instead of a single line — the "конус/струя" movement component.
     */
    private void spawnFlameJet(PlayerState p, String weaponId, int damage, int muzzleX,
                               int muzzleY, int ux, int uy, int eventEntityId) {
        int count = GameConstants.PROJECTILE_FLAME_DROPLETS;
        int spread = GameConstants.PROJECTILE_SPREAD_FLAME_MILLI_RAD;
        for (int i = 0; i < count; i++) {
            int dx = ux;
            int dy = uy;
            if (count > 1) {
                int off = i - (count - 1) / 2;
                double a = off * spread / 1000.0;
                double c = Math.cos(a);
                double s = Math.sin(a);
                dx = (int) Math.round(ux * c - uy * s);
                dy = (int) Math.round(ux * s + uy * c);
            }
            spawnProjectile(p, WeaponProfile.TYPE_DROPLET, weaponId, damage,
                    muzzleX, muzzleY, dx, dy, eventEntityId);
        }
    }

    /** Instant-hit delivery (laser, pellet cone) resolved on the spot. */
    private void resolveInstant(PlayerState p, int type, String weaponId, int damage,
                                int muzzleX, int muzzleY, int ux, int uy, int eventEntityId) {
        int rangeSub = WeaponProfile.rangePx(weaponId) * SUB;
        int rays = type == WeaponProfile.TYPE_PELLET ? GameConstants.PROJECTILE_PELLETS : 1;
        int spread = type == WeaponProfile.TYPE_PELLET
                ? GameConstants.PROJECTILE_SPREAD_PELLET_MILLI_RAD : 0;
        for (int ray = 0; ray < rays; ray++) {
            int rx = ux;
            int ry = uy;
            if (rays > 1 && spread > 0) {
                int off = ray - (rays - 1) / 2;
                // Rotate the unit direction by off*spread milli-radians.
                float a = off * spread / 1000.0f;
                float c = (float) Math.cos(a);
                float s = (float) Math.sin(a);
                rx = (int) (ux * c - uy * s);
                ry = (int) (ux * s + uy * c);
            }
            long rl = (long) Math.sqrt((long) rx * rx + (long) ry * ry);
            if (rl == 0) {
                continue;
            }
            int ex = muzzleX + (int) (rx * rangeSub / rl);
            int ey = muzzleY + (int) (ry * rangeSub / rl);
            resolveRay(p, damage, muzzleX, muzzleY, ex, ey, eventEntityId);
        }
    }

    /** Casts one hitscan ray and reports the nearest of cover or hostile. */
    private void resolveRay(PlayerState p, int damage, int x0, int y0, int x1, int y1,
                            int eventEntityId) {
        int[] tileHit = hitScratch;
        boolean tileBlocked = false;
        // Horizontal rays pass under overhangs, so one-way tiles do not block.
        tileBlocked = Combat.lineHitsSolid(world, x0, y0, x1, y1, false, tileHit);

        long[] tOut = rayTScratch;
        int hostile = spatial.queryRay(x0, y0, x1, y1, hostiles, tOut);
        if (hostile >= 0) {
            // Compare the entry parameter of the hostile against the tile hit.
            if (!tileBlocked || closeEnough(tOut[0], tileHit, x0, y0, x1, y1)) {
                damageHostile(hostiles[hostile], damage, x1, y1, p.facing, 1,
                        false, eventEntityId);
                pushImpact(eventEntityId, hostiles[hostile].entityId, x1, y1);
            }
        }
    }

    /** True when the ray's hostile entry is at or before the tile impact. */
    private boolean closeEnough(long hostileT, int[] tileHit, int x0, int y0, int x1, int y1) {
        if (hostileT == Long.MAX_VALUE) {
            return false;
        }
        long dx = x1 - x0;
        long dy = y1 - y0;
        long tileDx = tileHit[0] - x0;
        long tileDy = tileHit[1] - y0;
        long tileLenSq = tileDx * tileDx + tileDy * tileDy;
        long rayLenSq = dx * dx + dy * dy;
        if (tileLenSq == 0) {
            return true;
        }
        // hostileT is scaled by 1024 relative to the segment start.
        long hostileLenSq = rayLenSq * hostileT * hostileT / (1024L * 1024L);
        return hostileLenSq <= tileLenSq;
    }

    /** Spawns a travelling projectile from a weapon and pushes its shot. */
    private void spawnProjectile(PlayerState p, int type, String weaponId, int damage,
                                 int muzzleX, int muzzleY, int ux, int uy, int eventEntityId) {
        if (projectileCount >= projectiles.length) {
            return;
        }
        Projectile pr = projectiles[projectileCount];
        pr.reset();
        pr.poolIndex = projectileCount;
        pr.entityId = nextEntityId++;
        pr.type = (byte) type;
        pr.ownerEntityId = p.entityId;
        pr.friendly = 1;
        pr.posX = muzzleX;
        pr.posY = muzzleY;
        int speed = WeaponProfile.speedSubPerTick(type);
        pr.velX = (int) (ux * speed / 1000L);
        pr.velY = (int) (uy * speed / 1000L);
        pr.maxSpeedSub = speed;
        pr.damage = Math.max(1, damage);
        pr.rangeLeft = WeaponProfile.rangePx(weaponId) * SUB;
        pr.penetration = WeaponProfile.penetration(type);
        pr.fuseTicks = type == WeaponProfile.TYPE_GRENADE
                ? GameConstants.PROJECTILE_FUSE_GRENADE_TICKS : -1;
        pr.bouncePermille = type == WeaponProfile.TYPE_GRENADE
                ? GameConstants.PROJECTILE_BOUNCE_GRENADE_PERMILLE : 0;
        // Rockets are homing by design; no player weapon maps to them yet, so
        // the steering path stays dormant until a launcher joins the pool.
        pr.homing = type == WeaponProfile.TYPE_ROCKET;
        projectileCount++;
    }

    /**
     * Test seam in the same spirit as {@link #spawnHostile}: launches a
     * travelling delivery directly, without a weapon loadout.  Package-private
     * so the survival unit suites can exercise grenade bounce, homing turn and
     * flame slow that no current weapon maps to.
     */
    public Projectile launchProjectile(int type, int xPx, int yPx, int vxSubPerTick,
                                       int vySubPerTick, boolean homing) {
        if (projectileCount >= projectiles.length) {
            return null;
        }
        Projectile pr = projectiles[projectileCount];
        pr.reset();
        pr.poolIndex = projectileCount;
        pr.entityId = nextEntityId++;
        pr.type = (byte) type;
        pr.friendly = 1;
        pr.posX = xPx * SUB;
        pr.posY = yPx * SUB;
        pr.velX = vxSubPerTick;
        pr.velY = vySubPerTick;
        pr.maxSpeedSub = WeaponProfile.speedSubPerTick(type);
        pr.damage = 10;
        pr.rangeLeft = 2000 * SUB;
        pr.penetration = WeaponProfile.penetration(type);
        pr.fuseTicks = type == WeaponProfile.TYPE_GRENADE
                ? GameConstants.PROJECTILE_FUSE_GRENADE_TICKS : -1;
        pr.bouncePermille = type == WeaponProfile.TYPE_GRENADE
                ? GameConstants.PROJECTILE_BOUNCE_GRENADE_PERMILLE : 0;
        pr.homing = homing;
        projectileCount++;
        return pr;
    }

    /** Rebuilds the hostile spatial hash from the current pool state. */
    private void rebuildSpatial() {
        if (hostileCount == 0) {
            return;
        }
        spatial.setOrigin(world.minX() * SUB,
                GameConstants.GROUND_Y * SUB - GameConstants.WORLD_HEIGHT_TILES * TILE_SUB);
        spatial.rebuild(hostiles, hostileCount);
    }

    /** Advances the projectile pool and hostiles one tick. */
    private void stepCombat() {
        if (projectileCount == 0 && hostileCount == 0) {
            return;
        }
        rebuildSpatial();

        for (int i = 0; i < projectileCount; i++) {
            Projectile pr = projectiles[i];
            if (pr.state != Projectile.STATE_ALIVE) {
                continue;
            }
            stepProjectile(pr);
        }
        compactProjectiles();

        for (int i = 0; i < hostileCount; i++) {
            Hostile h = hostiles[i];
            if (h.state == Hostile.STATE_ALIVE) {
                h.tickSlow();
                if (h.tickBurn() > 0 && h.health <= 0) {
                    killHostile(h);
                }
            }
        }
        compactHostiles();
    }

    /**
     * Homing: acquires the nearest live hostile within the acquire radius and
     * rotates the velocity toward it by at most
     * {@code PROJECTILE_HOMING_TURN_MILLI_RAD} per tick.  The turn is
     * allocation free and keeps the speed magnitude, so a rocket can only cap
     * its own velocity, never tunnel faster than {@code maxSpeedSub}.
     */
    private void steerHoming(Projectile pr) {
        int target = pr.homingTarget;
        if (target < 0 || target >= hostileCount
                || hostiles[target] == null
                || hostiles[target].state != Hostile.STATE_ALIVE) {
            int acquireSub = GameConstants.PROJECTILE_HOMING_ACQUIRE_PX * SUB;
            target = spatial.nearestAlive(pr.posX, pr.posY, acquireSub, hostiles);
            pr.homingTarget = target;
            if (target < 0) {
                pr.homing = false;
                return;
            }
        }
        Hostile h = hostiles[target];
        if (h == null || h.state != Hostile.STATE_ALIVE) {
            pr.homing = false;
            return;
        }
        long tx = h.posX - pr.posX;
        long ty = (h.posY + h.heightSub / 2) - pr.posY;
        long curLen = (long) Math.sqrt((long) pr.velX * pr.velX + (long) pr.velY * pr.velY);
        if (curLen == 0) {
            return;
        }
        long desiredX = tx * 1000 / Math.max(1, (long) Math.sqrt(tx * tx + ty * ty));
        long desiredY = ty * 1000 / Math.max(1, (long) Math.sqrt(tx * tx + ty * ty));
        long curX = pr.velX * 1000 / curLen;
        long curY = pr.velY * 1000 / curLen;
        long dot = curX * desiredX + curY * desiredY;
        double angle = Math.acos(Math.max(-1.0, Math.min(1.0, dot / 1_000_000.0)));
        double limit = GameConstants.PROJECTILE_HOMING_TURN_MILLI_RAD / 1000.0;
        if (angle <= limit) {
            pr.homingTarget = target;
            return;
        }
        // Cross product sign selects the shorter turn direction.
        long cross = curX * desiredY - curY * desiredX;
        double sign = cross >= 0 ? 1.0 : -1.0;
        double rot = limit * sign;
        double c = Math.cos(rot);
        double s = Math.sin(rot);
        long nx = Math.round(curX * c - curY * s);
        long ny = Math.round(curX * s + curY * c);
        double nlen = Math.sqrt(nx * nx + ny * ny);
        if (nlen == 0) {
            return;
        }
        // nx/ny are unit-vector components scaled by 1000, so the new
        // velocity keeps the original magnitude without a second division.
        pr.velX = (int) Math.round(nx * curLen / nlen);
        pr.velY = (int) Math.round(ny * curLen / nlen);
        pr.homingTarget = target;
    }

    /** One projectile: move, collide, apply payload, expire by range/fuse/age. */
    private void stepProjectile(Projectile pr) {
        pr.ageTicks++;
        int type = pr.type;
        if (type == WeaponProfile.TYPE_GRENADE) {
            pr.velY -= GameConstants.GRAVITY_SUB_PER_TICK2;
        }
        if (pr.homing) {
            steerHoming(pr);
        }
        int stepX = pr.velX;
        int stepY = pr.velY;
        // A rocket accelerates toward its max speed (self-acceleration).
        if (type == WeaponProfile.TYPE_ROCKET && pr.maxSpeedSub > 0) {
            int speed = (int) Math.round(Math.hypot(stepX, stepY));
            if (speed < pr.maxSpeedSub) {
                int boosted = Math.min(pr.maxSpeedSub, speed + 6 * SUB);
                pr.velX = pr.velX * boosted / Math.max(1, speed);
                pr.velY = pr.velY * boosted / Math.max(1, speed);
                stepX = pr.velX;
                stepY = pr.velY;
            }
        }

        int fromX = pr.posX;
        int fromY = pr.posY;
        pr.posX += stepX;
        pr.posY += stepY;
        pr.rangeLeft -= (int) Math.round(Math.hypot(stepX, stepY));
        if (pr.rangeLeft <= 0) {
            despawnProjectile(pr);
            return;
        }
        if (pr.ageTicks > WeaponProfile.maxAgeTicks(type)) {
            despawnProjectile(pr);
            return;
        }
        if (type == WeaponProfile.TYPE_GRENADE) {
            if (pr.fuseTicks > 0) {
                pr.fuseTicks--;
            }
            if (pr.fuseTicks == 0) {
                explode(pr, pr.posX, pr.posY, GameConstants.PROJECTILE_SPLASH_GRENADE_SUB);
                despawnProjectile(pr);
                return;
            }
        }

        // Solid tile collision (cover stops travelling rounds).  A grenade
        // bounces instead of detonating on the first touch: it reflects its
        // velocity against the surface with {@code bouncePermille} of the
        // incoming speed kept, and only detonates on the fuse or a hard stop.
        int col = Math.floorDiv(pr.posX, TILE_SUB);
        int row = Math.floorDiv(pr.posY, TILE_SUB);
        int radius = pr.radiusSub();
        boolean touching = world.solid(col, row)
                || world.solid(col, Math.floorDiv(pr.posY - radius, TILE_SUB))
                || world.solid(col - 1, row) || world.solid(col + 1, row)
                || world.solid(col, row - 1) || world.solid(col, row + 1);
        if (touching) {
            if (type == WeaponProfile.TYPE_ROCKET) {
                explode(pr, pr.posX, pr.posY, splashRadius(type));
                despawnProjectile(pr);
                return;
            }
            if (type == WeaponProfile.TYPE_GRENADE) {
                int vx = pr.velX;
                int vy = pr.velY;
                if (vy < 0) {
                    pr.velY = -vy * pr.bouncePermille / 1000;
                    pr.posY += Math.max(0, (row + 1) * TILE_SUB - pr.posY);
                } else if (vx != 0) {
                    pr.velX = -vx * pr.bouncePermille / 1000;
                    pr.posX += Math.max(0, (col + 1) * TILE_SUB - pr.posX);
                }
                if (Math.abs(pr.velX) + Math.abs(pr.velY) < SUB / 2) {
                    pr.velX = 0;
                    pr.velY = 0;
                }
                return;
            }
            pushImpact(pr.entityId, 0, pr.posX, pr.posY);
            despawnProjectile(pr);
            return;
        }

        // Body contact along the swept segment (corpses are absent from the
        // grid, so they pass).  Querying the from->to segment prevents a fast
        // round from tunnelling through a body between ticks.  Friendly fire is
        // off: a player round ({@code friendly=1}) hits only hostiles and an
        // enemy round ({@code friendly=2}) hits only players.
        if (pr.friendly == 1) {
            hostileContact(pr, fromX, fromY, type);
        } else {
            playerContact(pr, fromX, fromY);
        }
    }

    /** Resolves a player round against hostile bodies. */
    private void hostileContact(Projectile pr, int fromX, int fromY, int type) {
        long[] tOut = rayTScratch;
        int victim = spatial.queryRay(fromX, fromY, pr.posX, pr.posY, hostiles, tOut);
        if (victim < 0) {
            return;
        }
        Hostile h = hostiles[victim];
        // Move the round to the entry point of the body it hit.
        if (tOut[0] != Long.MAX_VALUE) {
            int dx = pr.posX - fromX;
            int dy = pr.posY - fromY;
            pr.posX = fromX + (int) (dx * tOut[0] / 1024L);
            pr.posY = fromY + (int) (dy * tOut[0] / 1024L);
        }
        if (pr.type == WeaponProfile.TYPE_ROCKET || pr.type == WeaponProfile.TYPE_GRENADE) {
            explode(pr, pr.posX, pr.posY, splashRadius(pr.type));
            despawnProjectile(pr);
            return;
        }
        int cost = Combat.penetrationCost(h.armorPermille);
        pr.penetration -= cost;
        int dmg = Combat.armorDamage(pr.damage, h.armorPermille);
        boolean dot = pr.type == WeaponProfile.TYPE_DROPLET;
        damageHostile(h, dmg, pr.posX, pr.posY, pr.velX >= 0 ? 1 : -1, 1,
                dot, pr.entityId);
        if (dot) {
            // A flame droplet sticks: it slows the body while it burns.
            h.applySlow(GameConstants.SLOW_FLAME_PERMILLE, GameConstants.SLOW_FLAME_TICKS);
        }
        pushImpact(pr.entityId, h.entityId, pr.posX, pr.posY);
        if (pr.penetration <= 0 && !dot) {
            despawnProjectile(pr);
        }
        if (dot) {
            // A droplet sticks and burns: no further passing through.
            despawnProjectile(pr);
        }
    }

    /** Resolves an enemy round against the (at most 4) player bodies. */
    private void playerContact(Projectile pr, int fromX, int fromY) {
        int slot = hitPlayer(pr, fromX, fromY);
        if (slot < 0) {
            return;
        }
        PlayerState p = players[slot];
        pr.posX = fromX;
        pr.posY = fromY;
        if (pr.type == WeaponProfile.TYPE_ROCKET || pr.type == WeaponProfile.TYPE_GRENADE) {
            explode(pr, pr.posX, pr.posY, splashRadius(pr.type));
            despawnProjectile(pr);
            return;
        }
        damagePlayer(slot, pr.damage, pr.posX, pr.posY, pr.velX >= 0 ? 1 : -1, 1,
                pr.entityId);
        pushImpact(pr.entityId, p.entityId, pr.posX, pr.posY);
        despawnProjectile(pr);
    }

    /** First active player whose body the swept segment crosses, or -1. */
    private int hitPlayer(Projectile pr, int fromX, int fromY) {
        for (int slot = 0; slot < GameConstants.MAX_PLAYERS; slot++) {
            PlayerState p = players[slot];
            if (!p.active || p.state != PlayerState.STATE_ALIVE) {
                continue;
            }
            int height = Math.max(CROUCH_HEIGHT, p.crouchHeightSub);
            int left = p.posX - HALF_WIDTH;
            int right = p.posX + HALF_WIDTH;
            int bottom = p.posY;
            int top = p.posY + height;
            if (segmentHitsRect(fromX, fromY, pr.posX, pr.posY, left, bottom, right, top)) {
                return slot;
            }
        }
        return -1;
    }

    private static boolean segmentHitsRect(int x0, int y0, int x1, int y1,
                                           int left, int bottom, int right, int top) {
        if (x1 >= left && x1 <= right && y1 >= bottom && y1 <= top) {
            return true;
        }
        long dx = x1 - x0;
        long dy = y1 - y0;
        if (dx == 0 && dy == 0) {
            return false;
        }
        // Liang-Barsky clip of the swept segment against the body AABB,
        // unrolled so the hot path allocates nothing.
        double t0 = 0;
        double t1 = 1;
        long p0 = -dx;
        long q0 = x0 - left;
        if (p0 == 0) {
            if (q0 < 0) {
                return false;
            }
        } else {
            t0 = clip(p0, q0, t0, t1);
            if (t0 == -1) {
                return false;
            }
        }
        long p1 = dx;
        long q1 = right - x0;
        if (p1 == 0) {
            if (q1 < 0) {
                return false;
            }
        } else {
            double r = (double) q1 / p1;
            if (p1 < 0) {
                if (r > t1 || r > t0) {
                    return false;
                }
                if (r > t0) {
                    t0 = r;
                }
            } else {
                if (r < t0 || r > t1) {
                    return false;
                }
                if (r < t1) {
                    t1 = r;
                }
            }
        }
        long p2 = -dy;
        long q2 = y0 - bottom;
        if (p2 == 0) {
            if (q2 < 0) {
                return false;
            }
        } else {
            double r = (double) q2 / p2;
            if (p2 < 0) {
                if (r > t1 || r > t0) {
                    return false;
                }
                if (r > t0) {
                    t0 = r;
                }
            } else {
                if (r < t0 || r > t1) {
                    return false;
                }
                if (r < t1) {
                    t1 = r;
                }
            }
        }
        long p3 = dy;
        long q3 = top - y0;
        if (p3 == 0) {
            if (q3 < 0) {
                return false;
            }
        } else {
            double r = (double) q3 / p3;
            if (p3 < 0) {
                if (r > t1 || r > t0) {
                    return false;
                }
                if (r > t0) {
                    t0 = r;
                }
            } else {
                if (r < t0 || r > t1) {
                    return false;
                }
                if (r < t1) {
                    t1 = r;
                }
            }
        }
        return t0 <= t1;
    }

    /** Returns the new lower clip bound, or -1 when the segment is rejected. */
    private static double clip(long p, long q, double t0, double t1) {
        double r = (double) q / p;
        if (p < 0) {
            if (r > t1 || r > t0) {
                return -1;
            }
            return Math.max(t0, r);
        }
        if (r < t0 || r > t1) {
            return -1;
        }
        return t0;
    }

    private static int splashRadius(int type) {
        return type == WeaponProfile.TYPE_ROCKET
                ? GameConstants.PROJECTILE_SPLASH_ROCKET_SUB
                : GameConstants.PROJECTILE_SPLASH_GRENADE_SUB;
    }

    /** Area-of-effect blast: falloff damage plus knock-back on every body. */
    private void explode(Projectile pr, int x, int y, int radiusSub) {
        pushEvent(EVENT_EXPLOSION, pr.entityId, 0, x, y);
        splashQuery.cx = x;
        splashQuery.cy = y;
        splashQuery.radius = radiusSub;
        splashQuery.damage = pr.damage;
        splashQuery.source = pr.entityId;
        spatial.queryCircle(x, y, radiusSub, hostiles, splashQuery);
        // A blast shoves corpses too, but deals no impact damage to them (a
        // corpse never takes damage again — the reaction is pure movement).
        shoveCorpses(x, y, radiusSub);
    }

    /** Radial shove for corpses inside a blast: movement without damage. */
    private void shoveCorpses(int x, int y, int radiusSub) {
        long rSq = (long) radiusSub * radiusSub;
        for (int i = 0; i < hostileCount; i++) {
            Hostile h = hostiles[i];
            if (h.state != Hostile.STATE_CORPSE || h.corpseFading || h.corpseFalling) {
                continue;
            }
            long dx = h.posX - x;
            long dy = h.posY - y;
            if (dx * dx + dy * dy > rSq) {
                continue;
            }
            long strength = (rSq - (dx * dx + dy * dy)) * PARTICLE_RAM_SUB * 2 / rSq;
            if (strength < SUB / 4) {
                strength = SUB / 4;
            }
            h.velX = (int) (dx == 0 ? (h.facing >= 0 ? strength : -strength)
                    : dx * strength / (Math.abs(dx) + SUB / 4));
            h.velY = (int) (dy == 0 ? strength : dy * strength / (Math.abs(dy) + SUB / 4));
            h.velY = Math.min(h.velY, 8 * SUB);
        }
    }

    /** Preallocated splash callback keeps the blast allocation free per tick. */
    private final class SplashQuery implements SpatialHash.CircleQuery {
        int cx;
        int cy;
        int radius;
        int damage;
        int source;

        @Override
        public void accept(int poolIndex, Hostile h) {
            int dmg = Combat.splashDamage(cx, cy, h.posX, h.posY, radius, damage);
            if (dmg > 0) {
                damageHostile(h, Combat.armorDamage(dmg, h.armorPermille), cx, cy,
                        0, 1, false, source);
            }
        }
    }
    private final SplashQuery splashQuery = new SplashQuery();

    /**
     * Applies damage to a hostile, possibly knocking it back, igniting a burn
     * or killing it into a corpse.  A corpse is never registered in the spatial
     * hash, so later projectiles pass through it.  Package-private so the
     * stage 6 suite can drive deaths without an attacker on screen.
     */
    void damageHostile(Hostile h, int dmg, int atX, int atY, int dir,
                       int knockbackScale, boolean burn, int sourceEntityId) {
        if (h == null || h.state != Hostile.STATE_ALIVE) {
            return;
        }
        h.health -= Math.max(0, dmg);
        if (burn && dmg > 0) {
            h.applyBurn(Math.max(1, dmg / 3), GameConstants.TICK_HZ / 2, 3);
        }
        if (knockbackScale > 0) {
            int k = Combat.knockbackSub(dmg, GameConstants.BASE_MASS_GRAMS,
                    2 * TILE_SUB) * knockbackScale;
            if (dir != 0) {
                h.posX += dir * k;
            } else if (atX != 0) {
                h.posX += Integer.signum(h.posX - atX) * k;
            }
        }
        if (h.health <= 0) {
            killHostile(h);
        }
    }

    private void killHostile(Hostile h) {
        if (h.state == Hostile.STATE_CORPSE) {
            return;
        }
        h.state = Hostile.STATE_CORPSE;
        h.deathOrder = ++corpseOrder;
        h.corpseFalling = corpseFalling(h);
        h.corpseTicks = lingerTicks(h);
        corpseCount++;
        burstParticles(h.posX, h.posY + h.heightSub / 2, Particle.TYPE_BLOOD, 5);
        pushEvent(EVENT_ENEMY_DIED, h.entityId, 0, h.posX, h.posY);
    }

    /**
     * Killed while airborne (the common flyer case, but any body lifted by a
     * blast dies in flight too): the corpse keeps its momentum, falls under
     * gravity and only transitions to the lying pose once it lands.
     */
    private boolean corpseFalling(Hostile h) {
        if (h.ai != null && !h.ai.grounded) {
            return true;
        }
        int rest = restY(h);
        return h.posY > rest + SUB;
    }

    private int lingerTicks(Hostile h) {
        return h.raceIndex == RACE_HIVE_INDEX
                ? GameConstants.CORPSE_SWARM_LINGER_TICKS
                : GameConstants.CORPSE_LINGER_TICKS;
    }

    private static int indexOf(String[] array, String value) {
        for (int i = 0; i < array.length; i++) {
            if (array[i].equals(value)) {
                return i;
            }
        }
        return -1;
    }

    /** Advances every AI hostile one tick (allocation free). */
    private void stepEnemies() {
        for (int i = 0; i < hostileCount; i++) {
            Hostile h = hostiles[i];
            if (h.ai != null && h.state == Hostile.STATE_ALIVE) {
                EnemyBrain.tick(this, h, hitScratch);
                ramCorpses(h);
            }
        }
    }

    /**
     * A live body ramming into a lying corpse shoves it on the ground (a pure
     * momentum reaction — the corpse still takes no impact damage and returns
     * no push, so a stampede piles bodies ahead rather than losing speed).
     * Only corpses on the same surface within one body width are touched.
     */
    private void ramCorpses(Hostile mover) {
        if (mover.velX == 0 || mover.heightSub <= 0) {
            return;
        }
        int dir = Integer.signum(mover.velX);
        int moverX = mover.posX;
        int reach = mover.halfWidthSub + 2 * SUB;
        for (int i = 0; i < hostileCount; i++) {
            Hostile c = hostiles[i];
            if (c == mover || c.state != Hostile.STATE_CORPSE
                    || c.corpseFading || c.corpseFalling) {
                continue;
            }
            int dx = c.posX - moverX;
            if (dir > 0 ? (dx <= 0 || dx > reach) : (dx >= 0 || -dx > reach)) {
                continue;
            }
            int floorDiff = Math.abs(c.posY - mover.posY);
            if (floorDiff > mover.heightSub + SUB) {
                continue;
            }
            pushCorpse(c, dir);
        }
    }

    /** Configures the isolated test-wave spawner (read once, not per tick). */
    public void setWaves(WaveSpawn[] waves, long seed) {
        this.waveSpawner = waves == null || waves.length == 0
                ? null
                : new WaveSpawner(this, waves, seed);
    }

    /** Spawns any wave unit whose tick arrived (allocation free). */
    private void stepWaves() {
        if (waveSpawner != null && waveSpawner.hasPending()) {
            waveSpawner.tick(tick);
        }
    }

    /**
     * Advances every corpse one tick: bodies that died in flight keep falling
     * (momentum + gravity) until they land, and every corpse ticks toward its
     * fade-out.  A fading corpse shrinks its fade counter; when the counter
     * hits zero the body is recycled to the hostile pool.  A corpse is inert
     * in every other respect — it deals no damage, receives none, blocks no
     * projectile and has no collision with players.
     */
    private void stepCorpses() {
        for (int i = 0; i < hostileCount; i++) {
            Hostile h = hostiles[i];
            if (h.state != Hostile.STATE_CORPSE || h.corpseFading) {
                continue;
            }
            if (h.corpseFalling || h.velY != 0) {
                // Fall physics: a corpse shot out of the air falls to its
                // resting surface; a blast that popped a resting corpse upward
                // re-enters the airborne path until it lands again.  While
                // airborne the corpse keeps its horizontal momentum (a blast
                // visibly shoves the body sideways as it arcs), and it stops
                // as soon as it lands.
                h.velY -= GameConstants.GRAVITY_SUB_PER_TICK2;
                h.posY += h.velY;
                h.posX += h.velX;
                h.velX = h.velX * GameConstants.CORPSE_SLIDE_FRICTION_PERMILLE / 1000;
                int floor = restY(h);
                if (h.posY <= floor) {
                    h.posY = floor;
                    h.velY = 0;
                    h.velX = 0;
                    h.corpseFalling = false;
                }
                continue;
            }
            if (h.velX != 0) {
                // A sliding corpse (blast or ram shove) bleeds its horizontal
                // speed through ground drag until it settles.
                h.posX += h.velX;
                h.velX = h.velX * GameConstants.CORPSE_SLIDE_FRICTION_PERMILLE / 1000;
                if (Math.abs(h.velX) < SUB / 8) {
                    h.velX = 0;
                }
            }
            // The linger clock only runs once the body rests (a swarm corpse
            // fades fast regardless, but an airborne corpse keeps its whole
            // visible window after landing).
            if (h.corpseTicks > 0) {
                h.corpseTicks--;
            }
            if (h.corpseTicks == 0 && !h.corpseFading) {
                beginCorpseFade(h);
            }
        }
        maybeFadeCorpse();
    }

    int restY(Hostile h) {
        int level = world.surfaceAtOrBelow(Math.floorDiv(h.posX, TILE_SUB),
                Math.floorDiv(h.posY, TILE_SUB));
        if (level == Integer.MIN_VALUE) {
            level = Section.MIN_LEVEL;
        }
        return level * TILE_SUB;
    }

    /**
     * Kicks off the fade window for a corpse.  Once fading, the body ignores
     * linger ticks and fades over {@code CORPSE_FADE_TICKS}; on the final
     * tick it is recycled by {@link #compactHostiles()}.
     */
    private void beginCorpseFade(Hostile h) {
        h.corpseFading = true;
        h.corpseFadeTicks = GameConstants.CORPSE_FADE_TICKS;
    }

    /**
     * Recycles a faded corpse back to the hostile pool, then compacts the
     * array so the live bodies stay dense.
     */
    private void recycleCorpse(Hostile h) {
        h.state = -1;
        h.ai = null;
        corpseCount--;
    }

    /**
     * Enforces the global corpse budget {@code CORPSE_LIMIT}: once the count of
     * still-solid corpses exceeds the cap, the oldest bodies (by
     * {@link Hostile#deathOrder}) immediately start their fade window, so the
     * overflow dies off en masse roughly {@code CORPSE_FADE_TICKS} (0.5 s)
     * later and is returned to the pool — a long fight never grows the entity
     * count past the cap even when nobody touches the corpses.
     *
     * <p>Only runs while over budget, so the quadratic-selection hot path is
     * the transient of an oversized fight, not the steady state.
     */
    private void enforceCorpseBudget() {
        int solid = 0;
        for (int i = 0; i < hostileCount; i++) {
            Hostile h = hostiles[i];
            if (h.state == Hostile.STATE_CORPSE && !h.corpseFading) {
                solid++;
            }
        }
        int toFade = solid - GameConstants.CORPSE_LIMIT;
        for (int f = 0; f < toFade; f++) {
            Hostile oldest = oldestSolidCorpse();
            if (oldest == null) {
                break;
            }
            beginCorpseFade(oldest);
        }
    }

    private Hostile oldestSolidCorpse() {
        Hostile oldest = null;
        long oldestOrder = Long.MAX_VALUE;
        for (int i = 0; i < hostileCount; i++) {
            Hostile h = hostiles[i];
            if (h.state == Hostile.STATE_CORPSE && !h.corpseFading
                    && h.deathOrder < oldestOrder) {
                oldestOrder = h.deathOrder;
                oldest = h;
            }
        }
        return oldest;
    }

    /**
     * Ramming shove: a live hostile that runs into a corpse pushes it (a body
     * keeps its mass, but a shove is cheap momentum transfer, used by melee
     * chasers and heavy stampedes).  The corpse is the one that slides; the
     * rammer keeps most of its route, matching "the corpse keeps its mass but
     * can be shoved".
     */
    void pushCorpse(Hostile corpse, int dir) {
        if (corpse == null || corpse.state != Hostile.STATE_CORPSE
                || corpse.corpseFading || corpse.corpseFalling) {
            return;
        }
        corpse.velX = dir * PARTICLE_RAM_SUB;
    }

    /** Advances every live particle one tick; expired ones return to the pool. */
    private void stepParticles() {
        if (particleCount == 0) {
            return;
        }
        int write = 0;
        for (int i = 0; i < particleCount; i++) {
            Particle pt = particles[i];
            if (pt.lifeTicks <= 0) {
                continue;
            }
            pt.lifeTicks--;
            if (pt.lifeTicks <= 0) {
                continue;
            }
            pt.velX = pt.velX * Particle.dragPermille(pt.type) / 1000;
            if (Particle.gravity(pt.type)) {
                pt.velY -= GameConstants.GRAVITY_SUB_PER_TICK2 / 2;
            }
            pt.posX += pt.velX;
            pt.posY += pt.velY;
            if (write != i) {
                Particle a = particles[write];
                particles[write] = particles[i];
                particles[i] = a;
                particles[write].poolIndex = write;
            }
            write++;
        }
        particleCount = write;
    }

    /** Number of live particles currently in the pool. */
    public int particleCount() {
        return particleCount;
    }

    /** Number of bodies currently in {@code STATE_CORPSE} (test visibility). */
    int corpseCountForTest() {
        return corpseCount;
    }

    public Particle particle(int i) {
        return particles[i];
    }

    /** Spawns {@code n} particles of a kind around a centre, allocation free. */
    private void spawnParticles(int x, int y, int type, int n) {
        for (int i = 0; i < n && particleCount < particles.length; i++) {
            Particle pt = particles[particleCount];
            pt.reset();
            pt.poolIndex = particleCount;
            pt.entityId = PARTICLE_BASE_ID + particleCount;
            pt.type = (byte) type;
            pt.posX = x;
            pt.posY = y;
            pt.lifeTicks = Particle.lifetimeFor(type);
            // Scatter around the centre at a few px/tick in both axes.
            pt.velX = (int) ((nextRand() % 4001 - 2000) * SUB / 1000);
            pt.velY = (int) ((nextRand() % 4001 - 2000) * SUB / 1000)
                    + (type == Particle.TYPE_BLOOD ? 5 * SUB : 0);
            if (pt.velX == 0) {
                pt.velX = (pt.poolIndex & 1) == 0 ? SUB / 2 : -SUB / 2;
            }
            particleCount++;
        }
    }

    private void burstParticles(int x, int y, int type, int n) {
        spawnParticles(x, y, type, n);
    }

    private long nextRand() {
        particleLcg = particleLcg * 6364136223846793005L + 1442695040888963407L;
        return particleLcg >>> 16;
    }

    /** Melee sector swing; never hits through cover, works after a vault. */
    private void resolveMelee(PlayerState p, String weaponId, int damage, int muzzleX,
                              int muzzleY) {
        int rangeSub = WeaponProfile.rangePx(weaponId) * SUB;
        int half = GameConstants.MELEE_ARC_MILLI_RAD;
        int[] tileHit = hitScratch;
        final int ax = p.posX;
        final int ay = p.posY + Math.max(CROUCH_HEIGHT / 2, p.crouchHeightSub / 2);
        for (int i = 0; i < hostileCount; i++) {
            Hostile h = hostiles[i];
            if (h == null || h.state != Hostile.STATE_ALIVE) {
                continue;
            }
            int hx = h.posX;
            int hyY = h.posY + h.heightSub / 2;
            if (!Combat.sectorHits(ax, ay, p.facing, hx, hyY, rangeSub, half)) {
                continue;
            }
            // Cover check: a melee finger never passes through a solid tile.
            if (Combat.lineHitsSolid(world, muzzleX, muzzleY, hx, hyY, false, tileHit)) {
                continue;
            }
            int dmg = Combat.armorDamage(damage, h.armorPermille);
            damageHostile(h, dmg, hx, hyY, p.facing, 2, false, p.entityId);
            pushMelee(p.entityId, h.entityId, hx, hyY);
        }
    }

    /** Shield bash: a short-range knock-back sector in front. */
    private void resolveShieldBash(PlayerState p, String weaponId, int muzzleX, int muzzleY) {
        int rangeSub = WeaponProfile.rangePx(weaponId) * SUB;
        if (rangeSub <= 0) {
            rangeSub = 44 * SUB;
        }
        int half = GameConstants.MELEE_ARC_MILLI_RAD;
        int[] tileHit = hitScratch;
        for (int i = 0; i < hostileCount; i++) {
            Hostile h = hostiles[i];
            if (h == null || h.state != Hostile.STATE_ALIVE) {
                continue;
            }
            if (!Combat.sectorHits(p.posX, p.posY + p.crouchHeightSub / 2, p.facing,
                    h.posX, h.posY + h.heightSub / 2, rangeSub, half)) {
                continue;
            }
            if (Combat.lineHitsSolid(world, muzzleX, muzzleY, h.posX,
                    h.posY + h.heightSub / 2, false, tileHit)) {
                continue;
            }
            int k = Combat.knockbackSub(GameConstants.SHIELD_BASH_KNOCKBACK_PX / 2,
                    GameConstants.BASE_MASS_GRAMS, 3 * TILE_SUB);
            h.posX += p.facing * k;
            pushMelee(p.entityId, h.entityId, h.posX, h.posY);
        }
    }

    /** Removes dead projectiles from the pool, keeping the count compact. */
    private void compactProjectiles() {
        int write = 0;
        for (int i = 0; i < projectileCount; i++) {
            if (projectiles[i].state != Projectile.STATE_ALIVE) {
                continue;
            }
            if (write != i) {
                Projectile a = projectiles[write];
                projectiles[write] = projectiles[i];
                projectiles[i] = a;
                projectiles[write].poolIndex = write;
            }
            write++;
        }
        projectileCount = write;
    }

    /** Removes expired corpses/recycled hostiles from the pool. */
    private void compactHostiles() {
        int write = 0;
        for (int i = 0; i < hostileCount; i++) {
            Hostile h = hostiles[i];
            if (h.state < 0) {
                continue;
            }
            if (write != i) {
                Hostile a = hostiles[write];
                hostiles[write] = hostiles[i];
                hostiles[i] = a;
                hostiles[write].poolIndex = write;
                // The pooled agent follows its body, not the array slot: a
                // later spawn reconfigure must never steal a live body's agent.
                NavAgent agent = pooledAgents[write];
                pooledAgents[write] = pooledAgents[i];
                pooledAgents[i] = agent;
            }
            write++;
        }
        hostileCount = write;
    }

    /** Runs the fade-out countdown and recycles a corpse whose fade completed. */
    private void maybeFadeCorpse() {
        for (int i = 0; i < hostileCount; i++) {
            Hostile h = hostiles[i];
            if (h.state != Hostile.STATE_CORPSE || !h.corpseFading) {
                continue;
            }
            if (h.corpseFadeTicks > 0) {
                h.corpseFadeTicks--;
            }
            if (h.corpseFadeTicks <= 0) {
                recycleCorpse(h);
            }
        }
    }

    private void despawnProjectile(Projectile pr) {
        pr.state = Projectile.STATE_DEAD;
    }

    /** Pushes a projectile impact event into the shot ring. */
    private void pushImpact(int entityId, int otherId, int x, int y) {
        pushEvent(EVENT_PROJECTILE_IMPACT, entityId, otherId, x, y);
    }

    /** Pushes a melee contact event into the shot ring. */
    private void pushMelee(int entityId, int otherId, int x, int y) {
        pushEvent(EVENT_MELEE_HIT, entityId, otherId, x, y);
    }

    private void pushEvent(int kind, int entityId, int otherId, int x, int y) {
        if (shootEventCount >= shootEventKind.length) {
            return;
        }
        int i = shootEventCount++;
        shootEventKind[i] = kind;
        shootEventTick[i] = (int) tick;
        shootEventEntity[i] = entityId;
        shootEventOther[i] = otherId;
        shootEventX[i] = x;
        shootEventY[i] = y;
    }

    private static final int EVENT_EXPLOSION = GameConstants.EVENT_EXPLOSION;
    private static final int EVENT_PROJECTILE_IMPACT = GameConstants.EVENT_PROJECTILE_IMPACT;
    private static final int EVENT_MELEE_HIT = GameConstants.EVENT_MELEE_HIT;
    private static final int EVENT_PLAYER_DIED = GameConstants.EVENT_PLAYER_DIED;
    private static final int EVENT_ENEMY_DIED = GameConstants.EVENT_ENEMY_DIED;
    private static final int EVENT_SHOT_FIRED = GameConstants.EVENT_SHOT_FIRED;

    /** Scratch for a line-of-sight hit point and a ray parameter. */
    private final int[] hitScratch = new int[2];
    private final long[] rayTScratch = new long[1];

    /** Pools of combat bodies. */
    public int projectileCount() {
        return projectileCount;
    }

    public Projectile projectile(int i) {
        return projectiles[i];
    }

    public int hostileCount() {
        return hostileCount;
    }

    public Hostile hostile(int i) {
        return hostiles[i];
    }

    /**
     * Spawns a hostile hit box for tests and (later) the stage 6 AI.  The pool
     * is bounded by {@code MAX_HOSTILES}; a miss returns null.
     */
    public Hostile spawnHostile(int entityId, int x, int y, int halfWidthPx, int heightPx,
                                int health, int armorPermille) {
        if (hostileCount >= hostiles.length) {
            return null;
        }
        Hostile h = hostiles[hostileCount];
        h.reset();
        h.poolIndex = hostileCount;
        h.entityId = entityId;
        h.posX = x * SUB;
        h.posY = y * SUB;
        h.halfWidthSub = halfWidthPx * SUB / 2;
        h.heightSub = heightPx * SUB;
        h.health = health;
        h.maxHealth = health;
        h.armorPermille = armorPermille;
        h.state = Hostile.STATE_ALIVE;
        h.facing = 1;
        hostileCount++;
        return h;
    }

    /**
     * Spawns a Stage 6 AI hostile from a template.  The pooled body gets a
     * {@link NavAgent} and a reusable path buffer sized to the loaded window,
     * so a wave spawn (outside the measured tick) is the only allocation and
     * every later tick reuses it.
     */
    public Hostile spawnEnemy(int entityId, EnemyTemplate tpl, int xPx, int yPx) {
        if (hostileCount >= hostiles.length) {
            return null;
        }
        Hostile h = hostiles[hostileCount];
        h.reset();
        h.poolIndex = hostileCount;
        h.entityId = entityId;
        h.posX = xPx * SUB;
        h.posY = yPx * SUB;
        h.halfWidthSub = tpl.halfWidthSub;
        h.heightSub = tpl.bodyHeightSub;
        h.armorPermille = tpl.armorPermille;
        h.health = tpl.health;
        h.maxHealth = tpl.health;
        h.massGrams = GameConstants.BASE_MASS_GRAMS;
        h.raceIndex = tpl.raceIndex;
        h.roleIndex = tpl.roleIndex;
        h.behavior = tpl.behavior;
        h.sim = this;
        h.movePermille = tpl.movePermille;
        h.damage = tpl.damage;
        h.detectRangePx = tpl.detectRangePx;
        h.attackRangePx = tpl.attackRangePx;
        h.projectileTypes = tpl.projectileTypes;
        h.projectileDamage = tpl.projectileDamage;
        h.fireIntervalTicks = tpl.fireIntervalTicks;
        h.muzzleY = tpl.muzzleY;
        h.facing = 1;
        h.state = Hostile.STATE_ALIVE;
        NavAgent ai = pooledAgents[hostileCount];
        if (ai == null) {
            ai = new NavAgent(tpl.mobility, tpl.halfWidthSub, tpl.bodyHeightSub);
            ai.attachPathBuffer(new int[nodeCapacity]);
            pooledAgents[hostileCount] = ai;
        } else {
            ai.reconfigure(tpl.mobility, tpl.halfWidthSub, tpl.bodyHeightSub,
                    GameConstants.SPEED_SUB_PER_TICK * h.movePermille / 1000);
        }
        ai.posX = h.posX;
        ai.posY = h.posY;
        ai.facing = 1;
        ai.grounded = true;
        h.ai = ai;
        hostileCount++;
        return h;
    }

    /**
     * Fires a hostile round at a player: {@code friendly=2} so it never hits
     * hostiles (no enemy-to-enemy weapon damage) and the player body is the
     * only contact.
     */
    public void spawnEnemyProjectile(Hostile h, PlayerState target) {
        if (projectileCount >= projectiles.length || h.projectileTypes == null
                || h.projectileTypes.length == 0) {
            return;
        }
        Projectile pr = projectiles[projectileCount];
        pr.reset();
        pr.poolIndex = projectileCount;
        pr.entityId = nextEntityId++;
        int type = h.projectileTypes[projectileCount % h.projectileTypes.length];
        pr.type = (byte) type;
        pr.ownerEntityId = h.entityId;
        pr.friendly = 2;
        int muzzleX = h.posX + h.facing * (h.halfWidthSub + 4 * SUB);
        int muzzleY = h.posY + h.muzzleY * SUB;
        pr.posX = muzzleX;
        pr.posY = muzzleY;
        int targetX = target.posX;
        int targetY = target.posY + target.crouchHeightSub / 2;
        long dx = targetX - muzzleX;
        long dy = targetY - muzzleY;
        long len = (long) Math.sqrt(dx * dx + dy * dy);
        int speed = WeaponProfile.speedSubPerTick(type);
        pr.velX = len == 0 ? speed : (int) (dx * speed / len);
        pr.velY = len == 0 ? 0 : (int) (dy * speed / len);
        pr.maxSpeedSub = speed;
        pr.damage = Math.max(1, h.projectileDamage);
        pr.rangeLeft = 1200 * SUB;
        pr.penetration = WeaponProfile.penetration(type);
        pr.fuseTicks = -1;
        pr.bouncePermille = 0;
        pr.homing = false;
        projectileCount++;
        pushEvent(EVENT_SHOT_FIRED, h.entityId, 0, muzzleX, muzzleY);
    }

    /** Applies damage to a player from an enemy attack. */
    public void damagePlayer(int slot, int dmg, int atX, int atY, int dir,
                             int knockbackScale, int sourceEntityId) {
        PlayerState p = players[slot];
        if (p == null || !p.active || p.state != PlayerState.STATE_ALIVE) {
            return;
        }
        int impact = Math.max(0, dmg);
        // The terminator power field absorbs a fixed amount per hit, dropping
        // off-line for a while once it has been exhausted.  A melee shield bash
        // and a field are the same absorb concept; the field always wins.
        if (p.powerField) {
            int absorbed = Math.min(impact, GameConstants.POWER_FIELD_ABSORB);
            impact -= absorbed;
            if (impact > 0) {
                // Exhausted mid-hit: eat the rest, field goes off-line.
                p.powerField = false;
                p.powerFieldCooldown = GameConstants.POWER_FIELD_OFF_TICKS;
            }
        }
        p.health -= impact;
        if (knockbackScale > 0 && dir != 0) {
            int k = Combat.knockbackSub(Math.max(1, dmg), GameConstants.BASE_MASS_GRAMS,
                    2 * TILE_SUB) * knockbackScale;
            p.posX += dir * k;
            p.velX += dir * k / 2;
        }
        if (p.health <= 0) {
            p.health = 0;
            p.state = PlayerState.STATE_CORPSE;
            p.velX = 0;
            p.velY = 0;
            pushEvent(EVENT_PLAYER_DIED, p.entityId, sourceEntityId, atX, atY);
        }
    }

    private int cooldownFor(int ratePermille) {
        if (ratePermille <= 0) {
            return Integer.MAX_VALUE;
        }
        return Math.max(1, GameConstants.TICK_HZ * 1000 / ratePermille);
    }

    /** Records a shot as a zero-alloc event ring entry. */
    private void pushShootEvent(PlayerState p, int eventEntityId, int x, int y) {
        if (shootEventCount >= shootEventKind.length) {
            return;
        }
        int i = shootEventCount++;
        shootEventKind[i] = GameConstants.EVENT_SHOT_FIRED;
        shootEventTick[i] = (int) tick;
        shootEventEntity[i] = eventEntityId;
        shootEventOther[i] = 0;
        shootEventX[i] = x;
        shootEventY[i] = y;
    }

    /**
     * Keeps the pregeneration window centred on the players.  A body may use the
     * window up to one section from its edge before the window moves, so a walk
     * across the world streams sections instead of hitting an invisible wall.
     */
    private void slideWindow(PlayerState p) {
        int section = Math.floorDiv(p.posX / SUB, GameConstants.SECTION_SIZE_PX);
        int margin = GameConstants.PREGENERATION_DEPTH - 1;
        if (section > world.focusSection() + margin) {
            world.focus(section - margin);
        } else if (section < world.focusSection() - margin) {
            world.focus(section + margin);
        }
    }

    private void clampToWindow(PlayerState p) {
        int minX = world.minX() * SUB + HALF_WIDTH;
        int maxX = world.maxX() * SUB - HALF_WIDTH;
        if (p.posX < minX) {
            p.posX = minX;
            p.velX = 0;
        } else if (p.posX > maxX) {
            p.posX = maxX;
            p.velX = 0;
        }
    }

    private void resolveHorizontal(PlayerState p) {
        int height = Math.max(CROUCH_HEIGHT, p.crouchHeightSub);
        int topRow = Math.floorDiv(p.posY + height - 1, TILE_SUB);
        int bottomRow = Math.floorDiv(p.posY, TILE_SUB);
        if (p.velX > 0) {
            int col = Math.floorDiv(p.posX + HALF_WIDTH - 1, TILE_SUB);
            for (int row = bottomRow; row <= topRow; row++) {
                if (world.solid(col, row)) {
                    p.posX = col * TILE_SUB - HALF_WIDTH;
                    p.velX = 0;
                    return;
                }
            }
        } else if (p.velX < 0) {
            int col = Math.floorDiv(p.posX - HALF_WIDTH, TILE_SUB);
            for (int row = bottomRow; row <= topRow; row++) {
                if (world.solid(col, row)) {
                    p.posX = (col + 1) * TILE_SUB + HALF_WIDTH;
                    p.velX = 0;
                    return;
                }
            }
        }
    }

    private void resolveVertical(PlayerState p, int previousY) {
        int height = Math.max(CROUCH_HEIGHT, p.crouchHeightSub);
        int leftCol = Math.floorDiv(p.posX - HALF_WIDTH, TILE_SUB);
        int rightCol = Math.floorDiv(p.posX + HALF_WIDTH - 1, TILE_SUB);
        p.grounded = false;
        if (p.velY > 0) {
            int row = Math.floorDiv(p.posY + height, TILE_SUB);
            for (int col = leftCol; col <= rightCol; col++) {
                if (world.solid(col, row)) {
                    p.posY = row * TILE_SUB - height;
                    p.velY = 0;
                    return;
                }
            }
            return;
        }
        int fromRow = Math.floorDiv(previousY - 1, TILE_SUB);
        int toRow = Math.floorDiv(p.posY, TILE_SUB);
        for (int row = fromRow; row >= toRow; row--) {
            int top = (row + 1) * TILE_SUB;
            for (int col = leftCol; col <= rightCol; col++) {
                if (world.solid(col, row) || world.oneWay(col, row)) {
                    p.posY = top;
                    p.velY = 0;
                    p.grounded = true;
                    return;
                }
            }
        }
    }

    /** Drains and clears the shot event ring.  Called by the session thread. */
    public void drainShootEvents() {
        shootEventCount = 0;
    }

    public int shootEventCount() {
        return shootEventCount;
    }

    public int shootEventKind(int i) {
        return shootEventKind[i];
    }

    public int shootEventTick(int i) {
        return shootEventTick[i];
    }

    public int shootEventEntity(int i) {
        return shootEventEntity[i];
    }

    public int shootEventOther(int i) {
        return shootEventOther[i];
    }

    public int shootEventX(int i) {
        return shootEventX[i];
    }

    public int shootEventY(int i) {
        return shootEventY[i];
    }

    public static final class Buttons {
        public static final int JUMP = 1;
        public static final int FIRE = 1 << 1;
        public static final int ALT_FIRE = 1 << 2;
        public static final int CROUCH = 1 << 3;
        public static final int USE = 1 << 4;

        private Buttons() {
        }
    }
}
