package com.coop.platformer.sim;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.coop.platformer.GameConstants;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

/**
 * Unit tests for the hostile spatial grid: nearest-radius queries, swept-ray
 * lookups and the circle visitor.  These pin the data structure the Stage 5
 * load bench relies on, so a regression here shows up as a pairwise fallback
 * rather than a miss.
 */
class SpatialHashTest {
    private static final int SUB = GameConstants.SUBPIXELS_PER_PIXEL;

    private SpatialHash grid;
    private Hostile[] hostiles;

    @BeforeEach
    void setUp() {
        grid = new SpatialHash();
        // Grid origin at world (0, 0) in subpixels.
        grid.setOrigin(0, 0);
        hostiles = new Hostile[8];
        for (int i = 0; i < hostiles.length; i++) {
            hostiles[i] = new Hostile();
            hostiles[i].reset();
            hostiles[i].poolIndex = i;
        }
    }

    private Hostile body(int index, int xPx, int yPx, int halfWidthPx, int heightPx) {
        Hostile h = hostiles[index];
        h.state = Hostile.STATE_ALIVE;
        h.posX = xPx * SUB;
        h.posY = yPx * SUB;
        h.halfWidthSub = halfWidthPx * SUB;
        h.heightSub = heightPx * SUB;
        return h;
    }

    @Test
    void nearestAliveFindsTheClosestBodyInRadius() {
        body(0, 100, 100, 5, 20);
        body(1, 140, 100, 5, 20); // 40 px away, still inside a 60 px radius
        body(2, 300, 100, 5, 20); // outside
        grid.rebuild(hostiles, 3);

        assertEquals(0, grid.nearestAlive(100 * SUB, 100 * SUB, 60 * SUB, hostiles));
        assertEquals(1, grid.nearestAlive(180 * SUB, 100 * SUB, 60 * SUB, hostiles));
        // A radius that touches nothing returns -1.
        assertEquals(-1, grid.nearestAlive(0, 0, 10 * SUB, hostiles));
    }

    @Test
    void deadBodiesAreInvisibleToQueries() throws Exception {
        Hostile h = body(0, 100, 100, 5, 20);
        grid.rebuild(hostiles, 1);
        assertEquals(0, grid.nearestAlive(100 * SUB, 100 * SUB, 10 * SUB, hostiles));
        // Mark it a corpse: it must vanish from the grid.
        h.state = Hostile.STATE_CORPSE;
        grid.rebuild(hostiles, 1);
        assertEquals(-1, grid.nearestAlive(100 * SUB, 100 * SUB, 10 * SUB, hostiles));
    }

    @Test
    void queryRayReturnsTheEntryParameterAndNearestBody() {
        // Two bodies in a horizontal line; the ray from the left must hit the
        // nearer first with a smaller parameter.
        body(0, 100, 100, 5, 20);  // x 95..105
        body(1, 140, 100, 5, 20);  // x 135..145
        grid.rebuild(hostiles, 2);

        long[] t = new long[1];
        int hit = grid.queryRay(0, 110 * SUB, 200 * SUB, 110 * SUB, hostiles, t);
        assertEquals(0, hit, "the ray must hit the nearer body first");
        long t0 = t[0];

        // A query placed between them hits only the far body.
        t[0] = Long.MAX_VALUE;
        int hit2 = grid.queryRay(120 * SUB, 110 * SUB, 200 * SUB, 110 * SUB, hostiles, t);
        assertEquals(1, hit2, "ray starting past the near body must hit the far one");
        assertTrue(t[0] < t0, "the far body's entry parameter must be larger");
    }

    @Test
    void queryRayMissesWhenThePathClearsAllBodies() {
        body(0, 100, 100, 5, 20);
        grid.rebuild(hostiles, 1);
        long[] t = new long[1];
        // A ray 200 px above the body.
        assertEquals(-1, grid.queryRay(0, 400 * SUB, 200 * SUB, 400 * SUB, hostiles, t));
    }

    @Test
    void queryCircleVisitsOnlyBodiesInsideTheBlastRadius() {
        body(0, 100, 100, 5, 20);
        body(1, 130, 100, 5, 20); // 30 px away, inside 40 px blast
        body(2, 300, 100, 5, 20); // outside
        grid.rebuild(hostiles, 3);

        final boolean[] visited = new boolean[8];
        final int[] count = new int[1];
        grid.queryCircle(100 * SUB, 100 * SUB, 40 * SUB, hostiles,
                (i, h) -> {
                    visited[i] = true;
                    count[0]++;
                });
        assertEquals(2, count[0], "both near bodies must be visited");
        assertTrue(visited[0] && visited[1], "the two near bodies must be visited");
        assertTrue(!visited[2], "the far body must stay outside the blast");
    }
}