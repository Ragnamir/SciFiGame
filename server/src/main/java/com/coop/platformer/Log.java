package com.coop.platformer;

/** Minimal stderr logger.  Never call it from the tick loop: it allocates. */
public final class Log {
    private static final boolean ENABLED = !"false".equalsIgnoreCase(System.getenv("GAME_LOG"));

    private Log() {
    }

    public static void info(String message) {
        if (ENABLED) {
            System.err.println("[server] " + message);
        }
    }

    public static void warn(String message) {
        if (ENABLED) {
            System.err.println("[server][warn] " + message);
        }
    }
}
