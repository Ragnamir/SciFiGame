package com.coop.platformer.content;

import com.coop.platformer.sim.WaveSpawn;

/**
 * Static access to the bundled test-wave configurations.  The resource lives
 * under {@code src/main/resources/waves/}, so a session can ask for
 * {@code WaveConfigs.load("onboarding")} without naming a filesystem path.
 * Loading happens off the tick path (netty accept thread or construct time),
 * never inside simulation/session/wire.
 */
public final class WaveConfigs {
    private WaveConfigs() {
    }

    public static final String ONBOARDING = "onboarding";

    /** Loads a named wave resource from the classpath, or null when absent. */
    public static WaveSpawn[] load(String name) {
        String resource = "/waves/" + name + ".json";
        try (java.io.InputStream in = WaveConfigs.class.getResourceAsStream(resource)) {
            if (in == null) {
                return null;
            }
            return WaveConfigLoader.load(in);
        } catch (Exception e) {
            throw new IllegalStateException("failed to load wave config " + resource, e);
        }
    }
}