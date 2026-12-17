package com.coop.platformer.sim;

/** Small deterministic PRNG: no Math.random, no hash-order dependence. */
public final class SplitMix64 {
    private long state;

    public SplitMix64(long seed) {
        this.state = seed;
    }

    public long nextLong() {
        long z = (state += 0x9E3779B97F4A7C15L);
        z = (z ^ (z >>> 30)) * 0xBF58476D1CE4E5B9L;
        z = (z ^ (z >>> 27)) * 0x94D049BB133111EBL;
        return z ^ (z >>> 31);
    }

    public int nextInt(int bound) {
        if (bound <= 0) {
            return 0;
        }
        return (int) Math.floorMod(nextLong(), (long) bound);
    }

    public boolean nextBoolean() {
        return (nextLong() & 1L) == 0L;
    }

    public int range(int minInclusive, int maxExclusive) {
        return minInclusive + nextInt(Math.max(1, maxExclusive - minInclusive));
    }

    public static long mix(long seed, long salt) {
        return new SplitMix64(seed ^ (salt * 0x9E3779B97F4A7C15L)).nextLong();
    }
}
