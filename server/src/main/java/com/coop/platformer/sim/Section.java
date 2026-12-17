package com.coop.platformer.sim;

import com.coop.platformer.GameConstants;

/**
 * One deterministic slice of the infinite world.
 *
 * <p>Rows are 32 px bands and {@code y} grows up: row {@code r} covers
 * {@code [r*32, (r+1)*32)}.  Row {@code -1} is the ground band, so its top
 * surface is the contract's {@code y = 0}; row {@code -2} is the floor of a
 * one-tile pit.  A navigation level {@code L} is the air row a body's feet
 * occupy, so a body on the ground stands at level {@code 0}.
 *
 * <p>The seam contract is structural: every column of the ground band is solid
 * and the outer columns carry nothing above it, so two independently generated
 * neighbours always stitch.  No seed can break it.
 */
public final class Section {
    public static final int COLS = GameConstants.SECTION_TILES;
    public static final int MIN_ROW = -2;
    public static final int MAX_ROW = GameConstants.WORLD_HEIGHT_TILES - 1;
    public static final int ROWS = MAX_ROW - MIN_ROW + 1;
    public static final int GROUND_ROW = -1;
    public static final int MIN_LEVEL = MIN_ROW + 1;
    public static final int MAX_LEVEL = MAX_ROW;
    public static final int LEVELS = MAX_LEVEL - MIN_LEVEL + 1;
    public static final int MAX_SURFACES = 6;

    public static final byte AIR = 0;
    public static final byte SOLID = 1;
    public static final byte ONE_WAY = 2;
    /** Destructible barrier: blocks every body, a mech can break it. */
    public static final byte BREAKABLE = 3;
    /** Tearable wall: blocks every body, a xenos can rip through it. */
    public static final byte RIPPABLE = 4;

    /** Combat zones; generation keeps both clear so a heavy body always reaches them. */
    static final int ZONE_COL0 = 11;
    static final int ZONE_COL1 = 21;
    private static final int ZONE_CLEAR_COL0 = ZONE_COL0 - 1;
    private static final int ZONE_CLEAR_COL1 = ZONE_COL1 + 1;
    private static final int SEAM_COLS = 2;

    private static final long GENERATION_SALT = 0x5EC7_0000L;
    private static final long GENERATION_PRIME = 1_000_003L;

    private final int index;
    private final byte[] tiles;
    private final int corridorCol0;
    private final int corridorCol1;
    private final int hash;

    private Section(int index, byte[] tiles, int corridorCol0, int corridorCol1) {
        this.index = index;
        this.tiles = tiles;
        this.corridorCol0 = corridorCol0;
        this.corridorCol1 = corridorCol1;
        this.hash = digest(index, tiles);
    }

    /**
     * Generates the section and proves the heavy route before returning it.  A
     * layout that fails is retried and finally reduced to plain ground, so the
     * invariant cannot be missed.
     */
    public static Section generate(int seed, int index) {
        for (int attempt = 0; attempt < 3; attempt++) {
            SplitMix64 rng = new SplitMix64(
                    SplitMix64.mix(seed, GENERATION_SALT + index * GENERATION_PRIME + attempt));
            Builder builder = new Builder(index);
            builder.ground();
            if (attempt < 2) {
                builder.decorate(rng);
            }
            Section section = builder.build();
            if (section.heavyRouteIntact()) {
                return section;
            }
        }
        Builder fallback = new Builder(index);
        fallback.ground();
        return fallback.build();
    }

    /** Ground-only section; the authoring entry point for tests. */
    public static Section blank(int index) {
        Builder builder = new Builder(index);
        builder.ground();
        return builder.build();
    }

    public int index() {
        return index;
    }

    public int baseTileX() {
        return index * COLS;
    }

    public byte tile(int col, int row) {
        if (col < 0 || col >= COLS || row < MIN_ROW || row > MAX_ROW) {
            return AIR;
        }
        return tiles[(row - MIN_ROW) * COLS + col];
    }

    /**
     * True for every tile that blocks a body: plain rock and the two barriers.
     * A barrier is not a different kind of collision, only a collision that one
     * class of body can remove, so movement code has one question to ask.
     */
    public boolean solid(int col, int row) {
        byte t = tile(col, row);
        return t == SOLID || t == BREAKABLE || t == RIPPABLE;
    }

    public boolean breakable(int col, int row) {
        return tile(col, row) == BREAKABLE;
    }

    public boolean rippable(int col, int row) {
        return tile(col, row) == RIPPABLE;
    }

    public boolean oneWay(int col, int row) {
        return tile(col, row) == ONE_WAY;
    }

    public boolean supports(int col, int row) {
        byte t = tile(col, row);
        return t == SOLID || t == ONE_WAY;
    }

    /** True when a body's feet can occupy level {@code level} in this column. */
    public boolean standable(int col, int level) {
        if (col < 0 || col >= COLS || level < MIN_LEVEL || level > MAX_LEVEL) {
            return false;
        }
        return tile(col, level) == AIR && supports(col, level - 1);
    }

    /** Free rows above a level, capped at {@link #MAX_SURFACES}. */
    public int headroom(int col, int level) {
        int open = 0;
        for (int row = level; row <= MAX_ROW && open < MAX_SURFACES; row++) {
            if (solid(col, row)) {
                break;
            }
            open++;
        }
        return open;
    }

    /** Fills {@code out} with every standable level of a column, lowest first. */
    public int surfaces(int col, int[] out) {
        int count = 0;
        for (int level = MIN_LEVEL; level <= MAX_LEVEL && count < out.length; level++) {
            if (standable(col, level)) {
                out[count++] = level;
            }
        }
        return count;
    }

    /** Lowest standable level of a column, or {@link Integer#MIN_VALUE}. */
    public int floor(int col) {
        for (int level = MIN_LEVEL; level <= MAX_LEVEL; level++) {
            if (standable(col, level)) {
                return level;
            }
        }
        return Integer.MIN_VALUE;
    }

    /** Highest standable level at or below {@code level}, or {@link Integer#MIN_VALUE}. */
    public int surfaceAtOrBelow(int col, int level) {
        for (int l = Math.min(level, MAX_LEVEL); l >= MIN_LEVEL; l--) {
            if (standable(col, l)) {
                return l;
            }
        }
        return Integer.MIN_VALUE;
    }

    public int zoneCol0() {
        return ZONE_COL0;
    }

    public int zoneCol1() {
        return ZONE_COL1;
    }

    public int corridorCol0() {
        return corridorCol0;
    }

    public int corridorCol1() {
        return corridorCol1;
    }

    public boolean hasCorridor() {
        return corridorCol0 >= 0;
    }

    /** True when the seam columns are ground-only, as the contract requires. */
    public boolean seamIntact() {
        for (int col = 0; col < COLS; col++) {
            boolean seam = col < SEAM_COLS || col >= COLS - SEAM_COLS;
            if (!seam) {
                continue;
            }
            if (!supports(col, GROUND_ROW)) {
                return false;
            }
            for (int row = GROUND_ROW + 1; row <= MAX_ROW; row++) {
                if (supports(col, row)) {
                    return false;
                }
            }
        }
        return true;
    }

    /** FNV-1a over the tile flags; a rebuild must reproduce it byte for byte. */
    public int hash() {
        return hash;
    }

    private static int digest(int index, byte[] tiles) {
        int h = 0x811C9DC5;
        h = mix(h, index);
        for (byte tile : tiles) {
            h = mix(h, tile);
        }
        return h;
    }

    private static int mix(int h, int value) {
        h ^= value;
        return h * 0x01000193;
    }

    /** Copy with one tile replaced; the original stays untouched. */
    public Section withTile(int col, int row, byte flag) {
        byte[] copy = tiles.clone();
        if (col >= 0 && col < COLS && row >= MIN_ROW && row <= MAX_ROW) {
            copy[(row - MIN_ROW) * COLS + col] = flag;
        }
        return new Section(index, copy, corridorCol0, corridorCol1);
    }

    /** True when a heavy body reaches both combat zones from both seam columns. */
    public boolean heavyRouteIntact() {
        for (int zone = ZONE_COL0; zone <= ZONE_COL1; zone++) {
            if (!reaches(Mobility.HEAVY, 0, zone) || !reaches(Mobility.HEAVY, COLS - 1, zone)) {
                return false;
            }
        }
        return true;
    }

    private boolean reaches(Mobility mobility, int fromCol, int toCol) {
        int startLevel = floor(fromCol);
        int goalLevel = floor(toCol);
        if (startLevel == Integer.MIN_VALUE || goalLevel == Integer.MIN_VALUE) {
            return false;
        }
        boolean[] seen = new boolean[COLS * LEVELS];
        int[] queue = new int[COLS * LEVELS];
        int head = 0;
        int tail = 0;
        int start = node(fromCol, startLevel);
        seen[start] = true;
        queue[tail++] = start;
        int[] levels = new int[MAX_SURFACES];
        while (head < tail) {
            int node = queue[head++];
            int col = node / LEVELS;
            int level = node % LEVELS + MIN_LEVEL;
            if (col == toCol) {
                return true;
            }
            for (int dir = -1; dir <= 1; dir += 2) {
                int nextCol = col + dir;
                if (nextCol < 0 || nextCol >= COLS) {
                    continue;
                }
                int count = surfaces(nextCol, levels);
                for (int i = 0; i < count; i++) {
                    int nextLevel = levels[i];
                    EdgeKind kind = edgeKind(1, nextLevel - level,
                            Math.min(headroom(col, level), headroom(nextCol, nextLevel)));
                    if (!mobility.allows(kind)) {
                        continue;
                    }
                    int next = node(nextCol, nextLevel);
                    if (seen[next]) {
                        continue;
                    }
                    seen[next] = true;
                    queue[tail++] = next;
                }
            }
        }
        return false;
    }

    private static int node(int col, int level) {
        return col * LEVELS + (level - MIN_LEVEL);
    }

    /**
     * Edge kind for a traversal, or {@code null} when no body can make it.
     * {@code span} is the column distance and {@code headroom} the smaller of
     * the two endpoints' free space.
     */
    static EdgeKind edgeKind(int span, int rise, int headroom) {
        if (span > GameConstants.NAV_GAP_TILES) {
            return null;
        }
        // The rise test comes first: a body cannot reach a ledge four tiles up
        // however low the ceiling is, so the edge must not exist at all.
        if (rise > GameConstants.NAV_JUMP_TILES) {
            return null;
        }
        if (headroom <= GameConstants.SWARM_HEADROOM_TILES) {
            return EdgeKind.SWARM_ONLY;
        }
        if (span > 1) {
            return rise > 0 ? EdgeKind.JUMP : EdgeKind.NONE;
        }
        if (rise <= 0) {
            return EdgeKind.NONE;
        }
        return rise <= GameConstants.NAV_CLIMB_TILES ? EdgeKind.CLIMB : EdgeKind.JUMP;
    }

    private static final class Builder {
        private final int index;
        private final byte[] tiles = new byte[ROWS * COLS];
        private int corridorCol0 = -1;
        private int corridorCol1 = -1;

        Builder(int index) {
            this.index = index;
        }

        void ground() {
            for (int col = 0; col < COLS; col++) {
                set(col, GROUND_ROW, SOLID);
            }
        }

        void decorate(SplitMix64 rng) {
            int[][] bands = {{SEAM_COLS, 8}, {COLS - 1 - 8, COLS - 1 - SEAM_COLS}};
            int ledgeBand = rng.nextInt(bands.length);
            highLedge(bands[ledgeBand], rng);
            int[] other = bands[1 - ledgeBand];
            switch (rng.nextInt(6)) {
                case 0 -> pit(other, rng);
                case 1 -> roofedLane(other, rng);
                case 2 -> step(other, rng);
                case 3 -> oneWayPlatform(other, rng);
                case 4 -> cover(other, rng);
                default -> curb(other, rng);
            }
        }

        /**
         * Static cover: a {@link GameConstants#COVER_STD_PX} pillar.  It is
         * taller than {@code JUMP_BASE_PX}, so a standing jump cannot clear it,
         * and it carries a two-tile shoulder on each side so a heavy body still
         * has a route: climb the shoulder, then the pillar top.
         */
        private void cover(int[] band, SplitMix64 rng) {
            int height = GameConstants.COVER_STD_PX / GameConstants.TILE_PX;
            int width = 2;
            int col0 = rng.range(band[0] + 1, band[1] - width - 1);
            int col1 = col0 + width - 1;
            if (overlapsZone(col0 - 1, col1 + 1)) {
                return;
            }
            for (int col = col0; col <= col1; col++) {
                for (int row = GROUND_ROW + 1; row <= GROUND_ROW + height; row++) {
                    set(col, row, SOLID);
                }
            }
            for (int row = GROUND_ROW + 1; row <= GROUND_ROW + 2; row++) {
                set(col0 - 1, row, SOLID);
                set(col1 + 1, row, SOLID);
            }
        }

        /**
         * A pit with a one-tile curb on each rim.  The curb is a real traversal:
         * a body climbs over it, drops in, and climbs out, instead of walking
         * straight off the edge.
         */
        private void curb(int[] band, SplitMix64 rng) {
            int col0 = rng.range(band[0] + 1, band[1] - 4);
            int col1 = col0 + 3;
            if (overlapsZone(col0 - 1, col1 + 1)) {
                return;
            }
            for (int col = col0; col <= col1; col++) {
                set(col, GROUND_ROW, AIR);
                set(col, MIN_ROW, SOLID);
            }
            set(col0 - 1, GROUND_ROW + 1, SOLID);
            set(col1 + 1, GROUND_ROW + 1, SOLID);
        }

        /** One-tile pit: a heavy body walks in and climbs back out. */
        private void pit(int[] band, SplitMix64 rng) {
            int col0 = rng.range(band[0], band[1] - 2);
            int col1 = Math.min(col0 + 2, band[1]);
            if (overlapsZone(col0, col1)) {
                return;
            }
            for (int col = col0; col <= col1; col++) {
                set(col, GROUND_ROW, AIR);
                set(col, MIN_ROW, SOLID);
            }
        }

        /**
         * A lane roofed one tile above the ground.  Only a swarm body walks the
         * lane (one tile of headroom, so a 44 px crouch does not fit); every
         * other body climbs onto the roof (rise 2) and crosses it.
         */
        private void roofedLane(int[] band, SplitMix64 rng) {
            int col0 = rng.range(band[0], band[1] - 3);
            int col1 = Math.min(col0 + 3, band[1]);
            if (overlapsZone(col0, col1)) {
                return;
            }
            for (int col = col0; col <= col1; col++) {
                set(col, GROUND_ROW + 2, SOLID);
            }
            corridorCol0 = col0;
            corridorCol1 = col1;
        }

        /** One-tile step: climbable, no jump needed. */
        private void step(int[] band, SplitMix64 rng) {
            int col0 = rng.range(band[0], band[1] - 2);
            int col1 = Math.min(col0 + 1, band[1]);
            if (overlapsZone(col0, col1)) {
                return;
            }
            for (int col = col0; col <= col1; col++) {
                set(col, GROUND_ROW + 1, SOLID);
            }
        }

        /** A one-way platform three levels up: only a jumping body reaches it. */
        private void oneWayPlatform(int[] band, SplitMix64 rng) {
            int col0 = rng.range(band[0], band[1] - 3);
            int col1 = Math.min(col0 + 2, band[1]);
            if (overlapsZone(col0, col1)) {
                return;
            }
            for (int col = col0; col <= col1; col++) {
                set(col, GROUND_ROW + 3, ONE_WAY);
            }
        }

        /**
         * A ledge five levels up.  It can always be dropped from, but no body
         * that jumps three tiles can climb it: the "high platforms are one-way
         * down" rule.
         */
        private void highLedge(int[] band, SplitMix64 rng) {
            int col0 = rng.range(band[0], band[1] - 2);
            int col1 = Math.min(col0 + 2, band[1]);
            if (overlapsZone(col0, col1)) {
                return;
            }
            for (int col = col0; col <= col1; col++) {
                set(col, GROUND_ROW + 5, SOLID);
            }
        }

        private boolean overlapsZone(int col0, int col1) {
            return col1 >= ZONE_CLEAR_COL0 && col0 <= ZONE_CLEAR_COL1;
        }

        private void set(int col, int row, byte flag) {
            if (col < 0 || col >= COLS || row < MIN_ROW || row > MAX_ROW) {
                return;
            }
            tiles[(row - MIN_ROW) * COLS + col] = flag;
        }

        Section build() {
            return new Section(index, tiles.clone(), corridorCol0, corridorCol1);
        }
    }
}
