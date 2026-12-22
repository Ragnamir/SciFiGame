package com.coop.platformer.wire;

import com.coop.platformer.GameConstants;
import com.coop.platformer.session.PlayerLink;
import com.coop.platformer.sim.CharacterConfig;
import com.coop.platformer.sim.Platform;
import com.coop.platformer.sim.PlayerState;
import com.coop.platformer.sim.Projectile;
import com.coop.platformer.sim.Section;
import com.coop.platformer.sim.Simulation;
import com.coop.platformer.sim.WeaponProfile;
import com.coop.platformer.sim.World;
import java.nio.charset.StandardCharsets;

/**
 * Hand written encoder for {@code ServerMessage}.  The generated builders
 * allocate a message graph per frame, which is fine for the join path but not
 * for a 30 Hz broadcast, so the tick writes straight into a reused
 * {@link ByteSink}.
 *
 * <p>Field numbers mirror game.proto.  {@code FrameEncoderTest} decodes the
 * output with the generated classes, so the two cannot drift apart silently.
 */
public final class FrameEncoder {
    public static final int KIND_PLAYER = 1;
    public static final int KIND_PROJECTILE = 3;
    public static final int KIND_ENEMY = 4;
    public static final int KIND_PARTICLE = 5;

    private static final int SERVER_WELCOME = 1;
    private static final int SERVER_UPDATE = 2;
    private static final int SERVER_SNAPSHOT = 3;
    private static final int SERVER_EVENTS = 4;
    private static final int SERVER_TIME_SYNC = 5;
    private static final int SERVER_ERROR = 6;
    private static final int SERVER_CLOSED = 7;

    private static final int ENTITY_ID = 1;
    private static final int ENTITY_KIND = 2;
    private static final int ENTITY_POS = 3;
    private static final int ENTITY_VEL = 4;
    private static final int ENTITY_STATE = 5;
    private static final int ENTITY_FACING = 6;
    private static final int ENTITY_HEALTH = 7;
    private static final int ENTITY_PLAYER = 8;
    private static final int ENTITY_INPUT_SEQ = 9;
    private static final int ENTITY_CROUCH = 10;
    private static final int ENTITY_PROJECTILE_TYPE = 11;
    private static final int ENTITY_RACE_ID = 12;
    private static final int ENTITY_ROLE_ID = 13;
    private static final int ENTITY_CORPSE_FADING = 14;
    private static final int ENTITY_CORPSE_FALLING = 15;
    private static final int ENTITY_PARTICLE_TYPE = 16;
    private static final int ENTITY_PRIMARY_MAG = 17;
    private static final int ENTITY_PRIMARY_MAG_RELOAD = 18;
    private static final int ENTITY_SECONDARY_MAG = 19;
    private static final int ENTITY_SECONDARY_MAG_RELOAD = 20;
    private static final int ENTITY_MAX_HEALTH = 21;

    /**
     * Precomputed UTF-8 of the race/role ids: the tick writes them with
     * {@link ByteSink#bytes} (a pure memcpy) rather than {@code string},
     * which allocates, keeping the enemy layer zero-alloc.
     */
    private static final byte[][] RACE_BYTES = utf8(GameConstants.RACES);
    private static final byte[][] ROLE_BYTES = utf8(GameConstants.ROLES);

    private static byte[][] utf8(String[] values) {
        byte[][] out = new byte[values.length][];
        for (int i = 0; i < values.length; i++) {
            out[i] = values[i].getBytes(StandardCharsets.UTF_8);
        }
        return out;
    }

    private FrameEncoder() {
    }

    /** Full state for one client; the caller resets that client's baseline. */
    public static int encodeSnapshot(ByteSink sink, Simulation sim, long tick, int seed) {
        sink.reset();
        int message = sink.beginNested(SERVER_SNAPSHOT);
        sink.uint64(1, tick);
        sink.uint32(2, seed);
        for (int slot = 0; slot < GameConstants.MAX_PLAYERS; slot++) {
            PlayerState player = sim.player(slot);
            if (player.active) {
                entity(sink, 3, player);
            }
        }
        // Projectiles are transient and always moving, so a snapshot carries
        // every live one, not a delta per link.
        for (int i = 0; i < sim.projectileCount(); i++) {
            projectile(sink, 3, sim.projectile(i));
        }
        // Enemies, like projectiles, form a wholesale-replaced layer: the
        // client redraws all of them from every frame.  Corpses ride the same
        // list so the fade-out is visible and a respawn needs no baseline.
        for (int i = 0; i < sim.hostileCount(); i++) {
            enemy(sink, 3, sim.hostile(i));
        }
        for (int i = 0; i < sim.particleCount(); i++) {
            particle(sink, 3, sim.particle(i));
        }
        sink.endNested(message);
        return sink.position();
    }

    /** Delta frame: only entities this link has not seen in this state yet. */
    public static int encodeUpdate(ByteSink sink, Simulation sim, PlayerLink link, long tick) {
        sink.reset();
        int message = sink.beginNested(SERVER_UPDATE);
        sink.uint64(1, tick);
        for (int slot = 0; slot < GameConstants.MAX_PLAYERS; slot++) {
            PlayerState player = sim.player(slot);
            if (player.active && link.markSent(player)) {
                entity(sink, 2, player);
            }
        }
        // The client replaces its whole projectile layer from this list, so no
        // dedup or removal bookkeeping is needed on the per-link baseline.
        for (int i = 0; i < sim.projectileCount(); i++) {
            projectile(sink, 2, sim.projectile(i));
        }
        for (int i = 0; i < sim.hostileCount(); i++) {
            enemy(sink, 2, sim.hostile(i));
        }
        for (int i = 0; i < sim.particleCount(); i++) {
            particle(sink, 2, sim.particle(i));
        }
        int removed = sink.beginNested(3);
        link.writeRemoved(sink, sim);
        sink.endNested(removed);
        sink.endNested(message);
        return sink.position();
    }

    public static int encodeWelcome(ByteSink sink, int playerId, CharacterConfig config, World world,
                                    long tick, long serverTimeMs, long clientTimeMs) {
        sink.reset();
        int message = sink.beginNested(SERVER_WELCOME);
        sink.uint64(1, tick);
        sink.uint32(2, playerId);
        int configField = sink.beginNested(3);
        config(sink, config);
        sink.endNested(configField);
        int worldField = sink.beginNested(4);
        world(sink, world);
        sink.endNested(worldField);
        int timeField = sink.beginNested(5);
        timeSync(sink, clientTimeMs, serverTimeMs, tick);
        sink.endNested(timeField);
        sink.endNested(message);
        return sink.position();
    }

    public static int encodeTimeSync(ByteSink sink, long clientTimeMs, long serverTimeMs, long tick) {
        sink.reset();
        int message = sink.beginNested(SERVER_TIME_SYNC);
        timeSync(sink, clientTimeMs, serverTimeMs, tick);
        sink.endNested(message);
        return sink.position();
    }

    public static int encodeEvents(ByteSink sink, int count, int[] kind, long[] eventTick, int[] entityId,
                                   int[] otherId, int[] x, int[] y) {
        sink.reset();
        int message = sink.beginNested(SERVER_EVENTS);
        for (int i = 0; i < count; i++) {
            int event = sink.beginNested(1);
            sink.uint32(1, kind[i]);
            sink.uint64(2, eventTick[i]);
            sink.uint32(3, entityId[i]);
            sink.uint32(4, otherId[i]);
            sink.sint32(5, x[i]);
            sink.sint32(6, y[i]);
            sink.endNested(event);
        }
        sink.endNested(message);
        return sink.position();
    }

    public static int encodeError(ByteSink sink, int code, String text) {
        sink.reset();
        int outer = sink.beginNested(SERVER_ERROR);
        sink.uint32(1, code);
        sink.string(2, text);
        sink.endNested(outer);
        return sink.position();
    }

    public static int encodeClosed(ByteSink sink, String reason, long tick) {
        sink.reset();
        int outer = sink.beginNested(SERVER_CLOSED);
        sink.string(1, reason);
        sink.uint64(2, tick);
        sink.endNested(outer);
        return sink.position();
    }

    private static void entity(ByteSink sink, int field, PlayerState player) {
        int entity = sink.beginNested(field);
        sink.uint32(ENTITY_ID, player.entityId);
        sink.uint32(ENTITY_KIND, KIND_PLAYER);
        int pos = sink.beginNested(ENTITY_POS);
        sink.sint32(1, player.posX);
        sink.sint32(2, player.posY);
        sink.endNested(pos);
        int vel = sink.beginNested(ENTITY_VEL);
        sink.sint32(1, player.velX);
        sink.sint32(2, player.velY);
        sink.endNested(vel);
        sink.uint32(ENTITY_STATE, player.state);
        sink.sint32(ENTITY_FACING, player.facing);
        sink.sint32(ENTITY_HEALTH, player.health);
        sink.sint32(ENTITY_MAX_HEALTH, player.maxHealth);
        sink.uint32(ENTITY_PLAYER, player.playerId);
        sink.uint32(ENTITY_INPUT_SEQ, player.lastInputSeq);
        if (player.crouching) {
            sink.bool(ENTITY_CROUCH, true);
        }
        // Live magazine state.  Both numbers are always written for a channel
        // that has a magazine: "0 rounds" during a reload and "0 ticks left"
        // are real values, and the client merges deltas, so an omitted field
        // would leave a stale counter on screen.  Melee/shield channels write
        // nothing.
        if (WeaponProfile.magazineCapacity(player.primaryId) > 0) {
            sink.uint32(ENTITY_PRIMARY_MAG, player.primaryMag);
            sink.uint32(ENTITY_PRIMARY_MAG_RELOAD, player.primaryReload);
        }
        if (player.hasSecondary && WeaponProfile.magazineCapacity(player.secondaryId) > 0) {
            sink.uint32(ENTITY_SECONDARY_MAG, player.secondaryMag);
            sink.uint32(ENTITY_SECONDARY_MAG_RELOAD, player.secondaryReload);
        }
        sink.endNested(entity);
    }

    /**
     * A live projectile.  Only the visual/hitbox essentials travel: id, kind,
     * position, velocity, state and the delivery type.  Unlike a body whose
     * {@code pos} is the feet point (contract §Coordinates), a projectile's
     * {@code pos} is its centre, because it is rendered as a sprite centred on
     * the point.  The client replaces its projectile layer wholesale from each
     * frame, so there is no per-link delta bookkeeping for a transient entity.
     */
    private static void projectile(ByteSink sink, int field, Projectile pr) {
        int entity = sink.beginNested(field);
        sink.uint32(ENTITY_ID, pr.entityId);
        sink.uint32(ENTITY_KIND, KIND_PROJECTILE);
        int pos = sink.beginNested(ENTITY_POS);
        sink.sint32(1, pr.posX);
        sink.sint32(2, pr.posY);
        sink.endNested(pos);
        int vel = sink.beginNested(ENTITY_VEL);
        sink.sint32(1, pr.velX);
        sink.sint32(2, pr.velY);
        sink.endNested(vel);
        sink.uint32(ENTITY_STATE, pr.state);
        sink.uint32(ENTITY_PROJECTILE_TYPE, pr.type);
        sink.endNested(entity);
    }

    /**
     * A hostile body.  Like a projectile it is a wholesale layer, so no
     * per-link delta bookkeeping: the client clears its enemy list and redraws
     * from this frame.  Race/role ride along so the client can pick the right
     * sprite pipeline output; a corpse keeps its ids for the fade-out.
     */
    private static void enemy(ByteSink sink, int field, com.coop.platformer.sim.Hostile h) {
        int entity = sink.beginNested(field);
        sink.uint32(ENTITY_ID, h.entityId);
        sink.uint32(ENTITY_KIND, KIND_ENEMY);
        int pos = sink.beginNested(ENTITY_POS);
        sink.sint32(1, h.posX);
        sink.sint32(2, h.posY);
        sink.endNested(pos);
        int vel = sink.beginNested(ENTITY_VEL);
        sink.sint32(1, h.velX);
        sink.sint32(2, h.velY);
        sink.endNested(vel);
        sink.uint32(ENTITY_STATE, h.state);
        sink.sint32(ENTITY_FACING, h.facing);
        sink.sint32(ENTITY_HEALTH, h.health);
        if (h.state == com.coop.platformer.sim.Hostile.STATE_CORPSE) {
            if (h.corpseFading) {
                sink.bool(ENTITY_CORPSE_FADING, true);
            }
            if (h.corpseFalling) {
                sink.bool(ENTITY_CORPSE_FALLING, true);
            }
        }
        byte[] race = RACE_BYTES[h.raceIndex];
        byte[] role = ROLE_BYTES[h.roleIndex];
        sink.bytes(ENTITY_RACE_ID, race, 0, race.length);
        sink.bytes(ENTITY_ROLE_ID, role, 0, role.length);
        sink.endNested(entity);
    }

    /**
     * A Stage 7 particle (blood, spark or debris) from the unified pool.  Like
     * projectiles and enemies it is a wholesale-replaced layer; the position is
     * the particle's centre and the particle type lets the client pick a small
     * primitive per family (fading over the remaining life).
     */
    private static void particle(ByteSink sink, int field, com.coop.platformer.sim.Particle pt) {
        int entity = sink.beginNested(field);
        sink.uint32(ENTITY_ID, pt.entityId);
        sink.uint32(ENTITY_KIND, KIND_PARTICLE);
        int pos = sink.beginNested(ENTITY_POS);
        sink.sint32(1, pt.posX);
        sink.sint32(2, pt.posY);
        sink.endNested(pos);
        int vel = sink.beginNested(ENTITY_VEL);
        sink.sint32(1, pt.velX);
        sink.sint32(2, pt.velY);
        sink.endNested(vel);
        sink.uint32(ENTITY_STATE, pt.lifeTicks);
        sink.uint32(ENTITY_PARTICLE_TYPE, pt.type);
        sink.endNested(entity);
    }

    private static void timeSync(ByteSink sink, long clientTimeMs, long serverTimeMs, long tick) {
        sink.uint64(1, clientTimeMs);
        sink.uint64(2, serverTimeMs);
        sink.uint64(3, tick);
        sink.uint32(4, GameConstants.TICK_HZ);
    }

    private static void config(ByteSink sink, CharacterConfig config) {
        sink.uint32(1, config.configSeed());
        sink.string(2, config.archetype());
        sink.string(3, config.race());
        if (config.primary() != null) {
            int field = sink.beginNested(4);
            weapon(sink, config.primary());
            sink.endNested(field);
        }
        if (config.secondary() != null) {
            int field = sink.beginNested(5);
            weapon(sink, config.secondary());
            sink.endNested(field);
        }
        int stats = sink.beginNested(6);
        sink.sint32(1, config.stats().health());
        sink.sint32(2, config.stats().massGrams());
        sink.sint32(3, config.stats().movePermille());
        sink.sint32(4, config.stats().jumpPermille());
        sink.endNested(stats);
        int sprite = sink.beginNested(7);
        sink.string(1, config.sprite().race());
        sink.string(2, config.sprite().role());
        sink.string(3, config.sprite().palette());
        sink.uint32(4, config.sprite().spriteSeed());
        for (String part : config.sprite().parts()) {
            sink.string(5, part);
        }
        sink.endNested(sprite);
    }

    private static void weapon(ByteSink sink, CharacterConfig.Weapon weapon) {
        sink.string(1, weapon.id());
        sink.string(2, weapon.displayName());
        sink.bool(3, weapon.twoHanded());
        sink.sint32(4, weapon.damagePermille());
        sink.sint32(5, weapon.ratePermille());
        if (weapon.autoFire()) {
            sink.bool(6, true);
        }
        // Static magazine shape so the HUD can print "rounds / capacity" and a
        // reload countdown without duplicating the server's weapon table.
        int mag = WeaponProfile.magazineCapacity(weapon.id());
        if (mag > 0) {
            sink.uint32(7, mag);
            sink.uint32(8, WeaponProfile.reloadTicks(weapon.id()));
        }
    }

    private static void world(ByteSink sink, World world) {
        sink.uint32(1, world.seed());
        sink.sint32(2, world.minX());
        sink.sint32(3, world.maxX());
        sink.sint32(4, world.groundY());
        for (Platform platform : world.platforms()) {
            int field = sink.beginNested(5);
            sink.sint32(1, platform.x());
            sink.sint32(2, platform.y());
            sink.sint32(3, platform.width());
            sink.sint32(4, platform.height());
            sink.bool(5, platform.oneWay());
            sink.endNested(field);
        }
        sink.uint32(6, world.layoutHash());
        sink.sint32(7, GameConstants.TILE_PX);
        sink.sint32(8, Section.COLS);
        sink.sint32(9, GameConstants.WORLD_HEIGHT_TILES);
        sink.sint32(10, world.firstLoadedSection());
        sink.sint32(11, world.lastLoadedSection());
    }
}
