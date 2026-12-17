package com.coop.platformer.sim;

import com.coop.platformer.GameConstants;

/**
 * What a body can do, independent of its race or role.
 *
 * <p>Every path query takes a mobility, so an AI can never walk an edge its
 * body could not physically cross.  New races reuse these classes instead of
 * adding movement code: a race only names the mobility its units use.
 */
public enum Mobility {
    /** Player-sized body that jumps. */
    LIGHT(GameConstants.STAND_HEADROOM_TILES, EdgeKind.NONE, EdgeKind.CLIMB, EdgeKind.JUMP),
    /** Heavy body: climbs, never jumps. */
    HEAVY(GameConstants.STAND_HEADROOM_TILES, EdgeKind.NONE, EdgeKind.CLIMB),
    /** Small body: fits a one-tile passage and jumps. */
    SWARM(GameConstants.SWARM_HEADROOM_TILES, EdgeKind.NONE, EdgeKind.CLIMB, EdgeKind.JUMP,
            EdgeKind.SWARM_ONLY),
    /** Heavy body that breaks destructible barriers. */
    MECH(GameConstants.STAND_HEADROOM_TILES, EdgeKind.NONE, EdgeKind.CLIMB, EdgeKind.JUMP,
            EdgeKind.BREAK),
    /** Body that tears through walls and ceilings. */
    XENOS(GameConstants.STAND_HEADROOM_TILES, EdgeKind.NONE, EdgeKind.CLIMB, EdgeKind.JUMP,
            EdgeKind.RIP),
    /** Body that blinks across the map. */
    TELEPORTER(GameConstants.STAND_HEADROOM_TILES, EdgeKind.NONE, EdgeKind.CLIMB, EdgeKind.JUMP,
            EdgeKind.TELEPORT);

    private final int minHeadroomTiles;
    private final boolean[] allowed = new boolean[EdgeKind.values().length];

    Mobility(int minHeadroomTiles, EdgeKind... kinds) {
        this.minHeadroomTiles = minHeadroomTiles;
        for (EdgeKind kind : kinds) {
            allowed[kind.ordinal()] = true;
        }
    }

    public int minHeadroomTiles() {
        return minHeadroomTiles;
    }

    public boolean allows(EdgeKind kind) {
        return kind != null && allowed[kind.ordinal()];
    }

    /** True when a body of this class fits the free space at a node. */
    public boolean fits(int headroomTiles) {
        return headroomTiles >= minHeadroomTiles;
    }
}
