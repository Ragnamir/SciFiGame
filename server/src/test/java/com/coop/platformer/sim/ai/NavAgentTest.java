package com.coop.platformer.sim.ai;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.coop.platformer.GameConstants;
import com.coop.platformer.sim.EdgeKind;
import com.coop.platformer.sim.Mobility;
import com.coop.platformer.sim.NavGraph;
import com.coop.platformer.sim.Section;
import com.coop.platformer.sim.World;
import org.junit.jupiter.api.Test;

/**
 * Stage 2 AI acceptance: an agent crosses only the edges its mobility allows.
 *
 * <p>The negative cases are the point.  A pathfinder that hands a heavy body a
 * route through a one-tile passage is the bug this stage exists to prevent, so
 * the passage test drives the agent and checks it never enters the lane.
 */
class NavAgentTest {
    private static final int TILE_SUB = GameConstants.TILE_PX * GameConstants.SUBPIXELS_PER_PIXEL;

    @Test
    void lightAgentWalksItsPlannedPath() {
        for (int seed = 0; seed < 40; seed++) {
            World world = World.generate(seed);
            world.focus(0);
            NavGraph nav = world.nav();
            int startCol = World.worldCol(0, 1);
            int goalCol = World.worldCol(0, Section.COLS - 2);
            int start = topNode(nav, startCol);
            int goal = topNode(nav, goalCol);
            if (start == NavGraph.NO_NODE || goal == NavGraph.NO_NODE) {
                continue;
            }
            NavAgent agent = new NavAgent(Mobility.LIGHT);
            agent.placeAt(startCol, nav.nodeLevel(start));
            assertTrue(agent.follow(nav, goal), "seed " + seed + ": " + agent.blockedReason());
            for (int tick = 0; tick < 1200 && agent.hasPath(); tick++) {
                agent.step(world, nav);
            }
            assertFalse(agent.hasPath(), "seed " + seed + ": agent stalled on its path");
            assertEquals(goalCol, Math.floorDiv(agent.posX, TILE_SUB),
                    "seed " + seed + ": agent stopped short of the goal column");
        }
    }

    @Test
    void heavyAgentNeverEntersTheOneTileLane() {
        boolean exercised = false;
        for (int seed = 0; seed < 300 && !exercised; seed++) {
            Section section = Section.generate(seed, 0);
            if (!section.hasCorridor()) {
                continue;
            }
            World world = World.generate(seed);
            world.focus(0);
            NavGraph nav = world.nav();
            int laneCol = section.corridorCol0();
            int startCol = World.worldCol(0, laneCol - 2);
            int goalCol = World.worldCol(0, section.corridorCol1() + 2);
            int start = topNode(nav, startCol);
            int goal = topNode(nav, goalCol);
            if (start == NavGraph.NO_NODE || goal == NavGraph.NO_NODE) {
                continue;
            }
            exercised = true;

            NavAgent heavy = new NavAgent(Mobility.HEAVY);
            heavy.placeAt(startCol, nav.nodeLevel(start));
            if (heavy.follow(nav, goal)) {
                for (int tick = 0; tick < 1500 && heavy.hasPath(); tick++) {
                    heavy.step(world, nav);
                    assertFalse(heavy.lastEdge() == EdgeKind.SWARM_ONLY,
                            "heavy crossed a swarm-only edge at seed " + seed);
                }
            }

            NavAgent swarm = new NavAgent(Mobility.SWARM);
            swarm.placeAt(startCol, nav.nodeLevel(start));
            assertTrue(swarm.follow(nav, goal), "a swarm body should plan through the lane");
            for (int tick = 0; tick < 1500 && swarm.hasPath(); tick++) {
                swarm.step(world, nav);
            }
            assertFalse(swarm.hasPath(), "the swarm agent did not finish its path");
        }
        assertTrue(exercised, "no seed in the sweep produced a one-tile passage");
    }

    @Test
    void agentDropsAPathWhoseEdgeDisappeared() {
        World world = World.generate(4);
        world.focus(0);
        NavGraph nav = world.nav();
        int fromCol = World.worldCol(0, 5);
        int toCol = World.worldCol(0, 6);
        int from = nav.lowestNode(fromCol);
        int to = nav.lowestNode(toCol);
        assertTrue(from != NavGraph.NO_NODE);
        assertTrue(to != NavGraph.NO_NODE);

        NavAgent agent = new NavAgent(Mobility.LIGHT);
        agent.placeAt(fromCol, nav.nodeLevel(from));
        assertTrue(agent.follow(nav, to));

        // Remove the tile the destination node stands on.  The surface is gone
        // (the body would fall to the ground below), so the planned edge is void.
        world.setTile(toCol, nav.nodeLevel(to) - 1, Section.AIR);
        assertFalse(nav.exists(to), "the destination node must be gone");
        agent.step(world, nav);
        assertFalse(agent.hasPath(), "an agent must drop a path whose edge disappeared");
    }

    @Test
    void noMobilityEverCrossesAnEdgeItForbids() {
        for (int seed = 0; seed < 60; seed++) {
            World world = World.generate(seed);
            world.focus(0);
            NavGraph nav = world.nav();
            int goalCol = World.worldCol(0, Section.COLS - 2);
            int goal = topNode(nav, goalCol);
            int startCol = World.worldCol(0, 1);
            int start = topNode(nav, startCol);
            if (start == NavGraph.NO_NODE || goal == NavGraph.NO_NODE) {
                continue;
            }
            for (Mobility mobility : Mobility.values()) {
                NavAgent agent = new NavAgent(mobility);
                agent.placeAt(startCol, nav.nodeLevel(start));
                if (!agent.follow(nav, goal)) {
                    continue;
                }
                EdgeKind previous = null;
                for (int tick = 0; tick < 1500 && agent.hasPath(); tick++) {
                    agent.step(world, nav);
                    EdgeKind crossed = agent.lastEdge();
                    if (crossed != null && crossed != previous) {
                        assertTrue(mobility.allows(crossed),
                                mobility + " crossed forbidden edge " + crossed
                                        + " at seed " + seed);
                        previous = crossed;
                    }
                }
            }
        }
    }

    @Test
    void aLivePathIsReusedWhileTheGoalHolds() {
        World world = World.generate(8);
        world.focus(0);
        NavGraph nav = world.nav();
        int startCol = World.worldCol(0, 1);
        int start = nav.lowestNode(startCol);
        int goal = nav.lowestNode(World.worldCol(0, 20));
        assertTrue(start != NavGraph.NO_NODE);
        assertTrue(goal != NavGraph.NO_NODE);
        NavAgent agent = new NavAgent(Mobility.LIGHT);
        agent.placeAt(startCol, nav.nodeLevel(start));
        assertTrue(agent.follow(nav, goal));
        int remaining = agent.remainingNodes();
        assertTrue(agent.follow(nav, goal));
        assertEquals(remaining, agent.remainingNodes(), "a live path must be reused");
    }

    @Test
    void anUnreachableGoalIsRefusedAndNamedInsteadOfWalkedAt() {
        // A goal under a one-tile ceiling: the heavy body must refuse the plan
        // and name the blocking edge instead of setting off and stalling.
        World world = World.generate(31);
        world.focus(0);
        int goalCol = World.worldCol(0, 20);
        world.setTile(goalCol, Section.GROUND_ROW + 2, Section.SOLID);
        NavGraph nav = world.nav();
        int startCol = World.worldCol(0, 14);
        int start = nav.lowestNode(startCol);
        int goal = nav.nodeAt(goalCol, 0);
        assertTrue(start != NavGraph.NO_NODE && goal != NavGraph.NO_NODE);
        assertEquals(1, nav.nodeHeadroom(goal), "the ceiling must leave one tile");
        assertNull(nav.path(start, goal, Mobility.HEAVY), "a heavy body does not fit there");

        NavAgent heavy = new NavAgent(Mobility.HEAVY);
        heavy.placeAt(startCol, nav.nodeLevel(start));
        int x0 = heavy.posX;
        assertFalse(heavy.follow(nav, goal), "a heavy body must refuse this goal");
        assertFalse(heavy.hasPath(), "a refused goal must leave no path");
        assertTrue(heavy.blockedReason().contains("SWARM_ONLY")
                        || heavy.blockedReason().contains("headroom"),
                "the refusal must name the blocking edge, was: " + heavy.blockedReason());
        for (int tick = 0; tick < 30; tick++) {
            heavy.step(world, nav);
        }
        assertEquals(x0, heavy.posX, "a body with no path must not wander toward the goal");
    }

    @Test
    void aGoalAboveTheJumpArcIsGeometricallyUnreachable() {
        World world = World.generate(31);
        world.focus(0);
        int pillar = World.worldCol(0, 20);
        for (int row = Section.GROUND_ROW + 1; row <= Section.GROUND_ROW + 7; row++) {
            world.setTile(pillar, row, Section.SOLID);
        }
        NavGraph nav = world.nav();
        int startCol = World.worldCol(0, 14);
        int start = nav.lowestNode(startCol);
        int shelf = nav.nodeAt(pillar, Section.GROUND_ROW + 8);
        assertTrue(start != NavGraph.NO_NODE && shelf != NavGraph.NO_NODE);

        NavAgent light = new NavAgent(Mobility.LIGHT);
        light.placeAt(startCol, nav.nodeLevel(start));
        assertFalse(light.follow(nav, shelf), "an eight-tile shelf must not be a jump target");
        assertTrue(light.blockedReason().contains("no geometric route"),
                "an out-of-reach shelf has no route at all, was: " + light.blockedReason());
    }

    /** Ground-level node of a column (a pit floor counts), or {@link NavGraph#NO_NODE}. */
    private static int topNode(NavGraph nav, int col) {
        return nav.lowestNode(col);
    }
}
