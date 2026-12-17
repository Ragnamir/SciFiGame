package com.coop.platformer.net;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.coop.platformer.session.Session;
import org.junit.jupiter.api.Test;

class SessionRegistryTest {
    @Test
    void stoppedSessionStaysReadableUntilRetentionElapses() throws Exception {
        SessionRegistry registry = new SessionRegistry();
        Session running = registry.create("live", 1);
        Session doomed = registry.create("dead", 2);
        assertNotNull(running);
        assertNotNull(doomed);
        doomed.stop("test");
        doomed.awaitStop(2000);
        assertEquals(Session.State.STOPPED, doomed.state());

        // The contract says the final status stays readable, so a fresh stop
        // must survive a reap.
        registry.reap();
        assertSame(doomed, registry.get("dead"), "freshly stopped session must stay readable");
        assertSame(running, registry.get("live"), "running session must survive");
        registry.shutdown();
    }

    @Test
    void reapDropsOnlySessionsPastRetention() throws Exception {
        SessionRegistry registry = new SessionRegistry();
        Session running = registry.create("live", 1);
        Session doomed = registry.create("dead", 2);
        doomed.stop("test");
        doomed.awaitStop(2000);

        long past = System.currentTimeMillis()
                + com.coop.platformer.GameConstants.STOPPED_SESSION_RETENTION_MS + 1;
        assertTrue(doomed.reapable(past), "a stopped session must become reapable with age");
        assertFalse(running.reapable(past), "a running session is never reapable");

        registry.reap();
        assertSame(doomed, registry.get("dead"), "retention has not elapsed yet");

        registry.reap(past);
        assertNull(registry.get("dead"), "expired session must be dropped");
        assertSame(running, registry.get("live"), "running session must survive");
        registry.shutdown();
    }
}
