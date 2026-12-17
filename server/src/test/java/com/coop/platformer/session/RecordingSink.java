package com.coop.platformer.session;

import com.coop.platformer.proto.GameProto;
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.concurrent.atomic.AtomicInteger;

/** In-memory transport that decodes every frame the session sends. */
final class RecordingSink implements ConnectionSink {
    private final List<GameProto.ServerMessage> messages = new CopyOnWriteArrayList<>();
    private final AtomicInteger snapshots = new AtomicInteger();
    private volatile GameProto.Welcome welcome;
    private volatile GameProto.Snapshot lastSnapshot;
    private volatile boolean open = true;

    @Override
    public boolean offer(byte[] data, int offset, int length) {
        byte[] copy = new byte[length];
        System.arraycopy(data, offset, copy, 0, length);
        GameProto.ServerMessage message;
        try {
            message = GameProto.ServerMessage.parseFrom(copy);
        } catch (Exception e) {
            throw new IllegalStateException("session sent an undecodable frame", e);
        }
        messages.add(message);
        if (message.hasWelcome()) {
            welcome = message.getWelcome();
        } else if (message.hasSnapshot()) {
            lastSnapshot = message.getSnapshot();
            snapshots.incrementAndGet();
        }
        return true;
    }

    @Override
    public void close(int statusCode, String reason) {
        open = false;
    }

    @Override
    public boolean isOpen() {
        return open;
    }

    boolean hasWelcome() {
        return welcome != null;
    }

    GameProto.Welcome welcome() {
        return welcome;
    }

    int snapshotCount() {
        return snapshots.get();
    }

    GameProto.Snapshot lastSnapshot() {
        return lastSnapshot;
    }

    List<GameProto.ServerMessage> messages() {
        return messages;
    }
}
