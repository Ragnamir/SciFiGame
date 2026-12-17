package com.coop.platformer.sim;

/**
 * Role behaviour of an enemy unit, independent of its race.  Every race maps
 * its units onto one of these classes, so the AI is written once per role and
 * a race only supplies stats.
 *
 * <p>The two Stage 6 roles: a {@code MELEE} closes ground and strikes in a
 * front sector; a {@code RANGED} keeps distance and fires through open lines
 * of sight.  No behaviour is derived from a race id.
 */
public enum EnemyBehavior {
    MELEE,
    RANGED;

    /** Behaviour for a role id from the content contract. */
    public static EnemyBehavior of(String roleId) {
        switch (roleId) {
            case "runner":
            case "melee":
            case "shield":
            case "heavy":
            case "flyer":
                return MELEE;
            case "shooter":
                return RANGED;
            default:
                throw new IllegalArgumentException("unknown enemy role " + roleId);
        }
    }
}