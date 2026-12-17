package com.coop.platformer.session;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.coop.platformer.GameConstants;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

/**
 * Concurrency acceptance for the "Netty threads never touch session state"
 * rule.  Many producer threads hammer the queued API at once; the only thing
 * they may change is the command queue.  After the storm the invariants that
 * would break on an off-thread write must still hold: slot accounting stays
 * within the player limit and every slot is released.
 */
class SessionConcurrencyTest {
    private static final int PRODUCERS = 8;
    private static final int ROUNDS = 40;

    @Test
    void concurrentJoinAttachDetachKeepsSlotAccounting() throws Exception {
        Session session = new Session("race", 31);
        session.start();
        try {
            CountDownLatch go = new CountDownLatch(1);
            List<Thread> threads = new ArrayList<>();
            AtomicInteger accepted = new AtomicInteger();
            AtomicInteger rejected = new AtomicInteger();
            AtomicInteger overflow = new AtomicInteger();

            for (int p = 0; p < PRODUCERS; p++) {
                int producer = p;
                Thread thread = new Thread(() -> {
                    try {
                        go.await();
                    } catch (InterruptedException e) {
                        return;
                    }
                    for (int round = 0; round < ROUNDS; round++) {
                        String name = "p" + producer + "r" + round;
                        JoinOutcome outcome = session.join(name, 5000);
                        if (outcome.accepted()) {
                            accepted.incrementAndGet();
                            assertTrue(session.attach(outcome.token(), new NullSink(), 5000),
                                    "reservation must still be attachable");
                        } else {
                            rejected.incrementAndGet();
                        }
                        // playerCount and reservedCount are two separate
                        // volatiles: reading them one by one can straddle an
                        // attach (reserved-- then players++) and a concurrent
                        // join (reserved++), producing a sum one over the cap.
                        // The seqlock snapshot in status() is the coherent view.
                        int slots = session.status().players() + session.status().reserved();
                        if (slots > GameConstants.MAX_PLAYERS) {
                            overflow.incrementAndGet();
                        }
                        session.submitInput(outcome.playerId(), round + 1, 1, 0, 0);
                        session.submitDetach(outcome.playerId());
                    }
                }, "producer-" + producer);
                thread.setDaemon(true);
                threads.add(thread);
                thread.start();
            }

            go.countDown();
            for (Thread thread : threads) {
                thread.join(30_000);
                assertTrue(!thread.isAlive(), "producer thread did not finish");
            }

            assertEquals(0, overflow.get(), "slot accounting went over MAX_PLAYERS");

            long deadline = System.currentTimeMillis() + 10_000;
            while (System.currentTimeMillis() < deadline
                    && (session.playerCount() != 0 || session.reservedCount() != 0)) {
                Thread.sleep(20);
            }
            assertEquals(0, session.playerCount(), "players left behind");
            assertEquals(0, session.reservedCount(), "reservations leaked");
            assertEquals(Session.State.STOPPED, session.state(), "empty world must stop");
            assertTrue(accepted.get() > 0, "no join was accepted, the test proved nothing");
        } finally {
            session.stop("concurrency test done");
            session.awaitStop(3000);
        }
    }

    @Test
    void inputStormDoesNotDisturbAnAttachedPlayer() throws Exception {
        Session session = new Session("storm", 44);
        session.start();
        try {
            JoinOutcome outcome = session.join("alice", 2000);
            assertTrue(outcome.accepted(), outcome.message());
            assertTrue(session.attach(outcome.token(), new NullSink(), 2000));

            long before = session.tick();
            List<Thread> threads = new ArrayList<>();
            for (int i = 0; i < PRODUCERS; i++) {
                int producer = i;
                Thread thread = new Thread(() -> {
                    ThreadLocalRandom random = ThreadLocalRandom.current();
                    for (int n = 0; n < 2000; n++) {
                        session.submitInput(outcome.playerId(), n + 1 + producer * 10_000,
                                random.nextInt(-1, 2), 0, 0);
                    }
                });
                thread.setDaemon(true);
                threads.add(thread);
                thread.start();
            }
            for (Thread thread : threads) {
                thread.join(10_000);
            }
            long deadline = System.currentTimeMillis() + 3000;
            while (System.currentTimeMillis() < deadline && session.tick() <= before) {
                Thread.sleep(10);
            }
            assertTrue(session.tick() > before, "tick loop stalled under input load");
            assertEquals(1, session.playerCount());
        } finally {
            session.stop("input storm done");
            session.awaitStop(3000);
        }
    }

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
}
