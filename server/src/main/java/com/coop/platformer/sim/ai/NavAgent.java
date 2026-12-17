package com.coop.platformer.sim.ai;

import com.coop.platformer.GameConstants;
import com.coop.platformer.sim.EdgeKind;
import com.coop.platformer.sim.Mobility;
import com.coop.platformer.sim.NavGraph;
import com.coop.platformer.sim.Section;
import com.coop.platformer.sim.World;

/**
 * A body that walks a {@link NavGraph} path.
 *
 * <p>The mobility it is built with is the whole contract: {@link #follow} only
 * plans over edges that mobility allows, and every step re-checks the edge it is
 * about to take.  An agent therefore cannot end up on the far side of a passage
 * it does not fit through, even if the path was planned before a tile changed.
 *
 * <p>Movement mirrors the player body: fixed-tick gravity, one horizontal speed,
 * a jump only from the ground.  Collision queries go to the same {@link World}
 * tiles, so an agent and a player standing on the same ledge agree about where
 * the floor is.
 */
public final class NavAgent {
    private static final int SUB = GameConstants.SUBPIXELS_PER_PIXEL;
    private static final int TILE_SUB = GameConstants.TILE_PX * SUB;
    private static final int STAND_HEIGHT = GameConstants.PLAYER_HITBOX_STANDING * SUB;
    private static final int SWARM_HEIGHT =
            GameConstants.SWARM_HEADROOM_TILES * GameConstants.TILE_PX * SUB;
    private static final int FLOOR_Y = Section.MIN_LEVEL * TILE_SUB;
    private static final int REACH = 2 * SUB;
    private static final int CENTRE_SLACK = TILE_SUB / 4;

    private Mobility mobility;
    /** Distance from the body centre to either side, subpixels. */
    private int halfWidth;
    /** Body height in subpixels; the agent occupies {@code [posY, posY+bodyHeight)}. */
    private int bodyHeight;
    /** Horizontal speed per tick, subpixels; scaled by an enemy's move permille. */
    private int moveSpeedSubPerTick = GameConstants.SPEED_SUB_PER_TICK;

    public int posX;
    public int posY;
    public int velX;
    public int velY;
    public int facing = 1;
    public boolean grounded = true;

    /** Caller-owned scratch for the path, or null to allocate per plan. */
    private int[] pathBuffer;
    private int[] path;
    private int pathLen;
    private int pathIndex;
    private int goalNode = NavGraph.NO_NODE;
    private EdgeKind lastEdge;
    private String blocked = "";

    public NavAgent(Mobility mobility) {
        this(mobility, GameConstants.PLAYER_HITBOX_WIDTH * SUB / 2,
                mobility == Mobility.SWARM ? SWARM_HEIGHT : STAND_HEIGHT);
    }

    /** Agent with a caller-specified body box (enemies are not player-sized). */
    public NavAgent(Mobility mobility, int halfWidthSub, int bodyHeightSub) {
        this.mobility = mobility;
        this.halfWidth = halfWidthSub;
        this.bodyHeight = bodyHeightSub;
    }

    /**
     * Reconfigures a pooled agent for a different body without allocating.  A
     * pooled agent's path buffer (see {@link #attachPathBuffer}) survives the
     * swap, so a wave spawn that reuses a slot costs nothing per tick.
     */
    public void reconfigure(Mobility mobility, int halfWidthSub, int bodyHeightSub,
                            int moveSpeedSubPerTick) {
        this.mobility = mobility;
        this.halfWidth = halfWidthSub;
        this.bodyHeight = bodyHeightSub;
        this.moveSpeedSubPerTick = moveSpeedSubPerTick;
        dropPath("reconfigured");
    }

    /** Moves one tick toward/away from a heading without a planned route. */
    public void moveRaw(World world, int moveX, boolean jump) {
        if (moveX != 0) {
            facing = moveX;
        }
        dropPath("raw movement");
        integrate(world, moveX, jump);
    }

    /**
     * Hands this agent a reusable path buffer.  Once attached, every plan
     * writes into it, so re-planning in the hot loop never allocates.  The
     * buffer must be at least {@code nav.nodeCapacity()} nodes long.
     */
    public void attachPathBuffer(int[] buffer) {
        this.pathBuffer = buffer;
        dropPath("buffer attached");
    }

    public Mobility mobility() {
        return mobility;
    }

    /** Node the agent is heading for, or {@code NO_NODE}. */
    public int goalNode() {
        return goalNode;
    }

    /** Last edge the agent actually crossed. */
    public EdgeKind lastEdge() {
        return lastEdge;
    }

    /** Why the last plan failed; empty while the agent has a live path. */
    public String blockedReason() {
        return blocked;
    }

    public boolean hasPath() {
        return path != null && pathIndex < pathLen;
    }

    public int remainingNodes() {
        return path == null ? 0 : Math.max(0, pathLen - pathIndex);
    }

    public void placeAt(int col, int level) {
        posX = col * TILE_SUB + TILE_SUB / 2;
        posY = level * TILE_SUB;
        velX = 0;
        velY = 0;
        grounded = true;
        path = null;
        pathLen = 0;
        pathIndex = 0;
        goalNode = NavGraph.NO_NODE;
    }

    /**
     * Plans a route to {@code target}.  Re-planning is skipped while the goal is
     * unchanged and a path is still live, so a crowd of agents does not flood the
     * pathfinder every tick.  When a reusable buffer was attached via
     * {@link #attachPathBuffer}, planning writes into it and never allocates;
     * otherwise the exact-size route is allocated per plan.
     */
    public boolean follow(NavGraph nav, int target) {
        if (target == goalNode && hasPath()) {
            return true;
        }
        goalNode = target;
        path = null;
        pathLen = 0;
        pathIndex = 0;
        blocked = "";
        int start = nodeUnder(nav);
        if (start == NavGraph.NO_NODE) {
            blocked = "agent is not standing on a navigation node";
            return false;
        }
        if (pathBuffer != null) {
            int planned = nav.pathInto(start, target, mobility, pathBuffer);
            if (planned < 0) {
                blocked = nav.explain(start, target, mobility);
                return false;
            }
            path = pathBuffer;
            pathLen = planned;
            return true;
        }
        int[] planned = nav.path(start, target, mobility);
        if (planned == null) {
            blocked = nav.explain(start, target, mobility);
            return false;
        }
        path = planned;
        pathLen = planned.length;
        return true;
    }

    /** Nearest node the agent is standing on, or {@code NO_NODE}. */
    public int nodeUnder(NavGraph nav) {
        int col = column();
        int level = level();
        int node = nav.nodeAt(col, level);
        if (node != NavGraph.NO_NODE && Math.abs(nav.nodeLevel(node) - level) <= 1) {
            return node;
        }
        return NavGraph.NO_NODE;
    }

    /** Advances one fixed tick toward the next path node.  Allocation free. */
    public void step(World world, NavGraph nav) {
        advanceArrivals(nav);
        int moveX = 0;
        boolean jump = false;
        if (hasPath()) {
            if (!nextEdgeStillLegal(nav)) {
                return;
            }
            int next = path[pathIndex];
            int targetX = nav.nodeCol(next) * TILE_SUB + TILE_SUB / 2;
            int dx = targetX - posX;
            int rise = nav.nodeLevel(next) - level();
            if (rise < 0) {
                // Walking off a ledge: keep pressing toward the column until the
                // body actually leaves its support.  A wide body stays grounded
                // while a sliver still overlaps the ledge, so stopping at the
                // column centre would strand it there.
                moveX = dx != 0 ? Integer.compare(dx, 0) : facing;
            } else {
                moveX = Math.abs(dx) > CENTRE_SLACK ? Integer.compare(dx, 0) : 0;
                if (grounded && rise > 0) {
                    // No walk-up in this body model: hop once the wall is close.
                    jump = rise <= GameConstants.NAV_JUMP_TILES
                            && Math.abs(dx) <= TILE_SUB + CENTRE_SLACK;
                }
            }
            if (moveX != 0) {
                facing = moveX;
            }
        }
        integrate(world, moveX, jump);
    }

    /**
     * Re-checks the edge the agent is about to cross.  A tile edit can turn a
     * legal step into a wall or a passage the body no longer fits, so the check
     * runs every tick, not only on arrival: the path was planned against an
     * older layout.
     */
    private boolean nextEdgeStillLegal(NavGraph nav) {
        int next = path[pathIndex];
        if (!nav.exists(next)) {
            dropPath("navigation node " + next + " no longer exists");
            return false;
        }
        if (pathIndex == 0) {
            return true;
        }
        EdgeKind kind = nav.kindBetween(path[pathIndex - 1], next);
        if (!mobility.allows(kind)
                || !mobility.fits(nav.nodeHeadroom(next))) {
            dropPath("edge " + kind + " is not traversable for " + mobility);
            return false;
        }
        return true;
    }

    private void dropPath(String reason) {
        blocked = reason;
        path = null;
        pathLen = 0;
        pathIndex = 0;
        goalNode = NavGraph.NO_NODE;
    }

    /** Consumes every path node the agent has already reached. */
    private void advanceArrivals(NavGraph nav) {
        while (hasPath()) {
            int next = path[pathIndex];
            if (!nav.exists(next)) {
                dropPath("navigation node " + next + " no longer exists");
                return;
            }
            int targetX = nav.nodeCol(next) * TILE_SUB + TILE_SUB / 2;
            int targetY = nav.nodeLevel(next) * TILE_SUB;
            if (Math.abs(posX - targetX) > CENTRE_SLACK
                    || Math.abs(posY - targetY) > REACH) {
                return;
            }
            EdgeKind kind = pathIndex == 0 ? null : nav.kindBetween(path[pathIndex - 1], next);
            if (pathIndex > 0 && !mobility.allows(kind)) {
                // A tile edit invalidated this edge between planning and
                // arrival: drop the route rather than cross it.
                dropPath("edge " + kind + " is not traversable for " + mobility);
                return;
            }
            if (pathIndex > 0) {
                lastEdge = kind;
            }
            pathIndex++;
        }
    }

    private int column() {
        return Math.floorDiv(posX, TILE_SUB);
    }

    private int level() {
        return Math.floorDiv(posY + TILE_SUB / 2, TILE_SUB);
    }

    private void integrate(World world, int moveX, boolean jump) {
        velX = moveX * moveSpeedSubPerTick;
        if (jump && grounded) {
            velY = GameConstants.JUMP_SUB_PER_TICK;
            grounded = false;
        }
        velY -= GameConstants.GRAVITY_SUB_PER_TICK2;

        posX += velX;
        resolveHorizontal(world);
        int previousY = posY;
        posY += velY;
        resolveVertical(world, previousY);
        if (posY < FLOOR_Y) {
            posY = FLOOR_Y;
            velY = 0;
            grounded = true;
        }
    }

    private void resolveHorizontal(World world) {
        int topRow = Math.floorDiv(posY + bodyHeight - 1, TILE_SUB);
        int bottomRow = Math.floorDiv(posY, TILE_SUB);
        if (velX > 0) {
            int col = Math.floorDiv(posX + halfWidth - 1, TILE_SUB);
            for (int row = bottomRow; row <= topRow; row++) {
                if (world.solid(col, row)) {
                    posX = col * TILE_SUB - halfWidth;
                    velX = 0;
                    return;
                }
            }
        } else if (velX < 0) {
            int col = Math.floorDiv(posX - halfWidth, TILE_SUB);
            for (int row = bottomRow; row <= topRow; row++) {
                if (world.solid(col, row)) {
                    posX = (col + 1) * TILE_SUB + halfWidth;
                    velX = 0;
                    return;
                }
            }
        }
    }

    private void resolveVertical(World world, int previousY) {
        int leftCol = Math.floorDiv(posX - halfWidth, TILE_SUB);
        int rightCol = Math.floorDiv(posX + halfWidth - 1, TILE_SUB);
        grounded = false;
        if (velY > 0) {
            int row = Math.floorDiv(posY + bodyHeight, TILE_SUB);
            for (int col = leftCol; col <= rightCol; col++) {
                if (world.solid(col, row)) {
                    posY = row * TILE_SUB - bodyHeight;
                    velY = 0;
                    return;
                }
            }
            return;
        }
        int fromRow = Math.floorDiv(previousY - 1, TILE_SUB);
        int toRow = Math.floorDiv(posY, TILE_SUB);
        for (int row = fromRow; row >= toRow; row--) {
            int top = (row + 1) * TILE_SUB;
            for (int col = leftCol; col <= rightCol; col++) {
                if (world.solid(col, row) || world.oneWay(col, row)) {
                    posY = top;
                    velY = 0;
                    grounded = true;
                    return;
                }
            }
        }
    }
}
