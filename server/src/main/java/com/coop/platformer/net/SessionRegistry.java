package com.coop.platformer.net;

import com.coop.platformer.session.Session;
import com.coop.platformer.sim.WaveSpawn;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicLong;

/**
 * Owns the live sessions of one server process.  Optionally carries a shared
 * test-wave queue ({@link WaveSpawn} is immutable), installed once at startup
 * and handed to every new session; {@code null} leaves waves disabled.
 */
public final class SessionRegistry {
    private final Map<String, Session> sessions = new ConcurrentHashMap<>();
    private final AtomicLong sequence = new AtomicLong();
    private volatile WaveSpawn[] waves;

    /** Installs the shared wave queue used for every newly created session. */
    public void setWaves(WaveSpawn[] waves) {
        this.waves = waves;
    }

    /**
     * Creates and starts a session.  A requested id that is already in use is
     * rejected, so a retry can never adopt someone else's world.
     */
    public Session create(String requestedId, int seed) {
        String id = requestedId == null || requestedId.isBlank()
                ? "s" + Long.toUnsignedString(sequence.incrementAndGet(), 36)
                : requestedId.trim();
        Session session = new Session(id, seed, waves);
        if (sessions.putIfAbsent(id, session) != null) {
            return null;
        }
        session.start();
        return session;
    }

    /**
     * Session by id, including a stopped one: callers distinguish "unknown" from
     * "stopped" so a client can read a final status instead of a bare 404.
     */
    public Session get(String id) {
        return id == null ? null : sessions.get(id);
    }

    /**
     * Drops stopped sessions once their status has been readable for
     * {@link GameConstants#STOPPED_SESSION_RETENTION_MS}.  Reaping by age rather
     * than immediately keeps "read the final STOPPED status" working while still
     * releasing the world and simulation of finished sessions.
     */
    public void reap() {
        reap(System.currentTimeMillis());
    }

    /** Reap as of a supplied clock; the age-based variant is used by tests. */
    void reap(long nowMs) {
        sessions.entrySet().removeIf(entry -> entry.getValue().reapable(nowMs));
    }

    public int size() {
        return sessions.size();
    }

    public void shutdown() {
        for (Session session : sessions.values()) {
            session.stop("server shutdown");
        }
        for (Session session : sessions.values()) {
            session.awaitStop(1000);
        }
        sessions.clear();
    }
}
