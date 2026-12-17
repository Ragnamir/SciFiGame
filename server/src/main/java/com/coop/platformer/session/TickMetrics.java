package com.coop.platformer.session;

import com.coop.platformer.GameConstants;
import java.util.Arrays;

/** Bounded tick timing window used by the load test and the status endpoint. */
public final class TickMetrics {
    private final long[] durations = new long[GameConstants.TICK_METRIC_WINDOW];
    private final long[] lag = new long[GameConstants.TICK_METRIC_WINDOW];
    private int cursor;
    private int samples;
    private long totalTicks;
    private long lateTicks;
    private long maxDurationNanos;
    private final long[] scratch = new long[GameConstants.TICK_METRIC_WINDOW];
    private volatile long cachedP99Duration;
    private volatile long cachedP99Lag;

    public void record(long durationNanos, long lagNanos) {
        durations[cursor] = durationNanos;
        lag[cursor] = lagNanos;
        cursor = (cursor + 1) % durations.length;
        if (samples < durations.length) {
            samples++;
        }
        totalTicks++;
        if (lagNanos > GameConstants.TICK_NANOS) {
            lateTicks++;
        }
        if (durationNanos > maxDurationNanos) {
            maxDurationNanos = durationNanos;
        }
        if ((totalTicks & 7L) == 1L) {
            cachedP99Duration = percentileInto(durations, 0.99);
            cachedP99Lag = percentileInto(lag, 0.99);
        }
    }

    public long totalTicks() {
        return totalTicks;
    }

    public long lateTicks() {
        return lateTicks;
    }

    public long maxDurationNanos() {
        return maxDurationNanos;
    }

    public long p99DurationNanos() {
        return cachedP99Duration;
    }

    public long p99LagNanos() {
        return cachedP99Lag;
    }

    public double averageDurationNanos() {
        if (samples == 0) {
            return 0;
        }
        long sum = 0;
        for (int i = 0; i < samples; i++) {
            sum += durations[i];
        }
        return (double) sum / samples;
    }

    /**
     * Percentile without allocation: copies into the reusable scratch array and
     * quick-selects the wanted rank.  Called every eighth tick, not per tick.
     */
    private long percentileInto(long[] values, double fraction) {
        int n = samples;
        if (n == 0) {
            return 0;
        }
        System.arraycopy(values, 0, scratch, 0, n);
        int rank = (int) Math.min(n - 1L, Math.max(0L, Math.round(n * fraction) - 1));
        int low = 0;
        int high = n - 1;
        while (low < high) {
            long pivot = scratch[(low + high) >>> 1];
            int i = low;
            int j = high;
            while (i <= j) {
                while (scratch[i] < pivot) {
                    i++;
                }
                while (scratch[j] > pivot) {
                    j--;
                }
                if (i <= j) {
                    long swap = scratch[i];
                    scratch[i] = scratch[j];
                    scratch[j] = swap;
                    i++;
                    j--;
                }
            }
            if (rank <= j) {
                high = j;
            } else if (rank >= i) {
                low = i;
            } else {
                break;
            }
        }
        return scratch[rank];
    }

    public void reset() {
        Arrays.fill(durations, 0);
        Arrays.fill(lag, 0);
        cursor = 0;
        samples = 0;
        totalTicks = 0;
        lateTicks = 0;
        maxDurationNanos = 0;
        cachedP99Duration = 0;
        cachedP99Lag = 0;
    }
}
