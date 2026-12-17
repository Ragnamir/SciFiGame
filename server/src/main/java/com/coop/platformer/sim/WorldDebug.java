package com.coop.platformer.sim;

import com.coop.platformer.GameConstants;

/**
 * Text debug view of one section: tiles, navigation nodes and the edges that
 * leave them, plus the reason a given body class cannot reach a column.
 *
 * <p>This is the Stage 2 debug overlay in its simplest form.  It prints to
 * stdout so it works on a headless server; the client overlay draws the same
 * data from {@link NavGraph} rather than re-deriving it.  The tile grid uses
 * {@code #} solid, {@code =} one-way, {@code B} a breakable barrier, {@code R}
 * a rippable wall and {@code o} for a navigation node.
 *
 * <p>Usage: {@code java -cp ... com.coop.platformer.sim.WorldDebug <seed> [section] [column]},
 * where {@code column} is section-local and defaults to the middle of the
 * section; the edge dump and the reachability report both use it.
 */
public final class WorldDebug {
    private WorldDebug() {
    }

    public static String render(World world, int sectionIndex) {
        return render(world, sectionIndex, Section.COLS / 2);
    }

    public static String render(World world, int sectionIndex, int localCol) {
        Section section = world.sectionAt(sectionIndex);
        NavGraph nav = world.nav();
        int worldCol0 = sectionIndex * Section.COLS;
        StringBuilder out = new StringBuilder(4096);
        out.append("seed=").append(world.seed())
                .append(" section=").append(sectionIndex)
                .append(" hash=").append(Integer.toHexString(section.hash()))
                .append(" focus=").append(world.focusSection())
                .append(" window=").append(world.firstLoadedSection())
                .append("..").append(world.lastLoadedSection())
                .append(" nodes=").append(nav.nodeCount())
                .append(" edges=").append(nav.edgeCount())
                .append(" pads=").append(world.teleportLinkCount())
                .append('\n');

        for (int row = Section.MAX_ROW; row >= Section.MIN_ROW; row--) {
            out.append(String.format("%3d ", row));
            for (int col = 0; col < Section.COLS; col++) {
                byte tile = section.tile(col, row);
                if (tile == Section.SOLID) {
                    out.append('#');
                } else if (tile == Section.ONE_WAY) {
                    out.append('=');
                } else if (tile == Section.BREAKABLE) {
                    out.append('B');
                } else if (tile == Section.RIPPABLE) {
                    out.append('R');
                } else if (section.standable(col, row)) {
                    // A node is a free row whose tile below supports a body.
                    out.append('o');
                } else {
                    out.append('.');
                }
            }
            out.append('\n');
        }

        out.append("    ");
        for (int col = 0; col < Section.COLS; col++) {
            out.append(col % 10 == 0 ? '|' : ' ');
        }
        out.append('\n');

        for (Mobility mobility : Mobility.values()) {
            out.append(mobility).append(" route to col ").append(localCol).append(": ");
            int from = nav.nodeAt(worldCol0, 0);
            int to = nav.nodeAt(worldCol0 + localCol, 0);
            if (from == NavGraph.NO_NODE || to == NavGraph.NO_NODE) {
                out.append("no node on the ground\n");
                continue;
            }
            int[] path = nav.path(from, to, mobility);
            if (path == null) {
                out.append("blocked: ").append(nav.explain(from, to, mobility)).append('\n');
            } else {
                out.append("ok in ").append(path.length - 1).append(" steps\n");
            }
        }

        int node = nav.nodeAt(worldCol0 + localCol, 0);
        if (node == NavGraph.NO_NODE) {
            out.append("edges from column ").append(localCol).append(": no node\n");
            return out.toString();
        }
        out.append("edges from col ").append(localCol).append('@').append(nav.nodeLevel(node))
                .append(": ");
        for (int i = 0; i < nav.degree(node); i++) {
            int target = nav.edgeTarget(node, i);
            out.append(nav.edgeKind(node, i)).append("->col")
                    .append(nav.nodeCol(target) - worldCol0)
                    .append('@').append(nav.nodeLevel(target)).append(' ');
        }
        out.append('\n');
        return out.toString();
    }

    public static void main(String[] args) {
        int seed = args.length > 0 ? Integer.parseInt(args[0]) : GameConstants.DEFAULT_SEED;
        int section = args.length > 1 ? Integer.parseInt(args[1]) : 0;
        int col = args.length > 2 ? Integer.parseInt(args[2]) : Section.COLS / 2;
        World world = World.generate(seed);
        world.focus(section);
        System.out.print(render(world, section, col));
    }
}
