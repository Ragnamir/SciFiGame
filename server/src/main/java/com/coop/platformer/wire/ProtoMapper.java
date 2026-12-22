package com.coop.platformer.wire;

import com.coop.platformer.GameConstants;
import com.coop.platformer.proto.GameProto;
import com.coop.platformer.sim.CharacterConfig;
import com.coop.platformer.sim.Platform;
import com.coop.platformer.sim.Section;
import com.coop.platformer.sim.WeaponProfile;
import com.coop.platformer.sim.World;

/**
 * Maps domain objects onto generated protobuf builders.  Only the join path
 * uses builders; the per-tick path writes bytes directly through
 * {@link FrameEncoder}.
 */
public final class ProtoMapper {
    private ProtoMapper() {
    }

    public static GameProto.CharacterConfig toProto(CharacterConfig config) {
        GameProto.CharacterConfig.Builder builder = GameProto.CharacterConfig.newBuilder()
                .setConfigSeed(config.configSeed())
                .setArchetype(config.archetype())
                .setRace(config.race());
        if (config.primary() != null) {
            builder.setPrimary(weapon(config.primary()));
        }
        if (config.secondary() != null) {
            builder.setSecondary(weapon(config.secondary()));
        }
        builder.setStats(GameProto.StatBlock.newBuilder()
                .setHealth(config.stats().health())
                .setMassGrams(config.stats().massGrams())
                .setMovePermille(config.stats().movePermille())
                .setJumpPermille(config.stats().jumpPermille()));
        GameProto.SpriteConfig.Builder sprite = GameProto.SpriteConfig.newBuilder()
                .setRace(config.sprite().race())
                .setRole(config.sprite().role())
                .setPalette(config.sprite().palette())
                .setSpriteSeed(config.sprite().spriteSeed());
        for (String part : config.sprite().parts()) {
            sprite.addParts(part);
        }
        builder.setSprite(sprite);
        return builder.build();
    }

    public static GameProto.WorldInfo toProto(World world) {
        GameProto.WorldInfo.Builder builder = GameProto.WorldInfo.newBuilder()
                .setSeed(world.seed())
                .setMinX(world.minX())
                .setMaxX(world.maxX())
                .setGroundY(world.groundY())
                .setLayoutHash(world.layoutHash())
                .setTilePx(GameConstants.TILE_PX)
                .setSectionTiles(Section.COLS)
                .setWorldHeightTiles(GameConstants.WORLD_HEIGHT_TILES)
                .setFirstSection(world.firstLoadedSection())
                .setLastSection(world.lastLoadedSection());
        for (Platform platform : world.platforms()) {
            builder.addPlatforms(GameProto.Platform.newBuilder()
                    .setX(platform.x())
                    .setY(platform.y())
                    .setWidth(platform.width())
                    .setHeight(platform.height())
                    .setOneWay(platform.oneWay()));
        }
        return builder.build();
    }

    private static GameProto.WeaponSlot weapon(CharacterConfig.Weapon weapon) {
        GameProto.WeaponSlot.Builder builder = GameProto.WeaponSlot.newBuilder()
                .setWeaponId(weapon.id())
                .setDisplayName(weapon.displayName())
                .setTwoHanded(weapon.twoHanded())
                .setAutoFire(weapon.autoFire())
                .setDamagePermille(weapon.damagePermille())
                .setRatePermille(weapon.ratePermille());
        int magazine = WeaponProfile.magazineCapacity(weapon.id());
        if (magazine > 0) {
            builder.setMagazineSize(magazine)
                    .setReloadTicks(WeaponProfile.reloadTicks(weapon.id()));
        }
        return builder.build();
    }
}
