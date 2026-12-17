package com.coop.platformer.sim;

import com.coop.platformer.GameConstants;

/**
 * Pure combat math: armor/penetration, splash falloff, DoT, melee sectors and
 * tile line-of-sight with cover.  No mutable state — every method derives its
 * answer from its inputs, so each formula is covered by a unit test instead of
 * being buried in the tick loop.
 *
 * <p>Coordinate convention matches the rest of the engine: positions are
 * subpixels, {@code y} grows up, and a tile row {@code r} covers
 * {@code [r*TILE_SUB, (r+1)*TILE_SUB)}.  A segment is a straight line from a
 * muzzle to a target point expressed in subpixels.
 */
public final class Combat {
    private static final int TILE_SUB = GameConstants.TILE_PX * GameConstants.SUBPIXELS_PER_PIXEL;

    private Combat() {
    }

    /**
     * Armor mitigation: raw damage reduced proportionally to the target's armor
     * rating, capped at {@code ARMOR_MITIGATION_PERMILLE} for a fully armored
     * body.  {@code armorPermille} is 0..1000.
     */
    public static int armorDamage(int raw, int armorPermille) {
        if (raw <= 0) {
            return 0;
        }
        int mitigation = Math.max(0, Math.min(1000, armorPermille))
                * GameConstants.ARMOR_MITIGATION_PERMILLE / 1000;
        return Math.max(0, raw * (1000 - mitigation) / 1000);
    }

    /**
     * Penetration cost of a body for a projectile's reserve {@code P}.  An
     * unarmored body costs 1; a fully armored body costs 3, so a projectile
     * with a finite reserve is quenched faster by armored targets (the
     * contract's "accelerated quenching").
     */
    public static int penetrationCost(int armorPermille) {
        return 1 + 2 * Math.max(0, Math.min(1000, armorPermille)) / 1000;
    }

    /** Linear splash falloff: full at the centre, zero at {@code radiusSub}. */
    public static int splashDamage(int centreX, int centreY, int targetX, int targetY,
                                   int radiusSub, int maxDamage) {
        if (radiusSub <= 0) {
            return 0;
        }
        long dx = (long) targetX - centreX;
        long dy = (long) targetY - centreY;
        long dist = (long) Math.sqrt(dx * dx + dy * dy);
        if (dist >= radiusSub) {
            return 0;
        }
        return Math.max(0, maxDamage * (radiusSub - (int) dist) / radiusSub);
    }

    /**
     * Total damage over a damage-over-time burn: {@code ticks} applications of
     * {@code perTick}, each already armor-mitigated once at application time.
     */
    public static int dotTotal(int perTick, int ticks) {
        return Math.max(0, perTick) * Math.max(0, ticks);
    }

    /**
     * Knock-back distance in subpixels for an impact of {@code damage} on a
     * body of {@code massGrams}: heavier bodies are pushed less.  Clamped to a
     * few tiles so a shove can neither teleport through a wall nor pin a body
     * inside one.
     */
    public static int knockbackSub(int damage, int massGrams, int maxSub) {
        if (damage <= 0 || massGrams <= 0) {
            return 0;
        }
        int tiles = 1 + Math.min(3, damage / 10);
        int byMass = tiles * GameConstants.TILE_PX * GameConstants.SUBPIXELS_PER_PIXEL
                * GameConstants.BASE_MASS_GRAMS / massGrams;
        return Math.max(0, Math.min(maxSub, byMass));
    }

    /**
     * True when a target centre is inside the melee sector: within range and
     * within {@code halfMilliRad} of the attacker's facing axis.  The sector
     * is symmetric about the facing axis, so a target directly in front at any
     * height in range hits, and one behind the attacker never does.
     */
    public static boolean sectorHits(int ax, int ay, int facing, int tx, int ty,
                                     int rangeSub, int halfMilliRad) {
        long dx = (long) tx - ax;
        long dy = (long) ty - ay;
        long distSq = dx * dx + dy * dy;
        long rangeSq = (long) rangeSub * rangeSub;
        if (distSq > rangeSq) {
            return false;
        }
        if (distSq == 0) {
            return true;
        }
        // Must be in front: dx points along the facing axis.
        if (facing > 0 && dx <= 0) {
            return false;
        }
        if (facing < 0 && dx >= 0) {
            return false;
        }
        // |dy| / |dx| <= tan(half), compared in thousandths to stay in ints.
        long tan = tanMilliRad(halfMilliRad);
        return Math.abs(dy) * 1000 <= Math.abs(dx) * tan;
    }

    private static long tanMilliRad(int halfMilliRad) {
        double rad = halfMilliRad / 1000.0;
        return (long) (Math.tan(rad) * 1000);
    }

    /**
     * True when a defender's frontal shield blocks an attack from the attacker's
     * side: the attacker must be on the same side as the defender's facing.
     */
    public static boolean frontalBlock(int attackerX, int defenderX, int defenderFacing) {
        if (defenderFacing == 0) {
            return false;
        }
        int side = Integer.signum(attackerX - defenderX);
        return side != 0 && side == defenderFacing;
    }

    /**
     * Tile line-of-sight.  Visits every tile a straight segment from
     * {@code (x0,y0)} to {@code (x1,y1)} crosses (subpixels) and reports the
     * first blocking tile via {@code hit} (length 2, subpixel impact point).
     *
     * <p>Cover is geometric: a segment that passes above a tile's top surface
     * does not intersect its box, so a high muzzle clears a low wall while a
     * low one does not.  One-way tiles block only a descent onto their top
     * face, matching their support behaviour.
     *
     * @param oneWayBlocks true to treat one-way tiles as ceilings for a
     *                     downward-moving ray (a projectile falling onto a
     *                     platform), false to let a ray pass them.
     * @return true when the segment is stopped by a solid tile.
     */
    public static boolean lineHitsSolid(World world, int x0, int y0, int x1, int y1,
                                        boolean oneWayBlocks, int[] hit) {
        int col = Math.floorDiv(x0, TILE_SUB);
        int row = Math.floorDiv(y0, TILE_SUB);
        int endCol = Math.floorDiv(x1, TILE_SUB);
        int endRow = Math.floorDiv(y1, TILE_SUB);
        int stepX = Integer.compare(endCol, col);
        int stepY = Integer.compare(endRow, row);

        float dx = x1 - x0;
        float dy = y1 - y0;
        float ux = dx / TILE_SUB;
        float uy = dy / TILE_SUB;

        float tMaxX;
        float tDeltaX = Float.POSITIVE_INFINITY;
        float tMaxY;
        float tDeltaY = Float.POSITIVE_INFINITY;
        if (ux != 0) {
            tDeltaX = 1f / Math.abs(ux);
            float fracX = (x0 % TILE_SUB) / (float) TILE_SUB;
            tMaxX = stepX > 0 ? (1 - fracX) / Math.abs(ux) : fracX / Math.abs(ux);
        } else {
            tMaxX = Float.POSITIVE_INFINITY;
        }
        if (uy != 0) {
            tDeltaY = 1f / Math.abs(uy);
            float fracY = (y0 % TILE_SUB) / (float) TILE_SUB;
            tMaxY = stepY > 0 ? (1 - fracY) / Math.abs(uy) : fracY / Math.abs(uy);
        } else {
            tMaxY = Float.POSITIVE_INFINITY;
        }

        while (true) {
            byte tile = world.tile(col, row);
            if (tile == Section.SOLID || tile == Section.BREAKABLE || tile == Section.RIPPABLE) {
                impactPoint(hit, x0, y0, x1, y1, col, row);
                return true;
            }
            if (oneWayBlocks && tile == Section.ONE_WAY && dy < 0) {
                impactPoint(hit, x0, y0, x1, y1, col, row);
                return true;
            }
            if (col == endCol && row == endRow) {
                return false;
            }
            if (tMaxX < tMaxY) {
                tMaxX += tDeltaX;
                col += stepX;
            } else if (tMaxY < tMaxX) {
                tMaxY += tDeltaY;
                row += stepY;
            } else {
                tMaxX += tDeltaX;
                tMaxY += tDeltaY;
                col += stepX;
                row += stepY;
            }
        }
    }

    /** Fills {@code hit} with the segment's entry point into a tile cell. */
    static void impactPoint(int[] hit, int x0, int y0, int x1, int y1, int col, int row) {
        int ax = col * TILE_SUB;
        int ay = row * TILE_SUB;
        int dx = x1 - x0;
        int dy = y1 - y0;
        double tMin = 0;
        double tMax = 1;
        // x slab
        if (dx != 0) {
            double t1 = (ax - x0) / (double) dx;
            double t2 = (ax + TILE_SUB - x0) / (double) dx;
            if (t1 > t2) {
                double tmp = t1;
                t1 = t2;
                t2 = tmp;
            }
            tMin = Math.max(tMin, t1);
            tMax = Math.min(tMax, t2);
        } else if (x0 < ax || x0 > ax + TILE_SUB) {
            hit[0] = x1;
            hit[1] = y1;
            return;
        }
        // y slab
        if (dy != 0) {
            double t1 = (ay - y0) / (double) dy;
            double t2 = (ay + TILE_SUB - y0) / (double) dy;
            if (t1 > t2) {
                double tmp = t1;
                t1 = t2;
                t2 = tmp;
            }
            tMin = Math.max(tMin, t1);
            tMax = Math.min(tMax, t2);
        } else if (y0 < ay || y0 > ay + TILE_SUB) {
            hit[0] = x1;
            hit[1] = y1;
            return;
        }
        double t = (tMin + tMax) / 2;
        hit[0] = x0 + (int) Math.round(dx * t);
        hit[1] = y0 + (int) Math.round(dy * t);
    }
}