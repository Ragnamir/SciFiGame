package com.coop.platformer.session;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.coop.platformer.GameConstants;
import com.coop.platformer.proto.GameProto;
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;

/** Lifecycle of one session without any socket. */
class SessionTest {
    private final List<Session> sessions = new CopyOnWriteArrayList<>();

    @AfterEach
    void tearDown() {
        for (Session session : sessions) {
            session.stop("test finished");
            session.awaitStop(2000);
        }
    }

    @Test
    void fourPlayersJoinAndLeaveWithoutRestart() throws Exception {
        Session session = start("lifecycle", 11);
        RecordingSink[] sinks = new RecordingSink[GameConstants.MAX_PLAYERS];
        int[] playerIds = new int[GameConstants.MAX_PLAYERS];
        for (int i = 0; i < GameConstants.MAX_PLAYERS; i++) {
            JoinOutcome outcome = session.join("p" + i, 2000);
            assertTrue(outcome.accepted(), outcome.message());
            playerIds[i] = outcome.playerId();
            sinks[i] = new RecordingSink();
            assertTrue(session.attach(outcome.token(), sinks[i], 2000));
        }
        assertEquals(GameConstants.MAX_PLAYERS, session.playerCount());
        assertEquals(Session.State.RUNNING, session.state());

        long startTick = session.tick();
        waitFor(() -> session.tick() > startTick + 5, 3000);
        for (RecordingSink sink : sinks) {
            assertTrue(sink.hasWelcome(), "every client must receive a welcome");
            assertTrue(sink.snapshotCount() > 0, "every client must receive a snapshot");
        }

        for (int playerId : playerIds) {
            session.submitDetach(playerId);
        }
        waitFor(() -> session.state() == Session.State.STOPPED, 3000);
        assertEquals(Session.State.STOPPED, session.state());
        assertEquals(0, session.playerCount());
    }

    @Test
    void lateJoinGetsSeedConfigAndConsistentSnapshot() throws Exception {
        Session session = start("late", 99);
        JoinOutcome first = session.join("first", 2000);
        assertTrue(first.accepted());
        assertTrue(session.attach(first.token(), new RecordingSink(), 2000));
        long startTick = session.tick();
        waitFor(() -> session.tick() > startTick + 10, 3000);

        JoinOutcome late = session.join("late", 2000);
        assertTrue(late.accepted(), late.message());
        assertEquals(99, late.seed());
        assertEquals(com.coop.platformer.sim.ConfigFactory.build(
                com.coop.platformer.sim.ConfigFactory.seedFor(99, late.playerId(), "late")),
                late.config());

        RecordingSink sink = new RecordingSink();
        assertTrue(session.attach(late.token(), sink, 2000));
        waitFor(sink::hasWelcome, 3000);
        assertEquals(99, sink.welcome().getWorld().getSeed());
        assertEquals(session.world().layoutHash(), sink.welcome().getWorld().getLayoutHash());
        assertEquals(session.world().platforms().length, sink.welcome().getWorld().getPlatformsCount());
        waitFor(() -> sink.snapshotCount() > 0, 3000);
        assertEquals(2, sink.lastSnapshot().getEntitiesCount());
    }

    @Test
    void duplicateNameIsRejected() throws Exception {
        Session session = start("names", 5);
        assertTrue(session.join("dup", 2000).accepted());
        JoinOutcome second = session.join("DUP", 2000);
        assertFalse(second.accepted());
        assertEquals(GameProto.ErrorCode.NAME_TAKEN, second.error());
    }

    @Test
    void fullSessionIsRejected() throws Exception {
        Session session = start("full", 5);
        for (int i = 0; i < GameConstants.MAX_PLAYERS; i++) {
            JoinOutcome outcome = session.join("p" + i, 2000);
            assertTrue(outcome.accepted());
            assertTrue(session.attach(outcome.token(), new RecordingSink(), 2000));
        }
        JoinOutcome overflow = session.join("extra", 2000);
        assertFalse(overflow.accepted());
        assertEquals(GameProto.ErrorCode.SESSION_FULL, overflow.error());
    }

    @Test
    void unknownTokenCannotAttach() throws Exception {
        Session session = start("tokens", 5);
        assertFalse(session.attach("not-a-token", new RecordingSink(), 300));
    }

    @Test
    void stoppedSessionRejectsJoins() throws Exception {
        Session session = start("closed", 5);
        session.stop("test");
        assertTrue(session.awaitStop(2000));
        JoinOutcome outcome = session.join("late", 500);
        assertFalse(outcome.accepted());
        assertNotEquals(GameProto.ErrorCode.ERROR_NONE, outcome.error());
    }

    @Test
    void tickAdvancesAtConfiguredRate() throws Exception {
        Session session = start("rate", 5);
        JoinOutcome outcome = session.join("solo", 2000);
        assertTrue(session.attach(outcome.token(), new RecordingSink(), 2000));
        Thread.sleep(100);
        long before = session.tick();
        Thread.sleep(1000);
        long ticks = session.tick() - before;
        assertTrue(Math.abs(ticks - GameConstants.TICK_HZ) <= 4, "ticks in one second: " + ticks);
    }

    private Session start(String id, int seed) {
        Session session = new Session(id, seed);
        sessions.add(session);
        session.start();
        return session;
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
    }
}
