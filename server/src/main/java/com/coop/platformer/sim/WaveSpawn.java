package com.coop.platformer.sim;

/**
 * One unit of a configured test wave: a race + role pair to spawn at a tick.
 * The config loader (outside the tick path, in the content package) parses the
 * wave file into an array of these, so the simulation never touches JSON.
 */
public final class WaveSpawn {
    /** Tick counter at which this unit should enter. */
    public final int atTick;
    public final int raceIndex;
    public final int roleIndex;
    /** World pixels; 0 means "pick a reachable point near the players". */
    public final int xPx;
    public final int yPx;

    public WaveSpawn(int atTick, int raceIndex, int roleIndex, int xPx, int yPx) {
        this.atTick = atTick;
        this.raceIndex = raceIndex;
        this.roleIndex = roleIndex;
        this.xPx = xPx;
        this.yPx = yPx;
    }
}