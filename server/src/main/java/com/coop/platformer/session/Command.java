package com.coop.platformer.session;

import java.util.concurrent.CompletableFuture;

/**
 * Struct-of-fields command.  One instance per queue slot, reused forever: Netty
 * threads only fill in fields and publish, the session thread reads, applies
 * and releases.  Neither side allocates.
 */
public final class Command {
    public static final byte JOIN = 1;
    public static final byte ATTACH = 2;
    public static final byte INPUT = 3;
    public static final byte TIME_SYNC = 4;
    public static final byte DETACH = 5;
    public static final byte STOP = 6;
    public static final byte CHECK_TOKEN = 7;
    public static final byte DETACH_TOKEN = 8;

    public byte type;
    public int playerId;
    public int seq;
    public int moveX;
    public int moveY;
    public int aimX;
    public int aimY;
    public int buttons;
    public long clientTimeMs;
    public String name;
    public String token;
    public ConnectionSink sink;
    public CompletableFuture<JoinOutcome> joinResult;
    public CompletableFuture<Integer> attachResult;
    public CompletableFuture<Boolean> checkResult;

    public void reset() {
        type = 0;
        playerId = 0;
        seq = 0;
        moveX = 0;
        moveY = 0;
        aimX = 0;
        aimY = 0;
        buttons = 0;
        clientTimeMs = 0;
        name = null;
        token = null;
        sink = null;
        joinResult = null;
        attachResult = null;
        checkResult = null;
    }
}
