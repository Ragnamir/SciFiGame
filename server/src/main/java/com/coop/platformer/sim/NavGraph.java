package com.coop.platformer.sim;

import com.coop.platformer.GameConstants;

/**
 * Surface navigation graph over the loaded window.
 *
 * <p>A node id is {@code (column - firstCol) * LEVELS + (level - MIN_LEVEL)}, so
 * it names a tile position rather than a slot in a per-column list.  That is the
 * property that makes a local rebuild safe: a tile edit can add or remove a
 * surface in one column without renumbering any other node, so the edges of the
 * neighbours stay valid and only the edited column's own edges change.
 *
 * <p>Edges are derived from the tiles on demand rather than stored, so a graph
 * cannot hold a stale edge.  Every query takes a {@link Mobility}: an AI can
 * never walk an edge its body cannot cross.
 *
 * <p>This class is not thread safe; it belongs to the session thread.
 */
public final class NavGraph {
    public static final int NO_NODE = -1;
    private static final int LEVELS = Section.LEVELS;

    private final int firstCol;
    private final int lastCol;
    private final int nodes;
    private final World world;
    /** Upper bound on targets per node: 2 directions x 4 spans x 6 surfaces. */
    private static final int MAX_TARGETS = 64;
    /** Per node: [0] = degree, [1..] = kind codes; targets live in {@link #targetCache}. */
    private final byte[] edgeCache;
    private final int[] targetCache;
    /** Scratch for {@link #path}: never handed out, so no query allocates them. */
    private final int[] searchParent;
    private final int[] searchQueue;

    private NavGraph(World world, int firstCol, int lastCol) {
        this.world = world;
        this.firstCol = firstCol;
        this.lastCol = lastCol;
        this.nodes = (lastCol - firstCol + 1) * LEVELS;
        this.edgeCache = new byte[nodes * MAX_TARGETS];
        this.targetCache = new int[nodes * MAX_TARGETS];
        this.searchParent = new int[nodes];
        this.searchQueue = new int[nodes];
        java.util.Arrays.fill(edgeCache, (byte) -1);
    }

    /** Builds the graph over {@code sectionCount} sections starting at {@code firstSection}. */
    public static NavGraph build(World world, int firstSection, int sectionCount) {
        return new NavGraph(world, firstSection * Section.COLS,
                (firstSection + sectionCount) * Section.COLS - 1);
    }

    /**
     * Forgets the cached edges around one section after its tiles changed.  The
     * rest of the window keeps its edges, so a destroyed prop costs a handful of
     * columns rather than a rebuild of the whole graph.
     *
     * <p>The margin is the widest gap edge.  An edge is derived from every
     * column it flies over, and a surface also depends on the tile below it, so
     * an edit changes edges one column past itself and up to
     * {@code NAV_GAP_TILES} columns away.
     */
    public void refreshSection(int sectionIndex) {
        // Edges are cached under their source column and can reach
        // NAV_GAP_TILES columns away, so the sources in that margin are stale
        // too: clearing only the edited section would leave a jump edge alive
        // that flies over the changed tile.
        int margin = GameConstants.NAV_GAP_TILES;
        int col0 = Math.max(firstCol, sectionIndex * Section.COLS - margin);
        int col1 = Math.min(lastCol, (sectionIndex + 1) * Section.COLS - 1 + margin);
        for (int col = col0; col <= col1; col++) {
            int base = nodeOf(col, Section.MIN_LEVEL) * MAX_TARGETS;
            java.util.Arrays.fill(edgeCache, base, base + LEVELS * MAX_TARGETS, (byte) -1);
        }
    }

    public int firstCol() {
        return firstCol;
    }

    public int lastCol() {
        return lastCol;
    }

    public int nodeCount() {
        int count = 0;
        for (int col = firstCol; col <= lastCol; col++) {
            for (int level = Section.MIN_LEVEL; level <= Section.MAX_LEVEL; level++) {
                if (world.standable(col, level)) {
                    count++;
                }
            }
        }
        return count;
    }

    /** Total slot capacity of the node index space (incl. non-standable cells). */
    public int nodeCapacity() {
        return nodes;
    }

    public int edgeCount() {
        int count = 0;
        for (int col = firstCol; col <= lastCol; col++) {
            for (int level = Section.MIN_LEVEL; level <= Section.MAX_LEVEL; level++) {
                if (world.standable(col, level)) {
                    count += degree(nodeOf(col, level));
                }
            }
        }
        return count;
    }

    public int nodeCol(int node) {
        return firstCol + node / LEVELS;
    }

    public int nodeLevel(int node) {
        return Section.MIN_LEVEL + node % LEVELS;
    }

    public boolean exists(int node) {
        if (node < 0 || node >= nodes) {
            return false;
        }
        return world.standable(nodeCol(node), nodeLevel(node));
    }

    public int nodeHeadroom(int node) {
        return exists(node) ? world.headroom(nodeCol(node), nodeLevel(node)) : 0;
    }

    /** Highest node at or below {@code atLevel} in a column, or {@link #NO_NODE}. */
    public int nodeAt(int col, int atLevel) {
        if (col < firstCol || col > lastCol) {
            return NO_NODE;
        }
        for (int level = Math.min(atLevel, Section.MAX_LEVEL); level >= Section.MIN_LEVEL; level--) {
            if (world.standable(col, level)) {
                return nodeOf(col, level);
            }
        }
        return NO_NODE;
    }

    /** Lowest node of a column (a pit floor counts), or {@link #NO_NODE}. */
    public int lowestNode(int col) {
        if (col < firstCol || col > lastCol) {
            return NO_NODE;
        }
        for (int level = Section.MIN_LEVEL; level <= Section.MAX_LEVEL; level++) {
            if (world.standable(col, level)) {
                return nodeOf(col, level);
            }
        }
        return NO_NODE;
    }

    /** Node of the surface nearest a pixel y in a column, or {@link #NO_NODE}. */
    public int nodeNear(int col, int pixelY) {
        int level = Math.floorDiv(pixelY + GameConstants.TILE_PX / 2, GameConstants.TILE_PX);
        int node = nodeAt(col, level);
        if (node == NO_NODE) {
            node = nodeAt(col, level + 1);
        }
        return node;
    }

    public int degree(int node) {
        return fillEdges(node);
    }

    public int edgeTarget(int node, int index) {
        fillEdges(node);
        return targetCache[node * MAX_TARGETS + 1 + index];
    }

    public EdgeKind edgeKind(int node, int index) {
        fillEdges(node);
        return EdgeKind.of(edgeCache[node * MAX_TARGETS + 1 + index]);
    }

    /** Edge kind from one node to another, or {@code null} when there is no edge. */
    public EdgeKind kindBetween(int from, int to) {
        if (!exists(from) || !exists(to)) {
            return null;
        }
        int fromCol = nodeCol(from);
        int toCol = nodeCol(to);
        int span = Math.abs(toCol - fromCol);
        if (span == 0) {
            return null;
        }
        return classify(fromCol, nodeLevel(from), toCol, nodeLevel(to), span);
    }

    /** True when this body class may walk the edge. */
    public boolean traversable(int from, int to, Mobility mobility) {
        if (!exists(from) || !exists(to)) {
            return false;
        }
        if (!mobility.fits(nodeHeadroom(from)) || !mobility.fits(nodeHeadroom(to))) {
            return false;
        }
        return mobility.allows(kindBetween(from, to));
    }

    /**
     * Shortest path as node ids, or {@code null} when this body cannot cross.
     *
     * <p>The search reuses the graph's own scratch buffers, so a query allocates
     * only the returned path.  A query must therefore not be nested inside
     * another one on the same graph.
     */
    public int[] path(int fromNode, int toNode, Mobility mobility) {
        if (!exists(fromNode) || !exists(toNode)) {
            return null;
        }
        int[] parent = searchParent;
        java.util.Arrays.fill(parent, -2);
        int[] queue = searchQueue;
        int head = 0;
        int tail = 0;
        parent[fromNode] = -1;
        queue[tail++] = fromNode;
        while (head < tail) {
            int node = queue[head++];
            if (node == toNode) {
                return trace(parent, toNode);
            }
            int count = fillEdges(node);
            for (int i = 0; i < count; i++) {
                int target = targetCache[node * MAX_TARGETS + 1 + i];
                if (parent[target] != -2 || !traversable(node, target, mobility)) {
                    continue;
                }
                parent[target] = node;
                queue[tail++] = target;
            }
        }
        return null;
    }

    private static int[] trace(int[] parent, int toNode) {
        int length = 0;
        for (int n = toNode; n != -1; n = parent[n]) {
            length++;
        }
        int[] out = new int[length];
        int i = length - 1;
        for (int n = toNode; n != -1; n = parent[n]) {
            out[i--] = n;
        }
        return out;
    }

    /**
     * Allocation-free shortest path: writes the node ids into {@code out} and
     * returns the number of nodes, or a negative value when there is no route
     * or {@code out} is too small.  The search reuses the graph's own scratch
     * buffers, so it costs nothing per query; the caller owns the output array
     * and keeps it across ticks.  A query must not be nested inside another one
     * on the same graph, exactly like {@link #path}.
     *
     * @return node count on success, -1 on failure, or -2 when the buffer is
     *         too small for the path.
     */
    public int pathInto(int fromNode, int toNode, Mobility mobility, int[] out) {
        if (!exists(fromNode) || !exists(toNode)) {
            return -1;
        }
        int[] parent = searchParent;
        java.util.Arrays.fill(parent, -2);
        int[] queue = searchQueue;
        int head = 0;
        int tail = 0;
        parent[fromNode] = -1;
        queue[tail++] = fromNode;
        while (head < tail) {
            int node = queue[head++];
            if (node == toNode) {
                int length = 0;
                for (int n = toNode; n != -1; n = parent[n]) {
                    length++;
                }
                if (out.length < length) {
                    return -2;
                }
                int i = length - 1;
                for (int n = toNode; n != -1; n = parent[n]) {
                    out[i--] = n;
                }
                return length;
            }
            int count = fillEdges(node);
            for (int i = 0; i < count; i++) {
                int target = targetCache[node * MAX_TARGETS + 1 + i];
                if (parent[target] != -2 || !traversable(node, target, mobility)) {
                    continue;
                }
                parent[target] = node;
                queue[tail++] = target;
            }
        }
        return -1;
    }

    /**
     * Explains why a body class cannot reach a target: the first edge on the
     * geometry-only route it may not use, or that no route exists at all.  The
     * debug overlay shows this instead of a bare "unreachable".
     */
    public String explain(int fromNode, int toNode, Mobility mobility) {
        int[] any = path(fromNode, toNode, Mobility.SWARM);
        if (any == null) {
            return "no geometric route between the two surfaces";
        }
        for (int i = 1; i < any.length; i++) {
            if (!traversable(any[i - 1], any[i], mobility)) {
                return "route needs " + kindBetween(any[i - 1], any[i]) + " at column "
                        + nodeCol(any[i]) + " (headroom " + nodeHeadroom(any[i]) + ")";
            }
        }
        return "reachable";
    }

    /**
     * Computes and caches every legal target of {@code node}, returning the
     * degree.  The cache is dropped per section when its tiles change.
     */
    private int fillEdges(int node) {
        int base = node * MAX_TARGETS;
        if (edgeCache[base] >= 0) {
            return edgeCache[base];
        }
        int count = 0;
        int col = nodeCol(node);
        int level = nodeLevel(node);
        for (int dir = -1; dir <= 1; dir += 2) {
            for (int span = 1; span <= GameConstants.NAV_GAP_TILES; span++) {
                int targetCol = col + dir * span;
                if (targetCol < firstCol || targetCol > lastCol) {
                    break;
                }
                for (int targetLevel = Section.MIN_LEVEL; targetLevel <= Section.MAX_LEVEL;
                        targetLevel++) {
                    if (!world.standable(targetCol, targetLevel)) {
                        continue;
                    }
                    EdgeKind kind = classify(col, level, targetCol, targetLevel, span);
                    if (kind == null) {
                        continue;
                    }
                    if (count >= MAX_TARGETS - 1) {
                        break;
                    }
                    targetCache[base + 1 + count] = nodeOf(targetCol, targetLevel);
                    edgeCache[base + 1 + count] = kind.code();
                    count++;
                }
            }
        }
        count = addTeleportEdges(col, level, base, count);
        edgeCache[base] = (byte) count;
        return count;
    }

    /**
     * Classifies one traversal.  A rise beyond the jump arc has no edge at all,
     * so a high ledge is a one-way drop for every body.
     */
    private EdgeKind classify(int fromCol, int fromLevel, int toCol, int toLevel, int span) {
        int clearance = Math.min(world.headroom(fromCol, fromLevel),
                world.headroom(toCol, toLevel));
        if (world.isTeleportLink(fromCol, fromLevel, toCol, toLevel)) {
            return EdgeKind.TELEPORT;
        }
        EdgeKind kind = Section.edgeKind(span, toLevel - fromLevel, clearance);
        if (kind == null) {
            return null;
        }
        if (span > 1 && !gapOpen(fromCol, fromLevel, toCol, toLevel)) {
            // The span is blocked.  A barrier that fills the passage is not a
            // wall for the class that can remove it, so it becomes a BREAK or
            // RIP edge instead of no edge at all.
            return barrierKind(fromCol, fromLevel, toCol, toLevel);
        }
        return kind;
    }

    /**
     * Kind of a span whose only obstruction is a barrier, or {@code null} when
     * a solid tile is in the way or no barrier is.  A barrier that spans the
     * whole passage is a door: the top is not a landing, so there is no route
     * over it and the class that can open it must go through.
     */
    private EdgeKind barrierKind(int fromCol, int fromLevel, int toCol, int toLevel) {
        int low = Math.min(fromLevel, toLevel);
        int high = Math.max(fromLevel, toLevel) + GameConstants.NAV_JUMP_TILES;
        int left = Math.min(fromCol, toCol) + 1;
        int right = Math.max(fromCol, toCol) - 1;
        boolean breakable = false;
        boolean rippable = false;
        for (int col = left; col <= right; col++) {
            for (int row = low; row <= Math.min(high, Section.MAX_ROW); row++) {
                byte tile = world.tile(col, row);
                if (tile == Section.BREAKABLE) {
                    breakable = true;
                } else if (tile == Section.RIPPABLE) {
                    rippable = true;
                } else if (tile == Section.SOLID) {
                    return null;
                }
            }
            for (int level = low; level <= Math.min(high, Section.MAX_LEVEL); level++) {
                if (world.standable(col, level)) {
                    return null;
                }
            }
        }
        if (breakable && !rippable) {
            return EdgeKind.BREAK;
        }
        if (rippable && !breakable) {
            return EdgeKind.RIP;
        }
        return null;
    }

    /**
     * A gap is jumpable only when the columns between the two surfaces are
     * clear through the whole arc: a solid wall in that span is something to
     * climb, not something to jump over, and a landing inside the arc would make
     * the "gap" a normal step.
     */
    private boolean gapOpen(int fromCol, int fromLevel, int toCol, int toLevel) {
        int low = Math.min(fromLevel, toLevel);
        int high = Math.max(fromLevel, toLevel) + GameConstants.NAV_JUMP_TILES;
        int left = Math.min(fromCol, toCol) + 1;
        int right = Math.max(fromCol, toCol) - 1;
        for (int col = left; col <= right; col++) {
            for (int row = low; row <= Math.min(high, Section.MAX_ROW); row++) {
                if (world.solid(col, row)) {
                    return false;
                }
            }
            for (int level = low; level <= Math.min(high, Section.MAX_LEVEL); level++) {
                if (world.standable(col, level)) {
                    return false;
                }
            }
        }
        return true;
    }

    /** Appends the overlay teleport links of this node, if it is a pad. */
    private int addTeleportEdges(int col, int level, int base, int count) {
        for (int i = 0; i < world.teleportLinkCount(); i++) {
            int aCol = world.teleportField(i, 0);
            int aLevel = world.teleportField(i, 1);
            int bCol = world.teleportField(i, 2);
            int bLevel = world.teleportField(i, 3);
            int otherCol;
            int otherLevel;
            if (aCol == col && aLevel == level) {
                otherCol = bCol;
                otherLevel = bLevel;
            } else if (bCol == col && bLevel == level) {
                otherCol = aCol;
                otherLevel = aLevel;
            } else {
                continue;
            }
            if (otherCol < firstCol || otherCol > lastCol
                    || !world.standable(otherCol, otherLevel) || count >= MAX_TARGETS - 1) {
                continue;
            }
            targetCache[base + 1 + count] = nodeOf(otherCol, otherLevel);
            edgeCache[base + 1 + count] = EdgeKind.TELEPORT.code();
            count++;
        }
        return count;
    }

    private int nodeOf(int col, int level) {
        return (col - firstCol) * LEVELS + (level - Section.MIN_LEVEL);
    }
}
