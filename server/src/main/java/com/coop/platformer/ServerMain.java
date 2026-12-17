package com.coop.platformer;

import com.coop.platformer.net.GameServer;

/** Process entry point.  Environment overrides: PORT, PUBLIC_WS_BASE. */
public final class ServerMain {
    private ServerMain() {
    }

    public static void main(String[] args) throws Exception {
        int port = Integer.parseInt(System.getenv().getOrDefault("PORT", "8080"));
        String publicWsBase = System.getenv().getOrDefault("PUBLIC_WS_BASE", "ws://localhost:" + port);
        GameServer server = new GameServer(port, publicWsBase);
        Runtime.getRuntime().addShutdownHook(new Thread(server::stop, "shutdown"));
        server.start();
        server.awaitShutdown();
    }
}
