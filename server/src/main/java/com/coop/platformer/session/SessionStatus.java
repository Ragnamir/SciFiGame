package com.coop.platformer.session;

import com.coop.platformer.GameConstants;
import java.util.concurrent.atomic.AtomicLong;

/**
 * Status published by the session thread for observers outside the tick.
 *
 * <p>Publishing is a seqlock: the version goes odd while the fields are being
 * written and even once they are consistent.  A reader retries until it sees an
 * even version both before and after the copy, so an HTTP status call never
 * mixes the tick of one publish with the player count of another, and the tick
 * loop still allocates nothing.
 *
 * <p>This is the only session state allowed to be read off-thread: it is a
 * metrics record, not simulation state.
 */
public final class SessionStatus {
    /** Coherent copy of one publish, taken off the tick thread. */
    public record Snapshot(String id, String state, long tick, int players, int reserved, int seed,
                           long p99TickNanos, long maxTickNanos, long totalTicks, long lateTicks) {
        public int protocolVersion() {
            return GameConstants.PROTOCOL_VERSION;
        }

        public int maxPlayers() {
            return GameConstants.MAX_PLAYERS;
        }

        public int tickHz() {
            return GameConstants.TICK_HZ;
        }
    }

    private final AtomicLong version = new AtomicLong();
    private String id = "";
    private String state = "";
    private long tick;
    private int players;
    private int reserved;
    private int seed;
    private long p99TickNanos;
    private long maxTickNanos;
    private long totalTicks;
    private long lateTicks;

    void publish(String id, String state, long tick, int players, int reserved, int seed,
                 long p99TickNanos, long maxTickNanos, long totalTicks, long lateTicks) {
        long start = version.get();
        version.set(start + 1);
        this.id = id;
        this.state = state;
        this.tick = tick;
        this.players = players;
        this.reserved = reserved;
        this.seed = seed;
        this.p99TickNanos = p99TickNanos;
        this.maxTickNanos = maxTickNanos;
        this.totalTicks = totalTicks;
        this.lateTicks = lateTicks;
        version.set(start + 2);
    }

    /** Copies the last consistent publish; retries while a publish is in flight. */
    public Snapshot read() {
        while (true) {
            long start = version.get();
            if ((start & 1L) != 0) {
                Thread.onSpinWait();
                continue;
            }
            String seenId = id;
            String seenState = state;
            long seenTick = tick;
            int seenPlayers = players;
            int seenReserved = reserved;
            int seenSeed = seed;
            long seenP99 = p99TickNanos;
            long seenMax = maxTickNanos;
            long seenTotal = totalTicks;
            long seenLate = lateTicks;
            if (version.get() == start) {
                return new Snapshot(seenId, seenState, seenTick, seenPlayers, seenReserved, seenSeed,
                        seenP99, seenMax, seenTotal, seenLate);
            }
        }
    }
}
