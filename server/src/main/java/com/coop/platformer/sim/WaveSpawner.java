package com.coop.platformer.sim;

import com.coop.platformer.GameConstants;

/**
 * Isolated test-wave spawner for Stage 6, kept deliberately separate from any
 * future adaptive director.  It consumes a pre-parsed {@link WaveSpawn} queue
 * and picks, for each unit, a reachable location that is visible to at least
 * one player and at least {@link #MIN_DISTANCE_PX} from every player — the
 * "spawn only in reachable zones visible to a player and respecting a minimum
 * distance" rule.
 *
 * <p>The picker is deterministic (a fixed LCG state, never {@code Math.random})
 * and allocation free: it scans columns around the players' window and reuses
 * scratch integers.  A rejected point (not reachable, not visible, too close)
 * is skipped, never "fixed up" into an invalid spawn.
 */
public final class WaveSpawner {
    /** Minimum distance between a spawn and any player, pixels. */
    public static final int MIN_DISTANCE_PX = 120;
    /** The spawner only considers points inside the loaded world window. */
    private static final int SUB = GameConstants.SUBPIXELS_PER_PIXEL;
    private static final int TILE_SUB = GameConstants.TILE_PX * SUB;

    private final Simulation sim;
    private final WaveSpawn[] queue;
    private int cursor;
    private long nextId;
    /** Deterministic LCG state; advanced on every pick. */
    private long lcg;

    public WaveSpawner(Simulation sim, WaveSpawn[] queue, long seed) {
        this.sim = sim;
        this.queue = queue;
        this.lcg = seed ^ 0x9E37_79B9_7F4A_7C15L;
        this.pathScratch = new int[sim.world().nav().nodeCapacity()];
    }

    /** True while unspawned wave units remain. */
    public boolean hasPending() {
        return cursor < queue.length;
    }

    /** Number of units still waiting to spawn. */
    public int pending() {
        return queue.length - cursor;
    }

    /** Spawns every wave unit whose tick has arrived and that can spawn now. */
    public void tick(long nowTick) {
        while (cursor < queue.length && queue[cursor].atTick <= nowTick) {
            // A unit without explicit coordinates needs a live player to pick a
            // reachable, visible, distant point.  If none is present yet (the
            // wave fired before anyone joined) it waits for a later tick instead
            // of being dropped on the floor of an empty world.
            if (!spawnUnit(queue[cursor])) {
                return;
            }
            cursor++;
        }
    }

    /** Spawns one unit; false means "try again next tick" (no player/pool). */
    private boolean spawnUnit(WaveSpawn spawn) {
        EnemyTemplate tpl = EnemyTemplates.of(spawn.raceIndex, spawn.roleIndex);
        if (tpl == null) {
            return true;
        }
        int xPx = spawn.xPx;
        int yPx = spawn.yPx;
        if (xPx == 0 && yPx == 0) {
            int[] point = pickSpawn(tpl);
            if (point == null) {
                return false;
            }
            xPx = point[0];
            yPx = point[1];
        }
        return sim.spawnEnemy((int) (nextId++), tpl, xPx, yPx) != null;
    }

    private int[] pickSpawn(EnemyTemplate tpl) {
        int[] point = spawnScratch;
        int players = 0;
        int sumX = 0;
        for (int slot = 0; slot < GameConstants.MAX_PLAYERS; slot++) {
            PlayerState p = sim.player(slot);
            if (p.active && p.state == PlayerState.STATE_ALIVE) {
                sumX += p.posX / SUB;
                players++;
            }
        }
        if (players == 0) {
            return null;
        }
        int focus = sumX / players;
        int attempts = 40;
        for (int attempt = 0; attempt < attempts; attempt++) {
            int offset = (int) (nextLcg() % 257) - 128;
            int col = Math.floorDiv(focus + offset * 3, GameConstants.TILE_PX);
            int level = pickLevel(col, tpl);
            if (level < 0) {
                continue;
            }
            int worldX = col * GameConstants.TILE_PX + GameConstants.TILE_PX / 2;
            int worldY = level * GameConstants.TILE_PX;
            if (!reachable(col, level, tpl.mobility)) {
                continue;
            }
            if (!minDistance(players, worldX, worldY)) {
                continue;
            }
            if (!visibleToAnyPlayer(worldX, worldY)) {
                continue;
            }
            point[0] = worldX;
            point[1] = worldY;
            return point;
        }
        return null;
    }

    /** A navigation surface the template's mobility fits, or -1. */
    private int pickLevel(int col, EnemyTemplate tpl) {
        NavGraph nav = sim.world().nav();
        if (col < nav.firstCol() || col > nav.lastCol()) {
            return -1;
        }
        for (int level = Section.MIN_LEVEL; level <= Section.MAX_LEVEL; level++) {
            int node = nav.nodeAt(col, level);
            if (node == NavGraph.NO_NODE) {
                continue;
            }
            if (tpl.mobility.fits(nav.nodeHeadroom(node))) {
                return level;
            }
        }
        return -1;
    }

    /** True when the point is on a node reachable from a player's node. */
    private boolean reachable(int col, int level, Mobility mobility) {
        NavGraph nav = sim.world().nav();
        int from = -1;
        for (int slot = 0; slot < GameConstants.MAX_PLAYERS; slot++) {
            PlayerState p = sim.player(slot);
            if (!p.active || p.state != PlayerState.STATE_ALIVE) {
                continue;
            }
            int pCol = Math.floorDiv(p.posX, TILE_SUB);
            int pLvl = Math.floorDiv(p.posY, TILE_SUB);
            int node = nav.nodeAt(pCol, pLvl);
            if (node == NavGraph.NO_NODE) {
                node = nav.nodeNear(pCol, p.posY);
            }
            if (node != NavGraph.NO_NODE) {
                from = node;
                break;
            }
        }
        if (from < 0) {
            return false;
        }
        int to = nav.nodeAt(col, level);
        if (to == NavGraph.NO_NODE) {
            return false;
        }
        return nav.pathInto(from, to, mobility, pathScratch) >= 0;
    }

    /** True when no player is within MIN_DISTANCE_PX of the point. */
    private boolean minDistance(int players, int worldX, int worldY) {
        int minSub = MIN_DISTANCE_PX * SUB;
        for (int slot = 0; slot < GameConstants.MAX_PLAYERS; slot++) {
            PlayerState p = sim.player(slot);
            if (!p.active || p.state != PlayerState.STATE_ALIVE) {
                continue;
            }
            long dx = p.posX - (long) worldX * SUB;
            long dy = p.posY - (long) worldY * SUB;
            if (dx * dx + dy * dy < (long) minSub * minSub) {
                return false;
            }
        }
        return true;
    }

    /** True when at least one player has an unobstructed line to the point. */
    private boolean visibleToAnyPlayer(int worldX, int worldY) {
        int[] hit = simHit;
        for (int slot = 0; slot < GameConstants.MAX_PLAYERS; slot++) {
            PlayerState p = sim.player(slot);
            if (!p.active || p.state != PlayerState.STATE_ALIVE) {
                continue;
            }
            int py = p.posY + Math.max(GameConstants.PLAYER_HITBOX_CROUCH * SUB / 2,
                    p.crouchHeightSub / 2);
            if (!Combat.lineHitsSolid(sim.world(), p.posX, py, worldX * SUB, worldY * SUB,
                    false, hit)) {
                return true;
            }
        }
        return false;
    }

    private long nextLcg() {
        lcg = lcg * 6364136223846793005L + 1442695040888963407L;
        return lcg;
    }

    private final int[] spawnScratch = new int[2];
    private final int[] simHit = new int[2];
    private final int[] pathScratch;
}