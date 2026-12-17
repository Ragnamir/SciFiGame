package com.coop.platformer.session;

import com.coop.platformer.proto.GameProto;
import com.coop.platformer.sim.CharacterConfig;

/** Result of a join request, delivered back to the HTTP handshake. */
public record JoinOutcome(GameProto.ErrorCode error, String message, int playerId, String token,
                          CharacterConfig config, long joinTick, int seed) {

    public static JoinOutcome ok(int playerId, String token, CharacterConfig config, long joinTick, int seed) {
        return new JoinOutcome(GameProto.ErrorCode.ERROR_NONE, "", playerId, token, config, joinTick, seed);
    }

    public static JoinOutcome rejected(GameProto.ErrorCode error, String message) {
        return new JoinOutcome(error, message, 0, "", null, 0, 0);
    }

    public boolean accepted() {
        return error == GameProto.ErrorCode.ERROR_NONE;
    }
}
