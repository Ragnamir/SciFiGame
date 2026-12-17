package com.coop.platformer.sim;

/**
 * Traversal kind of one navigation edge.  The set is fixed by the Stage 2
 * contract: {@code none}, {@code climb}, {@code swarm_only}, {@code jump},
 * {@code teleport}, {@code break}, {@code rip}.
 *
 * <p>The ordinal is the byte form, so the declaration order is part of the
 * contract.
 */
public enum EdgeKind {
    /** Walk along a surface, or drop off one. */
    NONE,
    /** Step up one or two tiles; no jump needed. */
    CLIMB,
    /** A one-tile-high passage: only a swarm-sized body fits. */
    SWARM_ONLY,
    /** Jump up to three tiles, or across a small gap. */
    JUMP,
    /** Blink to a known point (terminator). */
    TELEPORT,
    /** Smash a destructible barrier (mech). */
    BREAK,
    /** Tear through a wall or ceiling (xenos). */
    RIP;

    private static final EdgeKind[] VALUES = values();

    public static EdgeKind of(byte code) {
        return VALUES[code];
    }

    public byte code() {
        return (byte) ordinal();
    }
}
