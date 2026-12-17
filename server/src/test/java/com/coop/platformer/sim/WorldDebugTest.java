package com.coop.platformer.sim;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.coop.platformer.GameConstants;
import org.junit.jupiter.api.Test;

/**
 * Stage 2 debug view: the overlay must show what the graph actually decided.
 *
 * <p>A debug dump that prints its own opinion is worse than none, so these tests
 * compare it against {@link NavGraph} rather than against a golden string.
 */
class WorldDebugTest {
    @Test
    void headerNamesTheWindowAndTheEdgeTotal() {
        World world = World.generate(35);
        world.focus(0);
        String dump = WorldDebug.render(world, 0);
        String header = dump.substring(0, dump.indexOf('\n'));
        NavGraph nav = world.nav();
        assertTrue(header.contains("seed=35"), header);
        assertTrue(header.contains("nodes=" + nav.nodeCount()), header);
        assertTrue(header.contains("edges=" + nav.edgeCount()), header);
        assertTrue(header.contains("window=" + world.firstLoadedSection()
                + ".." + world.lastLoadedSection()), header);
        assertTrue(header.contains("pads=0"), header);
    }

    @Test
    void gridIsOneRowPerTileAndMarksSolidGround() {
        World world = World.generate(35);
        world.focus(0);
        String[] lines = WorldDebug.render(world, 0).split("\n");
        // Header, one line per row, the column ruler, then the per-mobility
        // report and the edge dump.
        int rows = Section.MAX_ROW - Section.MIN_ROW + 1;
        assertTrue(lines.length > rows + 1, "dump is missing its report lines");
        Section section = world.sectionAt(0);
        for (int row = Section.MAX_ROW; row >= Section.MIN_ROW; row--) {
            String line = lines[1 + (Section.MAX_ROW - row)];
            String grid = line.substring(4);
            assertEquals(Section.COLS, grid.length(), "row " + row + " width");
            for (int col = 0; col < Section.COLS; col++) {
                char glyph = grid.charAt(col);
                byte tile = section.tile(col, row);
                if (tile == Section.SOLID) {
                    assertEquals('#', glyph, "solid at " + col + "," + row);
                } else if (tile == Section.ONE_WAY) {
                    assertEquals('=', glyph, "one-way at " + col + "," + row);
                }
            }
        }
    }

    @Test
    void barriersGetTheirOwnGlyphs() {
        World world = World.generate(35);
        world.focus(0);
        int breakCol = World.worldCol(0, 8);
        int ripCol = World.worldCol(0, 30);
        world.setTile(breakCol, Section.GROUND_ROW + 1, Section.BREAKABLE);
        world.setTile(ripCol, Section.GROUND_ROW + 1, Section.RIPPABLE);
        String[] lines = WorldDebug.render(world, 0).split("\n");
        String row = lines[1 + (Section.MAX_ROW - (Section.GROUND_ROW + 1))].substring(4);
        assertEquals('B', row.charAt(8), "a breakable barrier must not read as rock");
        assertEquals('R', row.charAt(30), "a rippable wall must not read as rock");
    }

    @Test
    void edgeDumpMatchesTheGraphForTheReportedColumn() {
        World world = World.generate(35);
        world.focus(0);
        String dump = WorldDebug.render(world, 0, 16);
        NavGraph nav = world.nav();
        int node = nav.nodeAt(World.worldCol(0, 16), 0);
        assertTrue(node != NavGraph.NO_NODE, "the debug column must carry a node");
        String expected = "edges from col 16@" + nav.nodeLevel(node) + ":";
        int at = dump.indexOf(expected);
        assertTrue(at >= 0, "edge dump missing for column 16:\n" + dump);
        String edges = dump.substring(at + expected.length()).trim();
        int printed = edges.isEmpty() ? 0 : edges.split(" ").length;
        assertEquals(nav.degree(node), printed, "edge dump length for column 16");
        for (int i = 0; i < nav.degree(node); i++) {
            assertTrue(edges.contains(nav.edgeKind(node, i) + "->col"), edges);
        }
    }

    @Test
    void blockedRoutePrintsTheReasonNotJustAFailure() {
        World world = World.generate(35);
        world.focus(0);
        int wall = World.worldCol(0, 16);
        for (int row = Section.GROUND_ROW + 1; row <= Section.GROUND_ROW + 4; row++) {
            world.setTile(wall, row, Section.SOLID);
        }
        NavGraph nav = world.nav();
        int target = -1;
        for (int local = 17; local < Section.COLS && target < 0; local++) {
            int node = nav.nodeAt(World.worldCol(0, local), 0);
            if (node != NavGraph.NO_NODE) {
                target = local;
            }
        }
        assertTrue(target > 0, "the seed must offer a ground column behind the wall");
        String dump = WorldDebug.render(world, 0, target);
        String light = lineStartingWith(dump, Mobility.LIGHT + " route");
        assertTrue(light.contains("blocked:"), light);
        assertTrue(light.contains("no geometric route") || light.contains("route needs"),
                "a blocked route must say why: " + light);
        assertFalse(light.contains("ok in"), light);
    }

    private static String lineStartingWith(String dump, String prefix) {
        for (String line : dump.split("\n")) {
            if (line.startsWith(prefix)) {
                return line;
            }
        }
        throw new AssertionError("no line starting with '" + prefix + "' in:\n" + dump);
    }

    @Test
    void debugMainDefaultsToTheMiddleColumnOfTheFirstSection() {
        World world = World.generate(GameConstants.DEFAULT_SEED);
        world.focus(0);
        assertEquals(WorldDebug.render(world, 0, Section.COLS / 2), WorldDebug.render(world, 0));
    }
}
