package com.coop.platformer.sim;

import com.coop.platformer.session.PlayerLink;
import java.lang.reflect.Constructor;

/** Builds a {@link PlayerLink} outside the session package for tests. */
public final class Links {
    private Links() {
    }

    public static PlayerLink create(int slot, int playerId, CharacterConfig config,
                                    Simulation simulation) throws Exception {
        Constructor<PlayerLink> constructor = PlayerLink.class.getDeclaredConstructor(
                int.class, int.class, String.class, String.class, CharacterConfig.class,
                PlayerState.class);
        constructor.setAccessible(true);
        return constructor.newInstance(slot, playerId, "p" + playerId, "tok" + playerId, config,
                simulation.player(slot));
    }
}
