package com.coop.platformer.sim;

import com.coop.platformer.GameConstants;

/**
 * Built-in enemy unit blueprints.  The Stage 6 wave config names races and
 * roles; this registry is the only place that turns a (race, role) pair into a
 * template.  Role behaviour is shared across races — a melee elite moves and
 * strikes like every other melee body — and the race only varies stats, body
 * profile and the mobility class it may walk.
 *
 * <p>Body boxes mirror the Stage 6 reference sheets: a two-tile role is a
 * 54 px tall body on a 32 px canvas, a three-tile role is 86 px.  These are
 * close to the player hitbox so the AI reads the same world.
 */
public final class EnemyTemplates {
    private static final int SUB = GameConstants.SUBPIXELS_PER_PIXEL;

    private EnemyTemplates() {
    }

    /** Template for a race + role pair, or null when the combo is unknown. */
    public static EnemyTemplate of(int raceIndex, int roleIndex) {
        String race = GameConstants.RACES[raceIndex];
        String role = GameConstants.ROLES[roleIndex];
        switch (role) {
            case "runner":
                return runner(race);
            case "melee":
                return melee(race);
            case "shooter":
                return shooter(race);
            case "flyer":
                return flyer(race);
            case "shield":
                return shield(race);
            case "heavy":
                return heavy(race);
            default:
                return null;
        }
    }

    private static EnemyTemplate runner(String race) {
        return new EnemyTemplate(
                raceIndex(race), roleIndex("runner"), EnemyBehavior.MELEE, Mobility.LIGHT,
                24 * SUB / 2, 54 * SUB, 35, 950, 9, 200, 40,
                null, 0, 0, 0, 20);
    }

    private static EnemyTemplate melee(String race) {
        return new EnemyTemplate(
                raceIndex(race), roleIndex("melee"), EnemyBehavior.MELEE, Mobility.LIGHT,
                24 * SUB / 2, 54 * SUB, 45, 650, 14, 160, 44,
                null, 0, 0, 60, 20);
    }

    private static EnemyTemplate shooter(String race) {
        int[] projectiles = {WeaponProfile.TYPE_PLASMA, WeaponProfile.TYPE_LASER,
                WeaponProfile.TYPE_BULLET};
        return new EnemyTemplate(
                raceIndex(race), roleIndex("shooter"), EnemyBehavior.RANGED, Mobility.LIGHT,
                24 * SUB / 2, 54 * SUB, 30, 600, 8, 220, 0,
                projectiles, 6, GameConstants.TICK_HZ * 10 / 12, 0, 30);
    }

    private static EnemyTemplate flyer(String race) {
        return new EnemyTemplate(
                raceIndex(race), roleIndex("flyer"), EnemyBehavior.MELEE, Mobility.SWARM,
                24 * SUB / 2, 54 * SUB, 28, 800, 7, 180, 36,
                null, 0, 0, 0, 20);
    }

    private static EnemyTemplate shield(String race) {
        return new EnemyTemplate(
                raceIndex(race), roleIndex("shield"), EnemyBehavior.MELEE, Mobility.HEAVY,
                28 * SUB / 2, 80 * SUB, 40, 550, 10, 180, 40,
                null, 0, 0, 80, 24);
    }

    private static EnemyTemplate heavy(String race) {
        return new EnemyTemplate(
                raceIndex(race), roleIndex("heavy"), EnemyBehavior.MELEE, Mobility.HEAVY,
                28 * SUB / 2, 80 * SUB, 80, 350, 18, 140, 48,
                null, 0, 0, 140, 24);
    }

    private static int raceIndex(String race) {
        int i = indexOf(GameConstants.RACES, race);
        if (i < 0) {
            throw new IllegalArgumentException("unknown race " + race);
        }
        return i;
    }

    private static int roleIndex(String role) {
        int i = indexOf(GameConstants.ROLES, role);
        if (i < 0) {
            throw new IllegalArgumentException("unknown role " + role);
        }
        return i;
    }

    private static int indexOf(String[] array, String value) {
        for (int i = 0; i < array.length; i++) {
            if (array[i].equals(value)) {
                return i;
            }
        }
        return -1;
    }
}