package com.coop.platformer.sim;

import com.coop.platformer.GameConstants;
import com.coop.platformer.sim.ai.NavAgent;

/**
 * Stateless enemy brain: one tick of a hostile unit's behaviour.  The body is
 * a {@link Hostile}; the brain reads its template stats, picks a target player,
 * moves along the {@link NavGraph} and attacks with the role's weapon.
 *
 * <p>Like the rest of the hot loop this allocates nothing: every query reuses
 * the simulation's scratch arrays and the {@link Hostile#ai} agent's own path
 * buffer.
 *
 * <p>Behaviours:
 * <ul>
 *   <li>{@link EnemyBehavior#MELEE} — chase the nearest visible player and
 *       strike in a front sector once in range.</li>
 *   <li>{@link EnemyBehavior#RANGED} — keep a firing distance, advance only
 *       while the line is blocked, retreat when a player closes, and shoot
 *       only through a clear line of sight (the "shooter takes a position
 *       behind the melee" screening rule).</li>
 * </ul>
 */
final class EnemyBrain {
    private static final int SUB = GameConstants.SUBPIXELS_PER_PIXEL;
    private static final int TILE_SUB = GameConstants.TILE_PX * SUB;
    private static final int MELEE_ARC_MILLI_RAD = GameConstants.MELEE_ARC_MILLI_RAD;
    private static final int FLOOR_Y = Section.MIN_LEVEL * TILE_SUB;

    private EnemyBrain() {
    }

    /**
     * Advances one hostile's AI tick.  {@code hit} is a 2-slot scratch for the
     * line-of-sight query.
     */
    static void tick(Simulation sim, Hostile h, int[] hit) {
        h.sim = sim;
        if (h.ai == null) {
            return;
        }
        if (h.attackCooldown > 0) {
            h.attackCooldown--;
        }
        if (h.fireCooldown > 0) {
            h.fireCooldown--;
        }
        if (h.repathCooldown > 0) {
            h.repathCooldown--;
        }
        int target = acquireTarget(sim, h, hit);
        h.targetSlot = target;
        if (target < 0) {
            // No player in range: hold position on the nav graph.
            return;
        }
        PlayerState p = sim.player(target);
        if (h.behavior == EnemyBehavior.RANGED) {
            rangedTick(sim, h, p, hit);
        } else {
            meleeTick(sim, h, p, hit);
        }
    }

    /** Nearest active player within detect range, with line of sight. */
    private static int acquireTarget(Simulation sim, Hostile h, int[] hit) {
        int best = -1;
        long bestDist = Long.MAX_VALUE;
        int detectSub = h.detectRangePx * SUB;
        for (int slot = 0; slot < GameConstants.MAX_PLAYERS; slot++) {
            PlayerState p = sim.player(slot);
            if (!p.active || p.state != PlayerState.STATE_ALIVE) {
                continue;
            }
            long dx = p.posX - h.posX;
            long dy = (p.posY + p.crouchHeightSub / 2) - (h.posY + h.heightSub / 2);
            long distSq = dx * dx + dy * dy;
            if (distSq > (long) detectSub * detectSub) {
                continue;
            }
            if (distSq >= bestDist) {
                continue;
            }
            // The line must be clear to count as a target: a shooter never
            // opens fire through a wall, and a melee unit gives up a target it
            // cannot see rather than milling against the obstruction.
            if (Combat.lineHitsSolid(sim.world(), centreX(h), centreY(h),
                    p.posX, p.posY + p.crouchHeightSub / 2, false, hit)) {
                continue;
            }
            best = slot;
            bestDist = distSq;
        }
        return best;
    }

    private static void meleeTick(Simulation sim, Hostile h, PlayerState p, int[] hit) {
        int rangeSub = h.attackRangePx * SUB;
        int centreY = centreY(h);
        boolean inSector = Combat.sectorHits(centreX(h), centreY, h.facing,
                p.posX, p.posY + p.crouchHeightSub / 2, rangeSub, MELEE_ARC_MILLI_RAD);
        if (inSector) {
            if (h.attackCooldown <= 0) {
                h.attackCooldown = strikeCooldown(h);
                sim.damagePlayer(targetOf(p), h.damage, centreX(h), centreY,
                        h.facing, 2, h.entityId);
            }
            // In range: face the target and hold ground (the "melee leads"
            // screen is enforced by the shooter refusing to close).
            h.facing = Integer.signum(p.posX - h.posX);
            return;
        }
        moveTowardTarget(sim, h, p, false);
    }

    private static void rangedTick(Simulation sim, Hostile h, PlayerState p, int[] hit) {
        int dx = p.posX - h.posX;
        int dist = Math.abs(dx);
        int fireRangeSub = h.detectRangePx * SUB;
        int minRangeSub = Math.max(h.attackRangePx, 60) * SUB;
        boolean clear = !Combat.lineHitsSolid(sim.world(), centreX(h), centreY(h),
                p.posX, p.posY + p.crouchHeightSub / 2, false, hit);
        if (clear && dist <= fireRangeSub && dist >= minRangeSub) {
            // In the firing band with an open line: hold and shoot.
            h.facing = Integer.signum(dx);
            if (h.fireCooldown <= 0) {
                h.fireCooldown = h.fireIntervalTicks;
                sim.spawnEnemyProjectile(h, p);
            }
            return;
        }
        if (clear && dist < minRangeSub) {
            // A player closed the gap: back away, never into a wall.
            h.facing = Integer.signum(dx);
            h.ai.moveRaw(sim.world(), -h.facing, false);
            syncBody(h);
            return;
        }
        // Line blocked or target beyond the band: advance along the path to
        // regain a firing position, the same route a melee unit would take.
        moveTowardTarget(sim, h, p, true);
    }

    /** Moves the body toward the target's column, pathing or raw. */
    private static void moveTowardTarget(Simulation sim, Hostile h, PlayerState p,
                                         boolean ranged) {
        NavGraph nav = sim.world().nav();
        syncAgent(h);
        NavAgent ai = h.ai;
        int col = Math.floorDiv(p.posX, TILE_SUB);
        int level = Math.floorDiv(p.posY, TILE_SUB);
        int goal = nav.nodeAt(col, level);
        if (goal == NavGraph.NO_NODE) {
            goal = nav.nodeNear(col, p.posY);
        }
        if (goal == NavGraph.NO_NODE) {
            // No navigation surface under the player; edge toward it raw.
            h.facing = Integer.signum(p.posX - h.posX);
            ai.moveRaw(sim.world(), h.facing, false);
            syncBody(h);
            return;
        }
        if (h.repathCooldown <= 0) {
            if (!ai.hasPath() || ai.goalNode() != goal) {
                if (ai.follow(nav, goal)) {
                    h.repathCooldown = 0;
                } else {
                    h.repathCooldown = pathRetryTicks(h);
                }
            }
        }
        if (ai.hasPath()) {
            ai.step(sim.world(), nav);
        } else if (h.repathCooldown <= 0) {
            int d = Integer.signum(p.posX - h.posX);
            h.facing = d;
            ai.moveRaw(sim.world(), d, false);
        }
        syncBody(h);
    }

    private static void syncAgent(Hostile h) {
        NavAgent ai = h.ai;
        ai.posX = h.posX;
        ai.posY = h.posY;
        ai.facing = h.facing;
        ai.grounded = h.posY == FLOOR_Y || groundedGuess(h);
    }

    private static void syncBody(Hostile h) {
        NavAgent ai = h.ai;
        h.posX = ai.posX;
        h.posY = ai.posY;
        h.velX = ai.velX;
        h.velY = ai.velY;
        h.facing = ai.facing;
    }

    /** Cheap ground guess: standing on a navigation surface. */
    private static boolean groundedGuess(Hostile h) {
        return h.posY % TILE_SUB == 0;
    }

    private static int centreX(Hostile h) {
        return h.posX;
    }

    private static int centreY(Hostile h) {
        return h.posY + h.heightSub / 2;
    }

    private static int targetOf(PlayerState p) {
        return p.slot;
    }

    private static int strikeCooldown(Hostile h) {
        return Math.max(1, GameConstants.TICK_HZ * 15 / 10 / Math.max(1, h.damage / 2));
    }

    private static int pathRetryTicks(Hostile h) {
        return Math.max(10, GameConstants.TICK_HZ / 3);
    }
}