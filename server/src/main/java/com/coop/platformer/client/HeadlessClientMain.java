package com.coop.platformer.client;

import java.util.ArrayList;
import java.util.List;

/**
 * CLI driver for the multiplayer scenarios: {@code --clients N --seconds S}
 * joins N clients to one session, drives them for a while and prints what each
 * one observed.  Tests call {@link HeadlessClient} directly.
 */
public final class HeadlessClientMain {
    private HeadlessClientMain() {
    }

    public static void main(String[] args) throws Exception {
        String httpBase = System.getenv().getOrDefault("SERVER_URL", "http://localhost:8080");
        String sessionId = System.getenv().getOrDefault("SESSION", "load");
        int clients = intArg(args, "--clients", 4);
        int seconds = intArg(args, "--seconds", 10);
        int seed = intArg(args, "--seed", 1);

        HeadlessClient.createSession(httpBase, sessionId, seed);
        List<HeadlessClient> connected = new ArrayList<>();
        try {
            for (int i = 0; i < clients; i++) {
                HeadlessClient client = new HeadlessClient(httpBase)
                        .connect(sessionId, "bot" + i);
                connected.add(client);
                System.out.printf("bot%d joined as player %d archetype %s%n", i,
                        client.playerId(), client.welcome().getConfig().getArchetype());
            }
            long deadline = System.currentTimeMillis() + seconds * 1000L;
            int step = 0;
            while (System.currentTimeMillis() < deadline) {
                for (int i = 0; i < connected.size(); i++) {
                    int move = ((step / 15) + i) % 3 - 1;
                    connected.get(i).sendInput(move, step % 40 == 0 ? 1 : 0);
                }
                step++;
                Thread.sleep(1000L / 30);
            }
            for (int i = 0; i < connected.size(); i++) {
                HeadlessClient client = connected.get(i);
                System.out.printf("bot%d snapshots=%d updates=%d events=%d timeSyncs=%d%n",
                        i, client.snapshotCount(), client.updates().size(),
                        client.events().size(), client.timeSyncs().size());
            }
            connected.get(0).leave();
            connected.remove(0);
            Thread.sleep(500);
            System.out.println("remaining clients still alive: " + connected.size());
        } finally {
            for (HeadlessClient client : connected) {
                client.close();
            }
        }
    }

    private static int intArg(String[] args, String name, int fallback) {
        for (int i = 0; i + 1 < args.length; i++) {
            if (args[i].equals(name)) {
                return Integer.parseInt(args[i + 1]);
            }
        }
        return fallback;
    }
}
