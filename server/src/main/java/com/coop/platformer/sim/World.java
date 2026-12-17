package com.coop.platformer.sim;

import com.coop.platformer.GameConstants;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;

/**
 * The procedural world: an endless row of sections plus the navigation graph
 * over the loaded window.
 *
 * <p>The same seed always yields the same sections and the same layout hash, so
 * a late joiner can verify the world it was handed instead of trusting the
 * server.  Sections are generated on demand and cached; the cache is pruned to
 * {@link GameConstants#PREGENERATION_DEPTH} sections on each side of the focus
 * section, which is what keeps an endless world from growing without limit.
 *
 * <p>This class is not thread safe: it belongs to the session thread.
 */
public final class World {
    private final int seed;
    private final TreeMap<Integer, Section> cache = new TreeMap<>();
    private int focusSection;
    private NavGraph nav;
    private long navBuilds;
    /** Flat quads {@code col0, level0, col1, level1} of the registered pads. */
    private int[] teleportLinks = new int[0];

    private World(int seed) {
        this.seed = seed;
    }

    /** Creates the world and preloads the first window around section 0. */
    public static World generate(int seed) {
        World world = new World(seed);
        world.focus(0);
        return world;
    }

    public int seed() {
        return seed;
    }

    public int focusSection() {
        return focusSection;
    }

    public int firstLoadedSection() {
        return cache.isEmpty() ? focusSection : cache.firstKey();
    }

    public int lastLoadedSection() {
        return cache.isEmpty() ? focusSection : cache.lastKey();
    }

    public int loadedSectionCount() {
        return cache.size();
    }

    /**
     * Moves the pregeneration window so {@code sectionIndex} is centred.  The
     * world is endless; only the loaded window slides, and the nav graph is
     * rebuilt for the new window.
     */
    public void focus(int sectionIndex) {
        if (sectionIndex == focusSection && !cache.isEmpty()) {
            return;
        }
        focusSection = sectionIndex;
        int first = sectionIndex - GameConstants.PREGENERATION_DEPTH;
        int last = sectionIndex + GameConstants.PREGENERATION_DEPTH;
        for (int index = first; index <= last; index++) {
            sectionAt(index);
        }
        cache.headMap(first).clear();
        cache.tailMap(last, false).clear();
        nav = null;
    }

    /** Section by index, generated and cached on first use. */
    public Section sectionAt(int index) {
        Section section = cache.get(index);
        if (section != null) {
            return section;
        }
        section = Section.generate(seed, index);
        cache.put(index, section);
        return section;
    }

    public Section section(int index) {
        return sectionAt(index);
    }

    /**
     * Sets one tile, then refreshes the navigation graph for that section only.
     * This is the local rebuild path a destroyed prop or a new barrier uses.
     */
    public void setTile(int col, int row, byte flag) {
        int index = Math.floorDiv(col, Section.COLS);
        Section updated = sectionAt(index).withTile(Math.floorMod(col, Section.COLS), row, flag);
        cache.put(index, updated);
        if (nav != null) {
            nav.refreshSection(index);
        }
    }

    public byte tile(int col, int row) {
        return sectionAt(Math.floorDiv(col, Section.COLS))
                .tile(Math.floorMod(col, Section.COLS), row);
    }

    public boolean solid(int col, int row) {
        return sectionAt(sectionOf(col)).solid(Math.floorMod(col, Section.COLS), row);
    }

    public boolean oneWay(int col, int row) {
        return tile(col, row) == Section.ONE_WAY;
    }

    public boolean breakable(int col, int row) {
        return sectionAt(sectionOf(col)).breakable(Math.floorMod(col, Section.COLS), row);
    }

    public boolean rippable(int col, int row) {
        return sectionAt(sectionOf(col)).rippable(Math.floorMod(col, Section.COLS), row);
    }

    /**
     * Registers a bidirectional teleport link between two world columns.
     *
     * <p>A pad is session state, not a tile: it belongs to the terminator that
     * dropped it, so it must survive section regeneration and vanish with the
     * session.  Registering one only invalidates the two affected columns'
     * cached edges, so the graph stays local.
     */
    public void linkTeleport(int col0, int level0, int col1, int level1) {
        teleportLinks = java.util.Arrays.copyOf(teleportLinks, teleportLinks.length + 4);
        teleportLinks[teleportLinks.length - 4] = col0;
        teleportLinks[teleportLinks.length - 3] = level0;
        teleportLinks[teleportLinks.length - 2] = col1;
        teleportLinks[teleportLinks.length - 1] = level1;
        if (nav != null) {
            nav.refreshSection(sectionOf(col0));
            nav.refreshSection(sectionOf(col1));
        }
    }

    public int teleportLinkCount() {
        return teleportLinks.length / 4;
    }

    /** Field {@code 0..3} of link {@code i}: col0, level0, col1, level1. */
    int teleportField(int i, int field) {
        return teleportLinks[i * 4 + field];
    }

    /** True when these two world surfaces are the ends of one teleport link. */
    public boolean isTeleportLink(int col0, int level0, int col1, int level1) {
        for (int i = 0; i < teleportLinkCount(); i++) {
            int base = i * 4;
            int aCol = teleportLinks[base];
            int aLevel = teleportLinks[base + 1];
            int bCol = teleportLinks[base + 2];
            int bLevel = teleportLinks[base + 3];
            if (aLevel == level0 && bLevel == level1
                    && ((aCol == col0 && bCol == col1) || (aCol == col1 && bCol == col0))) {
                return true;
            }
        }
        return false;
    }

    /** Every standable level of a world column, lowest first. */
    public int surfaces(int col, int[] out) {
        return sectionAt(Math.floorDiv(col, Section.COLS))
                .surfaces(Math.floorMod(col, Section.COLS), out);
    }

    public boolean standable(int col, int level) {
        return sectionAt(Math.floorDiv(col, Section.COLS))
                .standable(Math.floorMod(col, Section.COLS), level);
    }

    public int headroom(int col, int level) {
        return sectionAt(Math.floorDiv(col, Section.COLS))
                .headroom(Math.floorMod(col, Section.COLS), level);
    }

    public int floor(int col) {
        return sectionAt(Math.floorDiv(col, Section.COLS)).floor(Math.floorMod(col, Section.COLS));
    }

    /** Highest standable level at or below {@code level} in a world column. */
    public int surfaceAtOrBelow(int col, int level) {
        return sectionAt(Math.floorDiv(col, Section.COLS))
                .surfaceAtOrBelow(Math.floorMod(col, Section.COLS), level);
    }

    /** Navigation graph over the loaded window; rebuilt on demand. */
    public NavGraph nav() {
        if (nav == null) {
            nav = NavGraph.build(this, firstLoadedSection(), loadedSectionCount());
            navBuilds++;
        }
        return nav;
    }

    public long navBuilds() {
        return navBuilds;
    }

    /** Section index containing a world tile column. */
    public static int sectionOf(int col) {
        return Math.floorDiv(col, Section.COLS);
    }

    /** World tile column of a section-local column. */
    public static int worldCol(int sectionIndex, int localCol) {
        return sectionIndex * Section.COLS + localCol;
    }

    /** Feet x in pixels for the n-th spawn slot (1-based), spaced along the focus section. */
    public int spawnX(int slot) {
        int col = focusSection * Section.COLS + Section.COLS / 2 + (slot - 1) * 3;
        return col * GameConstants.TILE_PX;
    }

    public int groundY() {
        return GameConstants.GROUND_Y;
    }

    /** Left edge of the loaded window in world pixels. */
    public int minX() {
        return firstLoadedSection() * GameConstants.SECTION_SIZE_PX;
    }

    /** Right edge of the loaded window in world pixels. */
    public int maxX() {
        return (lastLoadedSection() + 1) * GameConstants.SECTION_SIZE_PX;
    }

    /** FNV-1a over the loaded section hashes in index order. */
    public int layoutHash() {
        int h = 0x811C9DC5;
        h = mix(h, seed);
        for (Map.Entry<Integer, Section> entry : cache.entrySet()) {
            h = mix(h, entry.getKey());
            h = mix(h, entry.getValue().hash());
        }
        return h;
    }

    /**
     * Solid rectangles of the loaded window, merged per row.  The wire sends
     * these so a client can draw the level without re-running the generator.
     */
    public Platform[] platforms() {
        List<Platform> out = new ArrayList<>();
        for (Section section : cache.values()) {
            for (int row = Section.MIN_ROW; row <= Section.MAX_ROW; row++) {
                int runStart = -1;
                byte runFlag = Section.AIR;
                for (int col = 0; col <= Section.COLS; col++) {
                    byte flag = col < Section.COLS ? section.tile(col, row) : Section.AIR;
                    boolean solid = flag != Section.AIR;
                    if (solid && (runStart < 0 || flag != runFlag)) {
                        if (runStart >= 0) {
                            out.add(platform(section, row, runStart, col, runFlag));
                        }
                        runStart = col;
                        runFlag = flag;
                    } else if (!solid && runStart >= 0) {
                        out.add(platform(section, row, runStart, col, runFlag));
                        runStart = -1;
                    }
                }
            }
        }
        return out.toArray(new Platform[0]);
    }

    private static Platform platform(Section section, int row, int col0, int col1, byte flag) {
        return new Platform(
                (section.index() * Section.COLS + col0) * GameConstants.TILE_PX,
                (row + 1) * GameConstants.TILE_PX,
                (col1 - col0) * GameConstants.TILE_PX,
                GameConstants.TILE_PX,
                flag == Section.ONE_WAY);
    }

    private static int mix(int h, int value) {
        h ^= value;
        return h * 0x01000193;
    }
}
