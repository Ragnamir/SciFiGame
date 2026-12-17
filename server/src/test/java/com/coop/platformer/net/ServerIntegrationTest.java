package com.coop.platformer.net;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.coop.platformer.GameConstants;
import com.coop.platformer.client.HeadlessClient;
import com.coop.platformer.proto.GameProto;
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

/**
 * End-to-end contract over real sockets: HTTP creates and joins a session, the
 * WebSocket carries welcome, snapshots, deltas, events and time sync.
 */
class ServerIntegrationTest {
    private GameServer server;
    private String httpBase;
    private final List<HeadlessClient> clients = new ArrayList<>();

    @BeforeEach
    void startServer() throws Exception {
        server = new GameServer(0, "ws://localhost:{port}");
        server.start();
        httpBase = "http://localhost:" + server.port();
    }

    @AfterEach
    void stopServer() {
        for (HeadlessClient client : clients) {
            client.close();
        }
        server.stop();
    }

    @Test
    void createJoinAndPlay() throws Exception {
        HeadlessClient.createSession(httpBase, "e2e", 1234);

        HeadlessClient first = track(new HeadlessClient(httpBase).connect("e2e", "alice"));
        GameProto.Welcome welcome = first.welcome();
        assertEquals(1, welcome.getPlayerId());
        assertEquals(1234, welcome.getWorld().getSeed());
        assertEquals(GameConstants.TICK_HZ, welcome.getTimeSync().getTickHz());
        assertEquals(GameProto.EntityKind.KIND_PLAYER,
                first.firstSnapshot().getEntities(0).getKind());

        HeadlessClient second = track(new HeadlessClient(httpBase).connect("e2e", "bob"));
        assertEquals(2, second.playerId());
        assertEquals(1234, second.joinInfo().getSeed());
        assertEquals(1234, second.welcome().getWorld().getSeed());

        long deadline = System.currentTimeMillis() + 5000;
        int startX = -1;
        while (System.currentTimeMillis() < deadline && startX < 0) {
            second.sendInput(1, 0);
            for (GameProto.SnapshotUpdate update : second.updates()) {
                for (GameProto.EntityState entity : update.getEntitiesList()) {
                    if (entity.getPlayerId() == 2) {
                        startX = entity.getPos().getX();
                    }
                }
            }
            Thread.sleep(20);
        }
        assertTrue(startX >= 0, "moving player must appear in deltas");

        int movedX = startX;
        deadline = System.currentTimeMillis() + 5000;
        while (System.currentTimeMillis() < deadline && movedX <= startX) {
            second.sendInput(1, 0);
            for (GameProto.SnapshotUpdate update : second.updates()) {
                for (GameProto.EntityState entity : update.getEntitiesList()) {
                    if (entity.getPlayerId() == 2) {
                        movedX = Math.max(movedX, entity.getPos().getX());
                    }
                }
            }
            Thread.sleep(20);
        }
        assertTrue(movedX > startX, "position must change after moving right");

        second.sendTimeSync(System.currentTimeMillis());
        deadline = System.currentTimeMillis() + 3000;
        while (System.currentTimeMillis() < deadline && second.timeSyncs().isEmpty()) {
            Thread.sleep(10);
        }
        assertFalse(second.timeSyncs().isEmpty(), "server must answer time sync");
        assertTrue(second.timeSyncs().get(0).getServerTimeMs() > 0);
    }

    @Test
    void joinEventsReachExistingPlayers() throws Exception {
        HeadlessClient.createSession(httpBase, "events", 7);
        HeadlessClient first = track(new HeadlessClient(httpBase).connect("events", "alice"));
        assertTrue(first.welcome().getPlayerId() > 0);

        track(new HeadlessClient(httpBase).connect("events", "bob"));
        long deadline = System.currentTimeMillis() + 3000;
        boolean sawJoin = false;
        while (System.currentTimeMillis() < deadline && !sawJoin) {
            for (GameProto.EventBatch batch : first.events()) {
                for (GameProto.GameEvent event : batch.getEventsList()) {
                    if (event.getKind() == GameConstants.EVENT_PLAYER_JOINED) {
                        sawJoin = true;
                    }
                }
            }
            Thread.sleep(10);
        }
        assertTrue(sawJoin, "existing client must be told about the new player");
    }

    @Test
    void inputSentBeforeAttachIsNotLost() throws Exception {
        HeadlessClient.createSession(httpBase, "early", 42);
        HeadlessClient early = track(new HeadlessClient(httpBase).connectWithoutWaiting("early", "eve"));
        early.sendInput(1, 0);
        early.sendInput(1, 0);
        assertTrue(early.welcome().getPlayerId() > 0);
        assertTrue(early.firstSnapshot().getEntitiesCount() > 0);

        // Two inputs were queued inside the attach window; both must be applied.
        long deadline = System.currentTimeMillis() + 3000;
        int lastSeq = 0;
        while (System.currentTimeMillis() < deadline && lastSeq < 2) {
            for (GameProto.SnapshotUpdate update : early.updates()) {
                for (GameProto.EntityState entity : update.getEntitiesList()) {
                    if (entity.getPlayerId() == early.playerId()) {
                        lastSeq = Math.max(lastSeq, entity.getLastInputSeq());
                    }
                }
            }
            Thread.sleep(10);
        }
        assertEquals(2, lastSeq, "input sent during the attach window must reach the tick");
    }

    @Test
    void fourClientsJoinAndLeaveWithoutRestartingTheWorld() throws Exception {
        HeadlessClient.createSession(httpBase, "roster", 99);
        List<HeadlessClient> players = new ArrayList<>();
        for (int i = 0; i < GameConstants.MAX_PLAYERS; i++) {
            players.add(track(new HeadlessClient(httpBase).connect("roster", "p" + i)));
        }
        for (int i = 0; i < players.size(); i++) {
            assertEquals(i + 1, players.get(i).playerId());
        }
        long tickBefore = tickOf("roster");

        players.get(1).leave();
        long deadline = System.currentTimeMillis() + 3000;
        while (System.currentTimeMillis() < deadline && statusOf("roster").getPlayers() > 3) {
            Thread.sleep(10);
        }
        GameProto.SessionStatus afterLeave = statusOf("roster");
        assertEquals("RUNNING", afterLeave.getState(), "world keeps running");
        assertEquals(3, afterLeave.getPlayers());
        assertTrue(afterLeave.getTick() > tickBefore, "tick advanced across the leave");

        HeadlessClient replacement = track(new HeadlessClient(httpBase).connect("roster", "p1"));
        assertEquals(5, replacement.playerId(), "player ids are never reused");
        deadline = System.currentTimeMillis() + 3000;
        while (System.currentTimeMillis() < deadline && statusOf("roster").getPlayers() < 4) {
            Thread.sleep(10);
        }
        assertEquals(4, statusOf("roster").getPlayers());

        for (HeadlessClient player : players) {
            player.leave();
        }
        replacement.leave();
        deadline = System.currentTimeMillis() + 3000;
        while (System.currentTimeMillis() < deadline
                && !"STOPPED".equals(statusOf("roster").getState())) {
            Thread.sleep(10);
        }
        assertEquals("STOPPED", statusOf("roster").getState());

        IllegalStateException closed = assertThrows(IllegalStateException.class,
                () -> new HeadlessClient(httpBase).connect("roster", "late"));
        assertTrue(closed.getMessage().contains("SESSION_CLOSED"), closed.getMessage());
    }

    @Test
    void lastPlayerLeavingStopsTheWorld() throws Exception {
        HeadlessClient.createSession(httpBase, "solo", 3);
        HeadlessClient only = track(new HeadlessClient(httpBase).connect("solo", "alice"));
        only.leave();
        long deadline = System.currentTimeMillis() + 3000;
        while (System.currentTimeMillis() < deadline && only.closedReason() == null) {
            Thread.sleep(10);
        }
        assertTrue(only.closedReason() != null && !only.closedReason().isBlank(), "client must see a close frame");

        byte[] status = HeadlessClient.get(httpBase + "/api/sessions/solo");
        assertEquals("STOPPED", GameProto.SessionStatus.parseFrom(status).getState());
    }

    @Test
    void rejectedJoinsSurfaceAsHttpErrors() throws Exception {
        HeadlessClient.createSession(httpBase, "limits", 1);
        HeadlessClient first = track(new HeadlessClient(httpBase).connect("limits", "dup"));
        assertTrue(first.playerId() > 0);

        IllegalStateException duplicate = assertThrows(IllegalStateException.class,
                () -> new HeadlessClient(httpBase).connect("limits", "dup"));
        assertTrue(duplicate.getMessage().contains("NAME_TAKEN"), duplicate.getMessage());

        IllegalStateException missing = assertThrows(IllegalStateException.class,
                () -> new HeadlessClient(httpBase).connect("does-not-exist", "bob"));
        assertTrue(missing.getMessage().contains("SESSION_NOT_FOUND"), missing.getMessage());

        IllegalStateException duplicateSession = assertThrows(IllegalStateException.class,
                () -> HeadlessClient.createSession(httpBase, "limits", 1));
        assertTrue(duplicateSession.getMessage().contains("409"), duplicateSession.getMessage());
    }

    @Test
    void badTokenCannotAttach() throws Exception {
        HeadlessClient.createSession(httpBase, "tokens", 1);
        assertThrows(Exception.class,
                () -> new HeadlessClient(httpBase).connectWithToken("tokens", "deadbeef"));
    }

    @Test
    void statusReportsTickAndProtocol() throws Exception {
        HeadlessClient.createSession(httpBase, "status", 55);
        track(new HeadlessClient(httpBase).connect("status", "alice"));
        Thread.sleep(300);
        GameProto.SessionStatus status = GameProto.SessionStatus.parseFrom(
                HeadlessClient.get(httpBase + "/api/sessions/status"));
        assertEquals("status", status.getSessionId());
        assertEquals(GameConstants.PROTOCOL_VERSION, status.getProtocolVersion());
        assertEquals(GameConstants.MAX_PLAYERS, status.getMaxPlayers());
        assertEquals(1, status.getPlayers());
        assertEquals(55, status.getSeed());
        assertTrue(status.getTick() > 0);
        assertNotEquals(0, status.getP99TickNanos());
    }

    @Test
    void assetManifestEndpointServesTheBakedJson() throws Exception {
        byte[] body = HeadlessClient.get(httpBase + "/api/assets/manifest");
        String json = new String(body, java.nio.charset.StandardCharsets.UTF_8);
        assertTrue(json.contains("\"ok\"") || json.contains("\"assets\""),
                "manifest should be a JSON object with resolution, got: "
                        + json.substring(0, Math.min(120, json.length())));
        assertTrue(json.contains("enemies/rebels"),
                "manifest should name required enemy assets");
    }

    @Test
    void wavesReachTheWireAsEnemies() throws Exception {
        // A short wave list so the test does not wait minutes: two hosts who
        // enter early and live long enough to be observed on the wire.
        com.coop.platformer.sim.WaveSpawn[] waves = new com.coop.platformer.sim.WaveSpawn[]{
                new com.coop.platformer.sim.WaveSpawn(15, raceId("rebels"), roleId("melee"), 0, 0),
                new com.coop.platformer.sim.WaveSpawn(30, raceId("hive"), roleId("runner"), 0, 0),
        };
        server.registry().setWaves(waves);
        HeadlessClient.createSession(httpBase, "wave", 88);
        HeadlessClient client = track(new HeadlessClient(httpBase).connect("wave", "alice"));

        // The player must be alive and a target so the spawner can place hosts
        // near it; then keep reading frames until an enemy entity arrives.
        client.sendInput(0, 0);
        long deadline = System.currentTimeMillis() + 7000;
        boolean sawEnemy = false;
        GameProto.EntityState enemy = null;
        while (System.currentTimeMillis() < deadline && !sawEnemy) {
            client.sendInput(0, 0);
            for (GameProto.SnapshotUpdate update : client.updates()) {
                for (GameProto.EntityState entity : update.getEntitiesList()) {
                    if (entity.getKind() == GameProto.EntityKind.KIND_ENEMY) {
                        sawEnemy = true;
                        enemy = entity;
                        break;
                    }
                }
                if (sawEnemy) {
                    break;
                }
            }
            if (!sawEnemy) {
                for (GameProto.EntityState entity : client.firstSnapshot().getEntitiesList()) {
                    if (entity.getKind() == GameProto.EntityKind.KIND_ENEMY) {
                        sawEnemy = true;
                        enemy = entity;
                        break;
                    }
                }
            }
            Thread.sleep(20);
        }
        assertTrue(sawEnemy, "a configured wave unit must appear on the wire as an enemy");
        assertTrue(!enemy.getRaceId().isEmpty() && !enemy.getRoleId().isEmpty(),
                "an enemy on the wire must carry its race and role ids");
        assertTrue(enemy.hasPos(), "an enemy on the wire must carry a position");
    }

    private static int raceId(String id) {
        for (int i = 0; i < GameConstants.RACES.length; i++) {
            if (GameConstants.RACES[i].equals(id)) {
                return i;
            }
        }
        throw new IllegalArgumentException("unknown race " + id);
    }

    private static int roleId(String id) {
        for (int i = 0; i < GameConstants.ROLES.length; i++) {
            if (GameConstants.ROLES[i].equals(id)) {
                return i;
            }
        }
        throw new IllegalArgumentException("unknown role " + id);
    }

    private GameProto.SessionStatus statusOf(String sessionId) throws Exception {
        return GameProto.SessionStatus.parseFrom(
                HeadlessClient.get(httpBase + "/api/sessions/" + sessionId));
    }

    private long tickOf(String sessionId) throws Exception {
        return statusOf(sessionId).getTick();
    }

    private HeadlessClient track(HeadlessClient client) {
        clients.add(client);
        return client;
    }
}
