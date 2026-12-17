package com.coop.platformer.sim;

import com.coop.platformer.GameConstants;

/**
 * Fixed uniform grid over the loaded world window for neighbor, ray and blast
 * queries.  Cells are {@code SPATIAL_CELL_PX} squares; a live hostile AABB is
 * registered in every cell it overlaps.  The grid is rebuilt once per tick, so
 * a query costs a handful of cell lookups instead of a pairwise scan — the
 * load bench's 400 projectiles against 500 hostiles is the case this exists
 * for.
 *
 * <p>Allocation free in the hot path: the cell buckets and per-body next
 * pointers are preallocated arrays and {@link #rebuild} only clears and
 * rewrites them.  Cell coordinates are relative to the loaded window origin
 * ({@link #setOrigin}), so a world column at any section index maps into the
 * fixed array.
 */
public final class SpatialHash {
    private static final int CELL_SUB =
            GameConstants.SPATIAL_CELL_PX * GameConstants.SUBPIXELS_PER_PIXEL;
    /**
     * Queries widen their cell range by this many cells in each direction so a
     * body registered in its single center cell is still found when part of
     * its AABB would fall into a neighbouring cell.  Bodies are at most a
     * fraction of a cell wide/tall, so one cell of padding is always enough.
     */
    private static final int PAD_CELLS = 1;
    private static final int WINDOW_SECTIONS = 2 * GameConstants.PREGENERATION_DEPTH + 1;
    private static final int COLS =
            WINDOW_SECTIONS * GameConstants.SECTION_SIZE_PX / GameConstants.SPATIAL_CELL_PX + 2;
    private static final int ROWS =
            (GameConstants.WORLD_HEIGHT_TILES * GameConstants.TILE_PX
                    + GameConstants.COVER_STD_PX * 2) / GameConstants.SPATIAL_CELL_PX + 2;

    private final int[] cellHead = new int[COLS * ROWS];
    private final int[] cellNext = new int[GameConstants.MAX_HOSTILES];
    private int originXSub;
    private int originYSub;

    public SpatialHash() {
        java.util.Arrays.fill(cellHead, -1);
        java.util.Arrays.fill(cellNext, -1);
    }

    public static int cols() {
        return COLS;
    }

    public static int rows() {
        return ROWS;
    }

    /** Sets the subpixel world coordinates of the grid's bottom-left corner. */
    public void setOrigin(int minXSub, int minYSub) {
        this.originXSub = minXSub;
        this.originYSub = minYSub;
    }

    /** Clears and repopulates the grid from the live hostile list. */
    public void rebuild(Hostile[] hostiles, int count) {
        java.util.Arrays.fill(cellHead, -1);
        java.util.Arrays.fill(cellNext, -1);
        for (int i = 0; i < count; i++) {
            Hostile h = hostiles[i];
            if (h == null || h.state != Hostile.STATE_ALIVE) {
                continue;
            }
            // Register each body in exactly one cell: its centre cell.  A body
            // has a single next pointer, so multi-cell insertion would corrupt
            // the chains; queries pad by PAD_CELLS to compensate.
            int c = cell(h.posX);
            int r = cellY(h.posY + h.heightSub / 2);
            int cell = r * COLS + c;
            if (cell >= 0 && cell < cellHead.length) {
                cellNext[i] = cellHead[cell];
                cellHead[cell] = i;
            }
        }
    }

    /**
     * Walks live hostiles whose AABB overlaps the radius around {@code (x,y)}.
     * The callback receives each candidate's pool index and state, so a caller
     * can apply splash damage, knock-back or DoT without allocating a list.
     */
    public void queryCircle(int x, int y, int radiusSub, Hostile[] hostiles,
                            CircleQuery query) {
        int c0 = cell(x - radiusSub) - PAD_CELLS;
        int c1 = cell(x + radiusSub) + PAD_CELLS;
        int r0 = cellY(y - radiusSub) - PAD_CELLS;
        int r1 = cellY(y + radiusSub) + PAD_CELLS;
        long r2 = (long) radiusSub * radiusSub;
        for (int c = c0; c <= c1; c++) {
            for (int r = r0; r <= r1; r++) {
                int cell = r * COLS + c;
                if (cell < 0 || cell >= cellHead.length) {
                    continue;
                }
                for (int i = cellHead[cell]; i >= 0; i = cellNext[i]) {
                    if (i >= hostiles.length) {
                        break;
                    }
                    Hostile h = hostiles[i];
                    if (h == null || h.state != Hostile.STATE_ALIVE) {
                        continue;
                    }
                    long cx = clamp(h.posX - h.halfWidthSub, h.posX + h.halfWidthSub, x);
                    long cy = clamp(h.posY, h.posY + h.heightSub, y);
                    long dx = (long) x - cx;
                    long dy = (long) y - cy;
                    if (dx * dx + dy * dy <= r2) {
                        query.accept(i, h);
                    }
                }
            }
        }
    }

    /**
     * Nearest live hostile whose AABB is touched by a {@code radius} circle
     * around {@code (x,y)} (AABB-to-point distance), or -1.  Used by a
     * travelling projectile to find its first target in the tick.
     */
    public int nearestAlive(int x, int y, int radiusSub, Hostile[] hostiles) {
        int c0 = cell(x - radiusSub) - PAD_CELLS;
        int c1 = cell(x + radiusSub) + PAD_CELLS;
        int r0 = cellY(y - radiusSub) - PAD_CELLS;
        int r1 = cellY(y + radiusSub) + PAD_CELLS;
        long r2 = (long) radiusSub * radiusSub;
        int best = -1;
        long bestSq = Long.MAX_VALUE;
        for (int c = c0; c <= c1; c++) {
            for (int r = r0; r <= r1; r++) {
                int cell = r * COLS + c;
                if (cell < 0 || cell >= cellHead.length) {
                    continue;
                }
                for (int i = cellHead[cell]; i >= 0; i = cellNext[i]) {
                    if (i >= hostiles.length) {
                        break;
                    }
                    Hostile h = hostiles[i];
                    if (h == null || h.state != Hostile.STATE_ALIVE) {
                        continue;
                    }
                    long cx = clamp(h.posX - h.halfWidthSub, h.posX + h.halfWidthSub, x);
                    long cy = clamp(h.posY, h.posY + h.heightSub, y);
                    long dx = (long) x - cx;
                    long dy = (long) y - cy;
                    long d = dx * dx + dy * dy;
                    if (d <= r2 && d < bestSq) {
                        bestSq = d;
                        best = i;
                    }
                }
            }
        }
        return best;
    }

    /**
     * First live hostile whose AABB the segment {@code (x0,y0)->(x1,y1)}
     * crosses, as the closest entry parameter scaled by 1024, or -1 when none
     * does.  The caller compares this against the tile hit from
     * {@link Combat#lineHitsSolid} to decide whether cover blocks the shot.
     */
    public int queryRay(int x0, int y0, int x1, int y1, Hostile[] hostiles,
                        long[] outT) {
        int c0 = Math.min(cell(x0), cell(x1)) - PAD_CELLS;
        int c1 = Math.max(cell(x0), cell(x1)) + PAD_CELLS;
        int r0 = Math.min(cellY(y0), cellY(y1)) - PAD_CELLS;
        int r1 = Math.max(cellY(y0), cellY(y1)) + PAD_CELLS;
        int best = -1;
        long bestT = Long.MAX_VALUE;
        for (int c = c0; c <= c1; c++) {
            for (int r = r0; r <= r1; r++) {
                int cell = r * COLS + c;
                if (cell < 0 || cell >= cellHead.length) {
                    continue;
                }
                for (int i = cellHead[cell]; i >= 0; i = cellNext[i]) {
                    if (i >= hostiles.length) {
                        break;
                    }
                    Hostile h = hostiles[i];
                    if (h == null || h.state != Hostile.STATE_ALIVE) {
                        continue;
                    }
                    long t = segmentAabbT(x0, y0, x1, y1, h);
                    if (t >= 0 && t < bestT) {
                        bestT = t;
                        best = i;
                    }
                }
            }
        }
        if (outT != null && outT.length > 0) {
            outT[0] = bestT;
        }
        return best;
    }

    /** Parameter t of the first segment/AABB entry (scaled by 1024), or -1. */
    private static long segmentAabbT(int x0, int y0, int x1, int y1, Hostile h) {
        int minX = h.posX - h.halfWidthSub;
        int maxX = h.posX + h.halfWidthSub;
        int minY = h.posY;
        int maxY = h.posY + h.heightSub;
        int dx = x1 - x0;
        int dy = y1 - y0;
        long tx0;
        long tx1;
        boolean edgeX = dx == 0;
        if (edgeX) {
            if (x0 < minX || x0 > maxX) {
                return -1;
            }
            tx0 = Long.MIN_VALUE;
            tx1 = Long.MAX_VALUE;
        } else {
            tx0 = slerp(x0, minX, dx);
            tx1 = slerp(x0, maxX, dx);
            if (tx0 > tx1) {
                long tmp = tx0;
                tx0 = tx1;
                tx1 = tmp;
            }
        }
        long ty0;
        long ty1;
        boolean edgeY = dy == 0;
        if (edgeY) {
            if (y0 < minY || y0 > maxY) {
                return -1;
            }
            ty0 = Long.MIN_VALUE;
            ty1 = Long.MAX_VALUE;
        } else {
            ty0 = slerp(y0, minY, dy);
            ty1 = slerp(y0, maxY, dy);
            if (ty0 > ty1) {
                long tmp = ty0;
                ty0 = ty1;
                ty1 = tmp;
            }
        }
        long tMin = Math.max(tx0, ty0);
        long tMax = Math.min(tx1, ty1);
        if (tMin > tMax) {
            return -1;
        }
        return tMin >= 0 ? tMin : tMax;
    }

    /** Fixed-point scale of the parameter where {@code p} reaches {@code bound}. */
    private static long slerp(int p, int bound, int delta) {
        return ((long) (bound - p) << 10) / delta;
    }

    private int cell(int xSub) {
        int c = Math.floorDiv(xSub - originXSub, CELL_SUB);
        return Math.max(0, Math.min(COLS - 1, c));
    }

    private int cellY(int ySub) {
        int c = Math.floorDiv(ySub - originYSub, CELL_SUB);
        return Math.max(0, Math.min(ROWS - 1, c));
    }

    private static long clamp(int lo, int hi, int v) {
        return v < lo ? lo : Math.min(v, hi);
    }

    /** Reusable callback for radius queries. */
    public interface CircleQuery {
        void accept(int poolIndex, Hostile hostile);
    }
}
