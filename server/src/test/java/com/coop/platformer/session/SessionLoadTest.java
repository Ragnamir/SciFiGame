package com.coop.platformer.session;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.coop.platformer.GameConstants;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.atomic.AtomicBoolean;
import org.junit.jupiter.api.Test;

/**
 * Baseline load scenario: four clients sending input at the tick rate.  The
 * acceptance criterion is that the server holds the 30 Hz period, so the
 * assertion is on measured tick rate and the p99 tick duration, not on a
 * wall-clock stopwatch around the whole run.
 */
class SessionLoadTest {
    @Test
    void fourClientsHoldTheTickBudget() throws Exception {
        Session session = new Session("load", 2024);
        session.start();
        try {
            List<RecordingSink> sinks = new ArrayList<>();
            List<Integer> playerIds = new ArrayList<>();
            for (int i = 0; i < GameConstants.MAX_PLAYERS; i++) {
                JoinOutcome outcome = session.join("bot" + i, 2000);
                assertTrue(outcome.accepted(), outcome.message());
                RecordingSink sink = new RecordingSink();
                assertTrue(session.attach(outcome.token(), sink, 2000));
                sinks.add(sink);
                playerIds.add(outcome.playerId());
            }

            AtomicBoolean running = new AtomicBoolean(true);
            List<Thread> drivers = new ArrayList<>();
            for (int playerId : playerIds) {
                Thread driver = new Thread(() -> {
                    int seq = 0;
                    long next = System.nanoTime();
                    while (running.get()) {
                        session.submitInput(playerId, ++seq, (seq % 3) - 1, 0, 0);
                        next += GameConstants.TICK_NANOS;
                        long sleep = next - System.nanoTime();
                        if (sleep > 0) {
                            try {
                                Thread.sleep(sleep / 1_000_000L, (int) (sleep % 1_000_000L));
                            } catch (InterruptedException e) {
                                Thread.currentThread().interrupt();
                                return;
                            }
                        }
                    }
                }, "driver-" + playerId);
                driver.setDaemon(true);
                drivers.add(driver);
                driver.start();
            }

            Thread.sleep(200);
            long before = session.tick();
            Thread.sleep(2000);
            long ticks = session.tick() - before;
            running.set(false);
            for (Thread driver : drivers) {
                driver.join(1000);
            }

            long expected = GameConstants.TICK_HZ * 2L;
            assertTrue(Math.abs(ticks - expected) <= 8, "ticks in two seconds: " + ticks);
            assertTrue(session.metrics().p99DurationNanos() < GameConstants.TICK_NANOS,
                    "p99 tick duration " + session.metrics().p99DurationNanos() + "ns");
            assertEquals(0, session.metrics().lateTicks(),
                    "late ticks: " + session.metrics().lateTicks());
            for (RecordingSink sink : sinks) {
                assertTrue(sink.snapshotCount() > 0);
            }
        } finally {
            session.stop("load test done");
            session.awaitStop(3000);
        }
    }
}
