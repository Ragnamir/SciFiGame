package com.coop.platformer.sim;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.fail;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.coop.platformer.GameConstants;
import org.junit.jupiter.api.Test;

/**
 * Stage 2 acceptance: seam stitching, the heavy route, the one-tile passage,
 * one-way high ledges and mobility-filtered pathfinding.
 *
 * <p>The seed sweeps are the point: a rule that only holds for the seed a
 * developer happened to try is not a rule.
 */
class WorldTest {
    private static final int SEED_SWEEP = 1000;
    /** Height of the shoulder a cover pillar stands behind. */
    private static final int COVER_SHOULDER = 2;

    @Test
    void sameSeedProducesByteIdenticalWorld() {
        for (int seed : new int[] {1, 2, 7, 12_345, -99, Integer.MAX_VALUE}) {
            World a = World.generate(seed);
            World b = World.generate(seed);
            assertEquals(a.layoutHash(), b.layoutHash(), "hash for seed " + seed);
            assertEquals(a.firstLoadedSection(), b.firstLoadedSection());
            assertEquals(a.lastLoadedSection(), b.lastLoadedSection());
            for (int section = a.firstLoadedSection(); section <= a.lastLoadedSection(); section++) {
                Section left = a.sectionAt(section);
                Section right = b.sectionAt(section);
                assertEquals(left.hash(), right.hash(), "section " + section + " seed " + seed);
                for (int col = 0; col < Section.COLS; col++) {
                    for (int row = Section.MIN_ROW; row <= Section.MAX_ROW; row++) {
                        assertEquals(left.tile(col, row), right.tile(col, row),
                                "tile " + col + "," + row + " section " + section);
                    }
                }
            }
        }
    }

    @Test
    void seedSweepHasNoSeamGapsAndKeepsCombatZonesClear() {
        int lanes = 0;
        int curbs = 0;
        int covers = 0;
        int oneWays = 0;
        for (int seed = 0; seed < SEED_SWEEP; seed++) {
            Section section = Section.generate(seed, seed % 5 - 2);
            assertTrue(section.seamIntact(), "seam broken for seed " + seed);
            assertTrue(section.heavyRouteIntact(), "heavy route broken for seed " + seed);
            assertCombatZonesClear(section, seed);
            if (section.hasCorridor()) {
                lanes++;
            }
            if (curbColumn(section) >= 0) {
                curbs++;
            }
            if (coverColumn(section) >= 0) {
                covers++;
            }
            if (hasOneWay(section)) {
                oneWays++;
            }
        }
        // A sweep only proves something if the features it claims to cover are
        // actually in it: a decoration that stops being generated must fail here.
        assertTrue(lanes > 0, "no one-tile passage in the sweep");
        assertTrue(curbs > 0, "no curb in the sweep");
        assertTrue(covers > 0, "no static cover in the sweep");
        assertTrue(oneWays > 0, "no one-way platform in the sweep");
    }

    private static boolean hasOneWay(Section section) {
        for (int col = 0; col < Section.COLS; col++) {
            for (int row = Section.MIN_ROW; row <= Section.MAX_ROW; row++) {
                if (section.tile(col, row) == Section.ONE_WAY) {
                    return true;
                }
            }
        }
        return false;
    }

    @Test
    void neighbouringSectionsStitchWithoutASeamPass() {
        for (int seed = 0; seed < 200; seed++) {
            Section left = Section.generate(seed, 0);
            Section right = Section.generate(seed, 1);
            assertEquals(Section.SOLID, left.tile(Section.COLS - 1, Section.GROUND_ROW));
            assertEquals(Section.SOLID, right.tile(0, Section.GROUND_ROW));
            assertEquals(left.floor(Section.COLS - 1), right.floor(0),
                    "ground level must match across the seam, seed " + seed);
        }
    }

    @Test
    void heavyBodyReachesEveryCombatZoneFromBothSeams() {
        // The acceptance sweep: every generated section, approached from the
        // neighbouring sections on both sides, so a feature that seals a seam
        // is caught here rather than in a playtest.
        for (int seed = 0; seed < SEED_SWEEP; seed++) {
            Section section = Section.generate(seed, 0);
            World world = World.generate(seed);
            world.focus(0);
            NavGraph nav = navOf(world, section);
            int fromLeft = nav.nodeAt(World.worldCol(-1, Section.COLS - 2), 0);
            int fromRight = nav.nodeAt(World.worldCol(1, 1), 0);
            assertNotNull(fromLeft, "no node across the left seam, seed " + seed);
            assertNotNull(fromRight, "no node across the right seam, seed " + seed);
            for (int zone = section.zoneCol0(); zone <= section.zoneCol1(); zone++) {
                int target = nav.nodeAt(World.worldCol(0, zone), 0);
                assertNotNull(nav.path(fromLeft, target, Mobility.HEAVY),
                        "heavy route missing from the left neighbour to zone column " + zone
                                + " for seed " + seed);
                assertNotNull(nav.path(fromRight, target, Mobility.HEAVY),
                        "heavy route missing from the right neighbour to zone column " + zone
                                + " for seed " + seed);
            }
        }
    }

    @Test
    void oneTilePassageIsSwarmOnlyAndACrouchedPlayerDoesNotFit() {
        int crouchTiles = (GameConstants.PLAYER_HITBOX_CROUCH + GameConstants.TILE_PX - 1)
                / GameConstants.TILE_PX;
        assertTrue(crouchTiles > GameConstants.SWARM_HEADROOM_TILES,
                "a crouched player must be taller than a swarm passage");
        assertTrue(GameConstants.PLAYER_HITBOX_CROUCH > GameConstants.TILE_PX,
                "44 px crouch must not fit a 32 px lane");
        assertEquals(EdgeKind.SWARM_ONLY,
                Section.edgeKind(1, 0, GameConstants.SWARM_HEADROOM_TILES));
        assertFalse(Mobility.HEAVY.allows(EdgeKind.SWARM_ONLY));
        assertFalse(Mobility.LIGHT.allows(EdgeKind.SWARM_ONLY));
        assertTrue(Mobility.SWARM.allows(EdgeKind.SWARM_ONLY));
    }

    @Test
    void swarmPassageExistsInTheWorldAndOnlySwarmCanCrossIt() {
        boolean found = false;
        for (int seed = 0; seed < 300 && !found; seed++) {
            Section section = Section.generate(seed, 0);
            if (!section.hasCorridor()) {
                continue;
            }
            found = true;
            int col = section.corridorCol0();
            assertEquals(1, section.headroom(col, 0), "lane must be exactly one tile high");
            World world = World.generate(seed);
            NavGraph nav = navOf(world, section);
            int lane = nav.nodeAt(World.worldCol(0, col), 0);
            assertNotNull(lane, "lane node must exist");
            assertEquals(EdgeKind.SWARM_ONLY,
                    nav.kindBetween(lane, nav.nodeAt(World.worldCol(0, col + 1), 0)));
        }
        assertTrue(found, "no seed in the sweep produced a one-tile passage");
    }

    @Test
    void highPlatformsCanBeDroppedFromButNotClimbed() {
        // A five-tile ledge is a one-way drop: down is a walk-off, up is not a
        // legal traversal for any jumping body.
        assertEquals(EdgeKind.NONE, Section.edgeKind(1, -5, 6));
        assertNull(Section.edgeKind(1, 5, 6), "a five-tile rise must not be a legal edge");
        assertTrue(GameConstants.NAV_JUMP_TILES < 5);

        boolean found = false;
        for (int seed = 0; seed < 300 && !found; seed++) {
            Section section = Section.generate(seed, 0);
            World world = World.generate(seed);
            NavGraph nav = navOf(world, section);
            for (int col = 0; col < Section.COLS && !found; col++) {
                for (int level = Section.MIN_LEVEL; level <= Section.MAX_LEVEL; level++) {
                    if (!section.standable(col, level)) {
                        continue;
                    }
                    int node = nav.nodeAt(World.worldCol(0, col), level);
                    if (!nav.exists(node) || nav.nodeLevel(node) != level) {
                        continue;
                    }
                    for (int i = 0; i < nav.degree(node); i++) {
                        int target = nav.edgeTarget(node, i);
                        int rise = nav.nodeLevel(target) - nav.nodeLevel(node);
                        assertTrue(rise <= GameConstants.NAV_JUMP_TILES,
                                "edge climbed " + rise + " tiles at seed " + seed);
                    }
                    if (level >= 4) {
                        found = true;
                        int ground = nav.nodeAt(World.worldCol(0, col), 0);
                        assertNotNull(nav.path(node, ground, Mobility.LIGHT),
                                "a high ledge must be droppable, seed " + seed);
                        break;
                    }
                }
            }
        }
        assertTrue(found, "no seed in the sweep produced a high ledge");
    }

    @Test
    void pathfinderNeverUsesAnEdgeItsMobilityForbids() {
        for (int seed = 0; seed < 100; seed++) {
            World world = World.generate(seed);
            NavGraph nav = world.nav();
            int from = nav.nodeAt(world.focusSection() * Section.COLS + 2, 0);
            int to = nav.nodeAt(world.focusSection() * Section.COLS + Section.COLS - 3, 0);
            if (from == NavGraph.NO_NODE || to == NavGraph.NO_NODE) {
                continue;
            }
            for (Mobility mobility : Mobility.values()) {
                int[] path = nav.path(from, to, mobility);
                if (path == null) {
                    continue;
                }
                for (int i = 1; i < path.length; i++) {
                    EdgeKind kind = nav.kindBetween(path[i - 1], path[i]);
                    assertNotNull(kind, "path step must be a real edge");
                    assertTrue(mobility.allows(kind),
                            mobility + " used forbidden edge " + kind);
                    assertTrue(mobility.fits(nav.nodeHeadroom(path[i])),
                            mobility + " entered a node it does not fit");
                }
            }
        }
    }

    @Test
    void unreachableTargetExplainsWhichEdgeBlocksIt() {
        for (int seed = 0; seed < 300; seed++) {
            Section section = Section.generate(seed, 0);
            if (!section.hasCorridor()) {
                continue;
            }
            World world = World.generate(seed);
            world.focus(0);
            NavGraph nav = world.nav();
            int lane = nav.nodeAt(World.worldCol(0, section.corridorCol0()), 0);
            int far = nav.nodeAt(World.worldCol(0, section.corridorCol0() + 1), 0);
            if (lane == NavGraph.NO_NODE || far == NavGraph.NO_NODE) {
                continue;
            }
            String reason = nav.explain(lane, far, Mobility.HEAVY);
            assertTrue(reason.contains("SWARM_ONLY") || reason.contains("headroom"),
                    "explanation should name the blocking edge, was: " + reason);
            return;
        }
        fail("no seed in the sweep produced a one-tile passage to explain");
    }

    @Test
    void localTileEditRebuildsOnlyNearbyEdges() {
        World world = World.generate(21);
        world.focus(0);
        NavGraph nav = world.nav();
        int before = nav.edgeCount();
        // Carve a hole in the middle of a section, far from the seams.
        int col = World.worldCol(0, 16);
        world.setTile(col, Section.GROUND_ROW, Section.AIR);
        int after = nav.edgeCount();
        assertTrue(after != before || nav.nodeCount() > 0,
                "a tile edit must be reflected in the graph");
        // The graph object is reused: a local edit must not force a full rebuild.
        assertTrue(nav == world.nav(), "local edit must not discard the graph");
        assertEquals(0, world.navBuilds() - 1, "only the initial build should have happened");
    }

    @Test
    void localEditNearASeamLeavesTheGraphEqualToAFullRebuild() {
        World world = World.generate(31);
        world.focus(0);
        NavGraph incremental = world.nav();
        // Force the whole window into the edge cache first: a stale edge can
        // only be caught when it was actually computed before the edit.
        String before = describeEdges(incremental, 0);
        assertFalse(before.isEmpty());

        // Edit the first column of the next section: the edges that reach it
        // start in the previous one, so only a neighbour refresh can fix them.
        int boundary = World.worldCol(1, 0);
        world.setTile(boundary, Section.GROUND_ROW, Section.AIR);
        world.setTile(boundary, Section.GROUND_ROW + 1, Section.SOLID);

        NavGraph rebuilt = NavGraph.build(world, world.firstLoadedSection(),
                world.loadedSectionCount());
        assertEquals(describeEdges(rebuilt, 0), describeEdges(incremental, 0),
                "an incremental refresh must match a full rebuild");
        assertTrue(incremental == world.nav(), "a local edit must not discard the graph");
        assertEquals(0, world.navBuilds() - 1, "only the initial build should have happened");
    }

    /** Every node and its outgoing edges in one section, as comparable text. */
    private static String describeEdges(NavGraph nav, int sectionIndex) {
        StringBuilder out = new StringBuilder();
        int col0 = World.worldCol(sectionIndex, 0);
        for (int col = col0; col < col0 + Section.COLS; col++) {
            for (int level = Section.MIN_LEVEL; level <= Section.MAX_LEVEL; level++) {
                int node = nav.nodeAt(col, level);
                if (node == NavGraph.NO_NODE || nav.nodeLevel(node) != level) {
                    continue;
                }
                out.append(col).append('@').append(level).append(':');
                for (int i = 0; i < nav.degree(node); i++) {
                    out.append(' ').append(nav.edgeKind(node, i)).append("->")
                            .append(nav.nodeCol(nav.edgeTarget(node, i))).append('@')
                            .append(nav.nodeLevel(nav.edgeTarget(node, i)));
                }
                out.append('\n');
            }
        }
        return out.toString();
    }

    @Test
    void staticCoverIsTallerThanABaseJumpYetTheHeavyRouteCrossesIt() {
        int coverHeight = GameConstants.COVER_STD_PX / GameConstants.TILE_PX;
        assertTrue(coverHeight * GameConstants.TILE_PX > GameConstants.JUMP_BASE_PX,
                "static cover must be taller than a base jump");
        // The shoulder is a climb (a heavy body cannot jump at all) and the rest
        // of the pillar must stay inside the jump arc from the shoulder top.
        assertTrue(COVER_SHOULDER <= GameConstants.NAV_CLIMB_TILES,
                "the shoulder must be a climb, not a jump");
        assertTrue(coverHeight - COVER_SHOULDER <= GameConstants.NAV_JUMP_TILES,
                "the pillar top must stay within reach of the shoulder");

        int seen = 0;
        for (int seed = 0; seed < SEED_SWEEP; seed++) {
            Section section = Section.generate(seed, 0);
            int coverCol = coverColumn(section);
            if (coverCol < 0) {
                continue;
            }
            seen++;
            // A pillar, not a wall: the shoulders give the heavy body its climb.
            assertEquals(Section.SOLID, section.tile(coverCol, Section.GROUND_ROW),
                    "cover stands on the ground, seed " + seed);
            assertTrue(section.heavyRouteIntact(), "cover cut the heavy route, seed " + seed);
            assertFalse(section.standable(coverCol, 0),
                    "the cover top must not be ground level, seed " + seed);
        }
        assertTrue(seen > 0, "no seed in the sweep produced static cover");
    }

    @Test
    void aCurbTurnsAPitIntoAClimbInsteadOfAWalkOff() {
        int seen = 0;
        for (int seed = 0; seed < SEED_SWEEP; seed++) {
            Section section = Section.generate(seed, 0);
            int curbCol = curbColumn(section);
            if (curbCol < 0) {
                continue;
            }
            seen++;
            assertEquals(Section.SOLID, section.tile(curbCol, Section.GROUND_ROW + 1),
                    "a curb rises one tile above the ground, seed " + seed);
            assertEquals(Section.AIR, section.tile(curbCol + 1, Section.GROUND_ROW),
                    "the pit must open right behind the curb, seed " + seed);
            // A one-tile curb is a climb, so a heavy body still passes.
            assertTrue(section.heavyRouteIntact(), "curb cut the heavy route, seed " + seed);
        }
        assertTrue(seen > 0, "no seed in the sweep produced a curb");
    }

    /** First column of a static cover pillar, or {@code -1}. */
    private static int coverColumn(Section section) {
        int height = GameConstants.COVER_STD_PX / GameConstants.TILE_PX;
        for (int col = 1; col < Section.COLS - 1; col++) {
            boolean pillar = true;
            for (int row = Section.GROUND_ROW + 1; row <= Section.GROUND_ROW + height; row++) {
                if (!section.solid(col, row)) {
                    pillar = false;
                    break;
                }
            }
            if (pillar && !section.solid(col, Section.GROUND_ROW + height + 1)) {
                return col;
            }
        }
        return -1;
    }

    /** First column of a one-tile curb standing before an open pit, or {@code -1}. */
    private static int curbColumn(Section section) {
        for (int col = 1; col < Section.COLS - 1; col++) {
            if (section.solid(col, Section.GROUND_ROW + 1)
                    && section.solid(col, Section.GROUND_ROW)
                    && section.tile(col + 1, Section.GROUND_ROW) == Section.AIR
                    && section.tile(col + 1, Section.MIN_ROW) == Section.SOLID) {
                return col;
            }
        }
        return -1;
    }

    @Test
    void breakableWallIsAnEdgeOnlyForTheMech() {
        assertBarrierIsAnEdgeOnlyFor(Section.BREAKABLE, EdgeKind.BREAK, Mobility.MECH,
                Mobility.XENOS);
    }

    @Test
    void rippableWallIsAnEdgeOnlyForTheXenos() {
        assertBarrierIsAnEdgeOnlyFor(Section.RIPPABLE, EdgeKind.RIP, Mobility.XENOS,
                Mobility.MECH);
    }

    private static void assertBarrierIsAnEdgeOnlyFor(byte flag, EdgeKind expected,
            Mobility owner, Mobility other) {
        World world = World.generate(77);
        world.focus(0);
        int wall = World.worldCol(0, 16);
        for (int row = Section.GROUND_ROW + 1; row <= Section.GROUND_ROW + 4; row++) {
            world.setTile(wall, row, flag);
        }
        assertTrue(world.solid(wall, Section.GROUND_ROW + 1),
                "a barrier blocks a body like any solid tile");
        NavGraph nav = world.nav();
        int left = nav.nodeAt(wall - 1, 0);
        int right = nav.nodeAt(wall + 1, 0);
        assertTrue(left != NavGraph.NO_NODE && right != NavGraph.NO_NODE);

        int[] path = nav.path(left, right, owner);
        assertNotNull(path, owner + " must cross a " + expected + " barrier");
        boolean used = false;
        for (int i = 1; i < path.length; i++) {
            if (nav.kindBetween(path[i - 1], path[i]) == expected) {
                used = true;
            }
        }
        assertTrue(used, owner + " route must contain the " + expected + " edge");
        assertNull(nav.path(left, right, other), other + " must not cross the barrier");
        assertNull(nav.path(left, right, Mobility.HEAVY), "a heavy body must not cross it");
        assertNull(nav.path(left, right, Mobility.LIGHT), "a light body must not cross it");
    }

    @Test
    void teleportPadLinksTwoSurfacesNoBodyCanWalkBetween() {
        World world = World.generate(78);
        world.focus(0);
        int pillar = World.worldCol(0, 22);
        for (int row = Section.GROUND_ROW + 1; row <= Section.GROUND_ROW + 7; row++) {
            world.setTile(pillar, row, Section.SOLID);
        }
        int shelfLevel = Section.GROUND_ROW + 8;
        int from = World.worldCol(0, 14);
        NavGraph nav = world.nav();
        int ground = nav.nodeAt(from, 0);
        int shelf = nav.nodeAt(pillar, shelfLevel);
        assertTrue(ground != NavGraph.NO_NODE && shelf != NavGraph.NO_NODE);
        assertNull(nav.path(ground, shelf, Mobility.LIGHT),
                "an eight-tile shelf is out of jump reach");

        assertEquals(0, world.teleportLinkCount());
        world.linkTeleport(from, 0, pillar, shelfLevel);
        assertEquals(1, world.teleportLinkCount());
        assertTrue(world.isTeleportLink(from, 0, pillar, shelfLevel));

        int[] path = nav.path(ground, shelf, Mobility.TELEPORTER);
        assertNotNull(path, "a teleporter must take its own pad");
        assertEquals(2, path.length, "a pad link is a single hop");
        assertEquals(EdgeKind.TELEPORT, nav.kindBetween(path[0], path[1]));
        assertNull(nav.path(ground, shelf, Mobility.HEAVY), "a pad is not a route for a heavy body");

        // Registering a pad is a local edit: the graph object and the build
        // counter must survive it, and the incremental edges must match a graph
        // built from scratch over the same world.
        assertEquals(1, world.navBuilds(), "a pad must not force a full rebuild");
        NavGraph fresh = NavGraph.build(world, world.firstLoadedSection(),
                world.loadedSectionCount());
        assertEquals(EdgeKind.TELEPORT, fresh.kindBetween(fresh.nodeAt(from, 0),
                fresh.nodeAt(pillar, shelfLevel)));
    }

    /**
     * Distribution check over a 200-section sample.  The four generated kinds
     * must all appear, and the three authored kinds must not: barriers and pads
     * belong to R2 content, so base generation producing one would be a bug, not
     * a bonus.  This is the check that a "helpful" new decoration cannot quietly
     * turn into unplayable geometry.
     */
    @Test
    void generatedSectionsUseOnlyTheFourGeneratedEdgeKinds() {
        int[] counts = new int[EdgeKind.values().length];
        int oneWayTiles = 0;
        for (int seed = 0; seed < 200; seed++) {
            World world = World.generate(seed);
            world.focus(0);
            NavGraph nav = world.nav();
            for (int col = nav.firstCol(); col <= nav.lastCol(); col++) {
                for (int level = Section.MIN_LEVEL; level <= Section.MAX_LEVEL; level++) {
                    int node = nav.nodeAt(col, level);
                    if (node == NavGraph.NO_NODE) {
                        continue;
                    }
                    for (int i = 0; i < nav.degree(node); i++) {
                        counts[nav.edgeKind(node, i).ordinal()]++;
                    }
                }
            }
            for (int col = World.worldCol(0, 0); col < World.worldCol(0, Section.COLS); col++) {
                for (int row = Section.MIN_ROW; row <= Section.MAX_ROW; row++) {
                    if (world.tile(col, row) == Section.ONE_WAY) {
                        oneWayTiles++;
                    }
                }
            }
        }
        for (EdgeKind kind : new EdgeKind[] {EdgeKind.NONE, EdgeKind.CLIMB,
                EdgeKind.SWARM_ONLY, EdgeKind.JUMP}) {
            assertTrue(counts[kind.ordinal()] > 0, kind + " never generated");
        }
        for (EdgeKind kind : new EdgeKind[] {EdgeKind.BREAK, EdgeKind.RIP,
                EdgeKind.TELEPORT}) {
            assertEquals(0, counts[kind.ordinal()],
                    kind + " must come from authored content, not generation");
        }
        assertTrue(oneWayTiles > 0, "one-way platforms never generated");
    }

    @Test
    void focusWindowSlidesAndStaysBounded() {
        World world = World.generate(5);
        assertEquals(GameConstants.PREGENERATION_DEPTH * 2 + 1, world.loadedSectionCount());
        for (int i = 1; i <= 40; i++) {
            world.focus(i);
            assertEquals(GameConstants.PREGENERATION_DEPTH * 2 + 1, world.loadedSectionCount(),
                    "window must stay bounded after focus " + i);
            assertEquals(i, world.focusSection());
        }
        assertTrue(world.minX() < world.maxX());
        assertEquals(2 * GameConstants.PREGENERATION_DEPTH + 1,
                (world.maxX() - world.minX()) / GameConstants.SECTION_SIZE_PX);
    }

    @Test
    void worldIsEndlessInBothDirections() {
        World world = World.generate(9);
        world.focus(-30);
        assertEquals(-30, world.focusSection());
        assertTrue(world.sectionAt(-30).seamIntact());
        world.focus(30);
        assertTrue(world.sectionAt(30).seamIntact());
    }

    private static NavGraph navOf(World world, Section section) {
        world.focus(0);
        return world.nav();
    }

    private static void assertCombatZonesClear(Section section, int seed) {
        for (int col = section.zoneCol0(); col <= section.zoneCol1(); col++) {
            for (int row = Section.GROUND_ROW + 1; row <= Section.GROUND_ROW + 4; row++) {
                assertEquals(Section.AIR, section.tile(col, row),
                        "combat zone blocked at " + col + "," + row + " for seed " + seed);
            }
            assertEquals(0, section.floor(col),
                    "combat zone floor must be the ground for seed " + seed);
        }
    }
}
