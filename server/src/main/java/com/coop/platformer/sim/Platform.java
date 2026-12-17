package com.coop.platformer.sim;

/**
 * Axis-aligned rectangle derived from merged tiles.  {@code y} is the top
 * surface and height grows downward, so a body lands on {@code y}.  A one-way
 * platform only stops a falling body, never a rising or walking one.
 */
public record Platform(int x, int y, int width, int height, boolean oneWay) {
    public int right() {
        return x + width;
    }

    public boolean spansX(int px) {
        return px >= x && px <= x + width;
    }
}
