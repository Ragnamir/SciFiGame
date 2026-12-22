package com.coop.platformer.session;

import com.coop.platformer.GameConstants;
import com.coop.platformer.sim.CharacterConfig;
import com.coop.platformer.sim.PlayerState;
import com.coop.platformer.sim.Simulation;
import com.coop.platformer.wire.ByteSink;

/**
 * Server side of one player slot: identity, character config, transport and the
 * per-client delta baseline.
 *
 * <p>The baseline arrays turn each tick into a real delta: an entity is written
 * only when its state differs from what this client was last told, and ids that
 * disappeared are reported once.  Everything except the transport reference is
 * touched only by the session thread.
 */
public final class PlayerLink {
    private final int slot;
    private final int playerId;
    private final String name;
    private final String token;
    private final CharacterConfig config;
    private final PlayerState player;
    private final long reservedAtNanos;

    private ConnectionSink sink;
    private boolean attached;
    private boolean welcomePending;
    private boolean timeSyncPending;
    private long pendingClientTimeMs;
    private long lastSnapshotTick = -1;
    private int lastSeq;

    private final boolean[] sent = new boolean[GameConstants.MAX_PLAYERS];
    private final int[] sentId = new int[GameConstants.MAX_PLAYERS];
    private final int[] sentPosX = new int[GameConstants.MAX_PLAYERS];
    private final int[] sentPosY = new int[GameConstants.MAX_PLAYERS];
    private final int[] sentVelX = new int[GameConstants.MAX_PLAYERS];
    private final int[] sentVelY = new int[GameConstants.MAX_PLAYERS];
    private final int[] sentFacing = new int[GameConstants.MAX_PLAYERS];
    private final int[] sentHealth = new int[GameConstants.MAX_PLAYERS];
    private final int[] sentMaxHealth = new int[GameConstants.MAX_PLAYERS];
    private final int[] sentState = new int[GameConstants.MAX_PLAYERS];
    private final int[] sentCrouch = new int[GameConstants.MAX_PLAYERS];
    private final int[] sentPrimaryMag = new int[GameConstants.MAX_PLAYERS];
    private final int[] sentPrimaryReload = new int[GameConstants.MAX_PLAYERS];
    private final int[] sentSecondaryMag = new int[GameConstants.MAX_PLAYERS];
    private final int[] sentSecondaryReload = new int[GameConstants.MAX_PLAYERS];

    PlayerLink(int slot, int playerId, String name, String token, CharacterConfig config,
               PlayerState player) {
        this.slot = slot;
        this.playerId = playerId;
        this.name = name;
        this.token = token;
        this.config = config;
        this.player = player;
        this.reservedAtNanos = System.nanoTime();
    }

    public int slot() {
        return slot;
    }

    public int playerId() {
        return playerId;
    }

    public String name() {
        return name;
    }

    public String token() {
        return token;
    }

    public CharacterConfig config() {
        return config;
    }

    public PlayerState player() {
        return player;
    }

    public ConnectionSink sink() {
        return sink;
    }

    public boolean attached() {
        return attached;
    }

    void attach(ConnectionSink sink) {
        this.sink = sink;
        this.attached = true;
        this.welcomePending = true;
    }

    boolean expired(long nowNanos) {
        return !attached && nowNanos - reservedAtNanos > GameConstants.ATTACH_TIMEOUT_MS * 1_000_000L;
    }

    boolean welcomePending() {
        return welcomePending;
    }

    void clearWelcome() {
        welcomePending = false;
    }

    boolean timeSyncPending() {
        return timeSyncPending;
    }

    long pendingClientTimeMs() {
        return pendingClientTimeMs;
    }

    void requestTimeSync(long clientTimeMs) {
        this.timeSyncPending = true;
        this.pendingClientTimeMs = clientTimeMs;
    }

    void clearTimeSync() {
        timeSyncPending = false;
    }

    long lastSnapshotTick() {
        return lastSnapshotTick;
    }

    void markSnapshot(long tick) {
        lastSnapshotTick = tick;
    }

    int lastSeq() {
        return lastSeq;
    }

    void noteInput(int seq) {
        lastSeq = seq;
    }

    /**
     * Records the state as delivered and reports whether it differed from the
     * previous baseline.
     */
    public boolean markSent(PlayerState p) {
        int s = p.slot;
        int crouch = p.crouching ? 1 : 0;
        boolean changed = !sent[s]
                || sentId[s] != p.entityId
                || sentPosX[s] != p.posX
                || sentPosY[s] != p.posY
                || sentVelX[s] != p.velX
                || sentVelY[s] != p.velY
                || sentFacing[s] != p.facing
                || sentHealth[s] != p.health
                || sentMaxHealth[s] != p.maxHealth
                || sentState[s] != p.state
                || sentCrouch[s] != crouch
                || sentPrimaryMag[s] != p.primaryMag
                || sentPrimaryReload[s] != p.primaryReload
                || sentSecondaryMag[s] != p.secondaryMag
                || sentSecondaryReload[s] != p.secondaryReload;
        if (changed) {
            sent[s] = true;
            sentId[s] = p.entityId;
            sentPosX[s] = p.posX;
            sentPosY[s] = p.posY;
            sentVelX[s] = p.velX;
            sentVelY[s] = p.velY;
            sentFacing[s] = p.facing;
            sentHealth[s] = p.health;
            sentMaxHealth[s] = p.maxHealth;
            sentState[s] = p.state;
            sentCrouch[s] = crouch;
            sentPrimaryMag[s] = p.primaryMag;
            sentPrimaryReload[s] = p.primaryReload;
            sentSecondaryMag[s] = p.secondaryMag;
            sentSecondaryReload[s] = p.secondaryReload;
        }
        return changed;
    }

    /** Rebuilds the baseline from the current world after a full snapshot. */
    public void resetBaseline(Simulation sim) {
        for (int s = 0; s < GameConstants.MAX_PLAYERS; s++) {
            PlayerState p = sim.player(s);
            sent[s] = p.active;
            if (p.active) {
                sentId[s] = p.entityId;
                sentPosX[s] = p.posX;
                sentPosY[s] = p.posY;
                sentVelX[s] = p.velX;
                sentVelY[s] = p.velY;
                sentFacing[s] = p.facing;
                sentHealth[s] = p.health;
                sentMaxHealth[s] = p.maxHealth;
                sentState[s] = p.state;
                sentCrouch[s] = p.crouching ? 1 : 0;
                sentPrimaryMag[s] = p.primaryMag;
                sentPrimaryReload[s] = p.primaryReload;
                sentSecondaryMag[s] = p.secondaryMag;
                sentSecondaryReload[s] = p.secondaryReload;
            }
        }
    }

    /**
     * Writes ids this client still believes in but that no longer exist.  The
     * caller has already opened the packed {@code repeated uint32} field, so the
     * values are raw varints rather than tagged fields.
     */
    public int writeRemoved(ByteSink sink, Simulation sim) {
        int count = 0;
        for (int s = 0; s < GameConstants.MAX_PLAYERS; s++) {
            if (sent[s] && !sim.player(s).active) {
                sink.varint(sentId[s]);
                sent[s] = false;
                count++;
            }
        }
        return count;
    }
}
