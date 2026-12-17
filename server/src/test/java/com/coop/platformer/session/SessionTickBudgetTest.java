package com.coop.platformer.session;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.coop.platformer.GameConstants;
import java.lang.management.ManagementFactory;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

/**
 * Stage 1 acceptance for the threading and allocation rules of a real session
 * loop, as opposed to the pure simulation measured by
 * {@code TickAllocationTest}.
 *
 * <p>The sink is a no-op so the measurement covers the tick itself: commands,
 * simulation, delta encoding, event flush and status publish.
 */
class SessionTickBudgetTest {
    private static final int WARMUP_TICKS = 60;
    private static final int MEASURED_TICKS = 120;

    @Test
    void tickLoopDoesNotAllocateAfterWarmup() throws Exception {
        com.sun.management.ThreadMXBean bean =
                (com.sun.management.ThreadMXBean) ManagementFactory.getThreadMXBean();
        if (!bean.isThreadAllocatedMemorySupported()) {
            return;
        }
        bean.setThreadAllocatedMemoryEnabled(true);

        Session session = new Session("alloc", 777);
        session.start();
        try {
            for (int i = 0; i < GameConstants.MAX_PLAYERS; i++) {
                JoinOutcome outcome = session.join("bot" + i, 2000);
                assertTrue(outcome.accepted(), outcome.message());
                assertTrue(session.attach(outcome.token(), new NullSink(), 2000));
            }
            waitFor(() -> session.tick() > WARMUP_TICKS, 10_000);

            long threadId = session.ownerThread().threadId();
            long beforeTick = session.tick();
            long beforeBytes = bean.getThreadAllocatedBytes(threadId);
            waitFor(() -> session.tick() >= beforeTick + MEASURED_TICKS, 20_000);
            long ticks = session.tick() - beforeTick;
            long allocated = bean.getThreadAllocatedBytes(threadId) - beforeBytes;

            long perTick = allocated / Math.max(1, ticks);
            assertTrue(perTick <= 64,
                    "session tick allocated " + perTick + " bytes/tick over " + ticks + " ticks");
        } finally {
            session.stop("allocation test done");
            session.awaitStop(3000);
        }
    }

    @Test
    void lifecycleRequestsAreOnlyAppliedByTheSessionThread() throws Exception {
        Session session = new Session("queued", 5);
        try {
            assertFalse(session.isOwnerThread(), "the caller must not be the tick thread");
            assertNotEquals(Thread.currentThread(), session.ownerThread());

            CompletableFuture<JoinOutcome> pending = session.requestJoin("alice");
            Thread.sleep(50);
            assertFalse(pending.isDone(), "join must wait for the session thread");
            assertEquals(0, session.playerCount());
            assertEquals(0, session.reservedCount());

            session.start();
            JoinOutcome outcome = pending.get(2, TimeUnit.SECONDS);
            assertTrue(outcome.accepted(), outcome.message());
            assertEquals(1, session.reservedCount());
            assertTrue(session.isOwnerThread() == false);
        } finally {
            session.stop("queued test done");
            session.awaitStop(3000);
        }
    }

    @Test
    void inputFromAnyThreadIsIgnoredForAnUnattachedPlayer() throws Exception {
        Session session = new Session("input", 6);
        session.start();
        try {
            session.submitInput(99, 1, 1, 0, 0);
            Thread.sleep(100);
            assertEquals(0, session.playerCount(), "no player means no state change");
        } finally {
            session.stop("input test done");
            session.awaitStop(3000);
        }
    }

    /** Allocation-free transport: nothing is copied and nothing is parsed. */
    private static final class NullSink implements ConnectionSink {
        @Override
        public boolean offer(byte[] data, int offset, int length) {
            return true;
        }

        @Override
        public void close(int statusCode, String reason) {
        }

        @Override
        public boolean isOpen() {
            return true;
        }
    }

    private static void waitFor(java.util.function.BooleanSupplier condition, long timeoutMs)
            throws InterruptedException {
        long deadline = System.currentTimeMillis() + timeoutMs;
        while (System.currentTimeMillis() < deadline) {
            if (condition.getAsBoolean()) {
                return;
            }
            Thread.sleep(5);
        }
        throw new AssertionError("condition not met within " + timeoutMs + "ms");
    }
}
