package com.coop.platformer.wire;

import static org.junit.jupiter.api.Assertions.assertEquals;

import com.coop.platformer.proto.GameProto;
import com.coop.platformer.sim.CharacterConfig;
import com.coop.platformer.sim.WeaponProfile;
import java.util.List;
import org.junit.jupiter.api.Test;

class ProtoMapperTest {
    @Test
    void joinConfigCarriesMagazineShapeForRangedWeapons() {
        CharacterConfig config = new CharacterConfig(
                1, "desantnik", "rebels",
                new CharacterConfig.Weapon("bolter", "Bolter", true, true, 1200, 3000),
                new CharacterConfig.Weapon("sword", "Sword", false, false, 1000, 1000),
                new CharacterConfig.Stats(100, 80_000, 1000, 1000),
                new CharacterConfig.Sprite("rebels", "melee", "palette", 1, List.of("torso_stand")));
        GameProto.CharacterConfig proto = ProtoMapper.toProto(config);
        assertEquals(WeaponProfile.magazineCapacity("bolter"),
                proto.getPrimary().getMagazineSize());
        assertEquals(WeaponProfile.reloadTicks("bolter"),
                proto.getPrimary().getReloadTicks());
        assertEquals(0, proto.getSecondary().getMagazineSize(), "melee has no magazine");
        assertEquals(0, proto.getSecondary().getReloadTicks());
    }
}
