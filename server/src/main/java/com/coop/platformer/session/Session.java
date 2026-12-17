package com.coop.platformer.session;

import com.coop.platformer.GameConstants;
import com.coop.platformer.proto.GameProto;
import com.coop.platformer.sim.CharacterConfig;
import com.coop.platformer.sim.ConfigFactory;
import com.coop.platformer.sim.PlayerState;
import com.coop.platformer.sim.Simulation;
import com.coop.platformer.sim.SplitMix64;
import com.coop.platformer.sim.World;
import com.coop.platformer.wire.ByteSink;
import com.coop.platformer.wire.FrameEncoder;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.locks.LockSupport;

/**
 * One authoritative game session.
 *
 * <p>Threading contract: every mutable field is touched only by the session
 * thread.  Netty threads interact exclusively by publishing a {@link Command}
 * and waiting on that command's future, or by reading the volatile getters.
 *
 * <p>The loop parks until the next tick boundary, so the rate follows
 * {@link GameConstants#TICK_HZ} without drift: the deadline advances by exactly
 * one period and only resets when the thread falls more than four periods
 * behind (a stalled host), which keeps catch-up from snowballing.
 */
public final class Session implements Runnable {
    public enum State { CREATED, RUNNING, STOPPED }

    private final String id;
    private final int seed;
    private final World world;
    private final Simulation simulation;
    private final CommandQueue commands = new CommandQueue();
    private final TickMetrics metrics = new TickMetrics();
    private final SessionStatus status = new SessionStatus();
    private final ByteSink frameBuffer = new ByteSink(8192);
    private final SplitMix64 tokenRng;
    private final long createdAtMs = System.currentTimeMillis();

    private final PlayerLink[] links = new PlayerLink[GameConstants.MAX_PLAYERS];

    private final int[] eventKind = new int[GameConstants.EVENT_RING_CAPACITY];
    private final long[] eventTick = new long[GameConstants.EVENT_RING_CAPACITY];
    private final int[] eventEntity = new int[GameConstants.EVENT_RING_CAPACITY];
    private final int[] eventOther = new int[GameConstants.EVENT_RING_CAPACITY];
    private final int[] eventX = new int[GameConstants.EVENT_RING_CAPACITY];
    private final int[] eventY = new int[GameConstants.EVENT_RING_CAPACITY];
    private int eventCount;

    private volatile State state = State.CREATED;
    private volatile long tick;
    private volatile int playerCount;
    private volatile int reservedCount;
    private volatile String stopReason = "";
    private volatile long stoppedAtMs;
    private volatile Thread owner;

    private Thread thread;
    private int nextPlayerId = 1;

    public Session(String id, int seed) {
        this(id, seed, null);
    }

    /** Session with a pre-parsed test-wave queue (loaded off the tick path). */
    public Session(String id, int seed, com.coop.platformer.sim.WaveSpawn[] waves) {
        this.id = id;
        this.seed = seed;
        this.world = World.generate(seed);
        this.simulation = new Simulation(world);
        this.tokenRng = new SplitMix64(SplitMix64.mix(seed, 0x70CE_0001L + id.hashCode()));
        if (waves != null && waves.length > 0) {
            simulation.setWaves(waves, seed);
        }
    }

    public String id() {
        return id;
    }

    public int seed() {
        return seed;
    }

    public World world() {
        return world;
    }

    public State state() {
        return state;
    }

    public long tick() {
        return tick;
    }

    public int playerCount() {
        return playerCount;
    }

    public int reservedCount() {
        return reservedCount;
    }

    public String stopReason() {
        return stopReason;
    }

    public TickMetrics metrics() {
        return metrics;
    }

    /** Coherent status copy for off-thread readers such as the HTTP endpoint. */
    public SessionStatus.Snapshot status() {
        return status.read();
    }

    public long createdAtMs() {
        return createdAtMs;
    }

    public boolean isOwnerThread() {
        return Thread.currentThread() == owner;
    }

    /** Tick thread, for diagnostics and allocation profiling; null before start. */
    Thread ownerThread() {
        return owner;
    }

    public synchronized void start() {
        if (thread != null) {
            return;
        }
        thread = new Thread(this, "session-" + id);
        thread.setDaemon(true);
        thread.start();
    }

    /** Requests a graceful stop; the loop finishes the current tick first. */
    public void stop(String reason) {
        if (state == State.STOPPED) {
            return;
        }
        Command command = commands.claimOrSpin(1_000_000L);
        if (command == null) {
            return;
        }
        command.type = Command.STOP;
        command.name = reason;
        if (!commands.publish(command)) {
            commands.release(command);
        }
    }

    public boolean awaitStop(long timeoutMs) {
        Thread t = thread;
        if (t == null) {
            return true;
        }
        try {
            t.join(timeoutMs);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
        return !t.isAlive();
    }

    /** Reserves a slot and blocks until the session thread answers. */
    public JoinOutcome join(String name, long timeoutMs) {
        try {
            return requestJoin(name).get(timeoutMs, TimeUnit.MILLISECONDS);
        } catch (Exception e) {
            return JoinOutcome.rejected(GameProto.ErrorCode.INTERNAL, "join timed out");
        }
    }

    /** Reserves a slot; the future completes on the session thread. */
    public CompletableFuture<JoinOutcome> requestJoin(String name) {
        if (state == State.STOPPED) {
            return CompletableFuture.completedFuture(
                    JoinOutcome.rejected(GameProto.ErrorCode.SESSION_CLOSED, "session closed"));
        }
        Command command = commands.claimOrSpin(1_000_000L);
        if (command == null) {
            return CompletableFuture.completedFuture(
                    JoinOutcome.rejected(GameProto.ErrorCode.RATE_LIMITED, "server busy"));
        }
        command.type = Command.JOIN;
        command.name = name;
        command.joinResult = new CompletableFuture<>();
        CompletableFuture<JoinOutcome> result = command.joinResult;
        if (!commands.publish(command)) {
            commands.release(command);
            return CompletableFuture.completedFuture(
                    JoinOutcome.rejected(GameProto.ErrorCode.RATE_LIMITED, "server busy"));
        }
        return result;
    }

    /**
     * Validates a join token without consuming it.  Runs on the session thread,
     * so it is ordered with attach and cannot observe a half-updated link.
     */
    public CompletableFuture<Boolean> requestCheckToken(String token) {
        if (state == State.STOPPED) {
            return CompletableFuture.completedFuture(false);
        }
        Command command = commands.claimOrSpin(1_000_000L);
        if (command == null) {
            return CompletableFuture.completedFuture(false);
        }
        command.type = Command.CHECK_TOKEN;
        command.token = token;
        command.checkResult = new CompletableFuture<>();
        CompletableFuture<Boolean> result = command.checkResult;
        if (!commands.publish(command)) {
            commands.release(command);
            return CompletableFuture.completedFuture(false);
        }
        return result;
    }

    /** Attaches a transport to a reserved slot; false when the token is stale. */
    public boolean attach(String token, ConnectionSink sink, long timeoutMs) {
        try {
            return requestAttach(token, sink).get(timeoutMs, TimeUnit.MILLISECONDS) > 0;
        } catch (Exception e) {
            return false;
        }
    }

    /**
     * Binds a transport to a reservation.  The future yields the player id, or
     * -1 when the token is unknown or already attached.
     */
    public CompletableFuture<Integer> requestAttach(String token, ConnectionSink sink) {
        Command command = commands.claimOrSpin(1_000_000L);
        if (command == null) {
            return CompletableFuture.completedFuture(-1);
        }
        command.type = Command.ATTACH;
        command.token = token;
        command.sink = sink;
        command.attachResult = new CompletableFuture<>();
        CompletableFuture<Integer> result = command.attachResult;
        if (!commands.publish(command)) {
            commands.release(command);
            return CompletableFuture.completedFuture(-1);
        }
        return result;
    }

    /** Legacy convenience overload for tests and headless bots without a mouse. */
    public void submitInput(int playerId, int seq, int moveX, int moveY, int buttons) {
        submitInput(playerId, seq, moveX, moveY, moveX != 0 ? moveX : 1, 0, buttons);
    }

    public void submitInput(int playerId, int seq, int moveX, int moveY,
                        int aimX, int aimY, int buttons) {
        Command command = commands.claim();
        if (command == null) {
            return;
        }
        command.type = Command.INPUT;
        command.playerId = playerId;
        command.seq = seq;
        command.moveX = moveX;
        command.moveY = moveY;
        command.aimX = aimX;
        command.aimY = aimY;
        command.buttons = buttons;
        if (!commands.publish(command)) {
            commands.release(command);
        }
    }

    public void submitTimeSync(int playerId, long clientTimeMs) {
        Command command = commands.claim();
        if (command == null) {
            return;
        }
        command.type = Command.TIME_SYNC;
        command.playerId = playerId;
        command.clientTimeMs = clientTimeMs;
        if (!commands.publish(command)) {
            commands.release(command);
        }
    }

    /** Cancels a reservation by token, for a socket that died before attaching. */
    public void submitDetachToken(String token) {
        Command command = commands.claimOrSpin(1_000_000L);
        if (command == null) {
            return;
        }
        command.type = Command.DETACH_TOKEN;
        command.token = token;
        if (!commands.publish(command)) {
            commands.release(command);
        }
    }

    public void submitDetach(int playerId) {
        Command command = commands.claimOrSpin(1_000_000L);
        if (command == null) {
            return;
        }
        command.type = Command.DETACH;
        command.playerId = playerId;
        if (!commands.publish(command)) {
            commands.release(command);
        }
    }

    @Override
    public void run() {
        owner = Thread.currentThread();
        long nextTick = System.nanoTime();
        try {
            while (state != State.STOPPED) {
                if (state == State.CREATED) {
                    if (drainCommands() == 0) {
                        LockSupport.parkNanos(1_000_000L);
                        continue;
                    }
                    nextTick = System.nanoTime();
                    continue;
                }
                long now = System.nanoTime();
                if (now < nextTick) {
                    LockSupport.parkNanos(nextTick - now);
                    continue;
                }
                long startedAt = System.nanoTime();
                drainCommands();
                if (state == State.STOPPED) {
                    break;
                }
                step();
                long finishedAt = System.nanoTime();
                metrics.record(finishedAt - startedAt, startedAt - nextTick);
                nextTick += GameConstants.TICK_NANOS;
                if (finishedAt - nextTick > 4 * GameConstants.TICK_NANOS) {
                    nextTick = finishedAt;
                }
            }
        } finally {
            failPendingCommands();
            closeAll();
            publishStatus();
            owner = null;
        }
    }

    /**
     * Completes whatever was queued after the loop decided to stop.  Without
     * this a join or token check published in the same instant as the stop
     * would wait forever, because the thread that owed it an answer is gone.
     */
    private void failPendingCommands() {
        Command command;
        while ((command = commands.poll()) != null) {
            switch (command.type) {
                case Command.JOIN -> {
                    if (command.joinResult != null) {
                        command.joinResult.complete(JoinOutcome.rejected(
                                GameProto.ErrorCode.SESSION_CLOSED, "session closed"));
                    }
                }
                case Command.ATTACH -> {
                    if (command.attachResult != null) {
                        command.attachResult.complete(-1);
                    }
                }
                case Command.CHECK_TOKEN -> {
                    if (command.checkResult != null) {
                        command.checkResult.complete(false);
                    }
                }
                default -> {
                }
            }
            commands.release(command);
        }
    }

    private int drainCommands() {
        int handled = 0;
        for (int i = 0; i < GameConstants.MAX_COMMANDS_PER_TICK; i++) {
            Command command = commands.poll();
            if (command == null) {
                break;
            }
            apply(command);
            commands.release(command);
            handled++;
            if (state == State.STOPPED) {
                break;
            }
        }
        return handled;
    }

    private void apply(Command command) {
        switch (command.type) {
            case Command.JOIN -> handleJoin(command);
            case Command.ATTACH -> handleAttach(command);
            case Command.INPUT -> handleInput(command);
            case Command.TIME_SYNC -> handleTimeSync(command);
            case Command.DETACH -> handleDetach(command);
            case Command.DETACH_TOKEN -> handleDetachToken(command);
            case Command.CHECK_TOKEN -> handleCheckToken(command);
            case Command.STOP -> {
                markStopped(command.name == null ? "stopped" : command.name);
            }
            default -> {
            }
        }
    }

    /** Records the stop and when it happened, for the registry's retention window. */
    private void markStopped(String reason) {
        if (state == State.STOPPED) {
            return;
        }
        stopReason = reason;
        stoppedAtMs = System.currentTimeMillis();
        state = State.STOPPED;
    }

    /** Millisecond clock at which the session stopped, or 0 while it has not. */
    public long stoppedAtMs() {
        return stoppedAtMs;
    }

    /** True once a stopped session has outlived the status retention window. */
    public boolean reapable(long nowMs) {
        return state == State.STOPPED
                && stoppedAtMs != 0
                && nowMs - stoppedAtMs > GameConstants.STOPPED_SESSION_RETENTION_MS;
    }

    private void handleCheckToken(Command command) {
        PlayerLink link = linkByToken(command.token);
        command.checkResult.complete(state != State.STOPPED && link != null && !link.attached());
    }

    private void handleJoin(Command command) {
        CompletableFuture<JoinOutcome> result = command.joinResult;
        if (state == State.STOPPED) {
            result.complete(JoinOutcome.rejected(GameProto.ErrorCode.SESSION_CLOSED, "session closed"));
            return;
        }
        String name = command.name == null ? "" : command.name.trim();
        if (name.isEmpty() || name.length() > GameConstants.MAX_NAME_LENGTH) {
            result.complete(JoinOutcome.rejected(GameProto.ErrorCode.BAD_REQUEST, "invalid name"));
            return;
        }
        if (nameTaken(name)) {
            result.complete(JoinOutcome.rejected(GameProto.ErrorCode.NAME_TAKEN, "name already taken"));
            return;
        }
        int slot = freeSlot();
        if (slot < 0) {
            result.complete(JoinOutcome.rejected(GameProto.ErrorCode.SESSION_FULL, "session full"));
            return;
        }
        int playerId = nextPlayerId++;
        CharacterConfig config = ConfigFactory.build(ConfigFactory.seedFor(seed, playerId, name));
        String token = Long.toHexString(tokenRng.nextLong() ^ ((long) playerId << 32));
        links[slot] = new PlayerLink(slot, playerId, name, token, config, simulation.player(slot));
        reservedCount++;
        result.complete(JoinOutcome.ok(playerId, token, config, tick, seed));
    }

    private void handleAttach(Command command) {
        PlayerLink link = linkByToken(command.token);
        if (state == State.STOPPED || link == null || link.attached() || command.sink == null) {
            command.attachResult.complete(-1);
            return;
        }
        link.attach(command.sink);
        reservedCount = Math.max(0, reservedCount - 1);
        PlayerState player = simulation.spawn(link.slot(), link.playerId(), link.config());
        playerCount++;
        command.attachResult.complete(link.playerId());
        if (state == State.CREATED) {
            state = State.RUNNING;
            pushEvent(GameConstants.EVENT_WORLD_STARTED, 0, 0, 0, 0);
        }
        pushEvent(GameConstants.EVENT_PLAYER_JOINED, player.entityId, link.playerId(),
                player.posX, player.posY);
    }

    private void handleInput(Command command) {
        PlayerLink link = linkByPlayerId(command.playerId);
        if (link == null || !link.attached() || command.seq <= link.lastSeq()) {
            return;
        }
        link.noteInput(command.seq);
        simulation.applyInput(link.slot(), command.seq, command.moveX, command.moveY,
                command.aimX, command.aimY, command.buttons);
    }

    private void handleTimeSync(Command command) {
        PlayerLink link = linkByPlayerId(command.playerId);
        if (link != null && link.attached()) {
            link.requestTimeSync(command.clientTimeMs);
        }
    }

    private void handleDetachToken(Command command) {
        PlayerLink link = linkByToken(command.token);
        if (link != null && !link.attached()) {
            removeLink(link.slot(), "connection abandoned");
        }
    }

    private void handleDetach(Command command) {
        PlayerLink link = linkByPlayerId(command.playerId);
        if (link != null) {
            removeLink(link.slot(), "player left");
        }
    }

    private void step() {
        tick++;
        expireReservations();
        simulation.step();
        drainSimulationEvents();
        for (int slot = 0; slot < GameConstants.MAX_PLAYERS; slot++) {
            PlayerLink link = links[slot];
            if (link != null && link.attached()) {
                sendFrame(link);
            }
        }
        flushEvents();
        publishStatus();
    }

    /** Moves simulation-originated shots into the session event ring. */
    private void drainSimulationEvents() {
        int count = simulation.shootEventCount();
        for (int i = 0; i < count; i++) {
            pushEvent(simulation.shootEventKind(i), simulation.shootEventEntity(i),
                    simulation.shootEventOther(i), simulation.shootEventX(i),
                    simulation.shootEventY(i));
        }
        simulation.drainShootEvents();
    }

    private void publishStatus() {
        status.publish(id, state.name(), tick, playerCount, reservedCount, seed,
                metrics.p99DurationNanos(), metrics.maxDurationNanos(),
                metrics.totalTicks(), metrics.lateTicks());
    }

    private void sendFrame(PlayerLink link) {
        ConnectionSink sink = link.sink();
        if (sink == null || !sink.isOpen()) {
            return;
        }
        if (link.welcomePending()) {
            int length = FrameEncoder.encodeWelcome(frameBuffer, link.playerId(), link.config(), world,
                    tick, System.currentTimeMillis(), 0);
            sink.offer(frameBuffer.array(), 0, length);
            link.clearWelcome();
            sendSnapshot(link, sink);
            return;
        }
        if (link.timeSyncPending()) {
            int length = FrameEncoder.encodeTimeSync(frameBuffer, link.pendingClientTimeMs(),
                    System.currentTimeMillis(), tick);
            sink.offer(frameBuffer.array(), 0, length);
            link.clearTimeSync();
        }
        if (tick - link.lastSnapshotTick() >= GameConstants.FULL_SNAPSHOT_INTERVAL_TICKS) {
            sendSnapshot(link, sink);
        } else {
            int length = FrameEncoder.encodeUpdate(frameBuffer, simulation, link, tick);
            sink.offer(frameBuffer.array(), 0, length);
        }
    }

    private void sendSnapshot(PlayerLink link, ConnectionSink sink) {
        int length = FrameEncoder.encodeSnapshot(frameBuffer, simulation, tick, seed);
        sink.offer(frameBuffer.array(), 0, length);
        link.markSnapshot(tick);
        link.resetBaseline(simulation);
    }

    private void flushEvents() {
        if (eventCount == 0) {
            return;
        }
        int length = FrameEncoder.encodeEvents(frameBuffer, eventCount, eventKind, eventTick,
                eventEntity, eventOther, eventX, eventY);
        for (int slot = 0; slot < GameConstants.MAX_PLAYERS; slot++) {
            PlayerLink link = links[slot];
            if (link != null && link.attached() && link.sink() != null) {
                link.sink().offer(frameBuffer.array(), 0, length);
            }
        }
        eventCount = 0;
    }

    private void pushEvent(int kind, int entityId, int otherId, int x, int y) {
        if (eventCount >= GameConstants.EVENT_RING_CAPACITY) {
            return;
        }
        int i = eventCount++;
        eventKind[i] = kind;
        eventTick[i] = tick;
        eventEntity[i] = entityId;
        eventOther[i] = otherId;
        eventX[i] = x;
        eventY[i] = y;
    }

    private void expireReservations() {
        long now = System.nanoTime();
        for (int slot = 0; slot < GameConstants.MAX_PLAYERS; slot++) {
            PlayerLink link = links[slot];
            if (link != null && link.expired(now)) {
                links[slot] = null;
                reservedCount = Math.max(0, reservedCount - 1);
            }
        }
    }

    private void removeLink(int slot, String reason) {
        PlayerLink link = links[slot];
        if (link == null) {
            return;
        }
        links[slot] = null;
        if (link.attached()) {
            PlayerState player = simulation.player(slot);
            pushEvent(GameConstants.EVENT_PLAYER_LEFT, player.entityId, link.playerId(),
                    player.posX, player.posY);
            simulation.despawn(slot);
            playerCount--;
        } else {
            reservedCount = Math.max(0, reservedCount - 1);
        }
        if (playerCount == 0 && reservedCount == 0) {
            // The world stops with the last player and is not recycled.  The
            // departing client is told why, since closeAll() no longer sees it.
            stopReason = "session empty";
            pushEvent(GameConstants.EVENT_WORLD_STOPPED, 0, 0, 0, 0);
            markStopped("session empty");
            publishStatus();
            ConnectionSink sink = link.sink();
            if (sink != null && sink.isOpen()) {
                int length = FrameEncoder.encodeClosed(frameBuffer, stopReason, tick);
                sink.offer(frameBuffer.array(), 0, length);
                sink.close(1000, stopReason);
            }
        }
    }

    private void closeAll() {
        for (int slot = 0; slot < GameConstants.MAX_PLAYERS; slot++) {
            PlayerLink link = links[slot];
            if (link == null) {
                continue;
            }
            links[slot] = null;
            ConnectionSink sink = link.sink();
            if (sink != null && sink.isOpen()) {
                int length = FrameEncoder.encodeClosed(frameBuffer, stopReason, tick);
                sink.offer(frameBuffer.array(), 0, length);
            }
            if (link.attached()) {
                simulation.despawn(slot);
            }
        }
        playerCount = 0;
        reservedCount = 0;
    }

    private PlayerLink linkByToken(String token) {
        if (token == null) {
            return null;
        }
        for (PlayerLink link : links) {
            if (link != null && link.token().equals(token)) {
                return link;
            }
        }
        return null;
    }

    private PlayerLink linkByPlayerId(int playerId) {
        for (PlayerLink link : links) {
            if (link != null && link.playerId() == playerId) {
                return link;
            }
        }
        return null;
    }

    private boolean nameTaken(String name) {
        for (PlayerLink link : links) {
            if (link != null && link.name().equalsIgnoreCase(name)) {
                return true;
            }
        }
        return false;
    }

    private int freeSlot() {
        for (int slot = 0; slot < GameConstants.MAX_PLAYERS; slot++) {
            if (links[slot] == null) {
                return slot;
            }
        }
        return -1;
    }

    /** Slot of a player, or -1 when absent.  Session thread only. */
    public int slotOf(int playerId) {
        for (int slot = 0; slot < GameConstants.MAX_PLAYERS; slot++) {
            PlayerLink link = links[slot];
            if (link != null && link.playerId() == playerId) {
                return slot;
            }
        }
        return -1;
    }

    /** Direct state access for tests and diagnostics; not for Netty threads. */
    public PlayerState playerState(int slot) {
        return simulation.player(slot);
    }
}
