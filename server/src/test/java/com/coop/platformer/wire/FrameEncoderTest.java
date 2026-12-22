package com.coop.platformer.wire;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.coop.platformer.GameConstants;
import com.coop.platformer.proto.GameProto;
import com.coop.platformer.session.PlayerLink;
import com.coop.platformer.sim.CharacterConfig;
import com.coop.platformer.sim.ConfigFactory;
import com.coop.platformer.sim.Simulation;
import com.coop.platformer.sim.WeaponProfile;
import com.coop.platformer.sim.World;
import java.lang.reflect.Constructor;
import org.junit.jupiter.api.Test;

/**
 * Round-trips every hand written frame through the generated protobuf classes.
 * A drifted field number fails here instead of silently decoding as garbage on
 * the client.
 */
class FrameEncoderTest {
    private static final int SUB = GameConstants.SUBPIXELS_PER_PIXEL;
    private final World world = World.generate(7);
    private final Simulation simulation = new Simulation(world);
    private final ByteSink sink = new ByteSink(4096);

    @Test
    void snapshotRoundTripsAllPlayers() throws Exception {
        spawn(0, 1);
        spawn(1, 2);
        GameProto.Snapshot snapshot = parse(FrameEncoder.encodeSnapshot(sink, simulation, 42, 7))
                .getSnapshot();
        assertEquals(42, snapshot.getTick());
        assertEquals(7, snapshot.getSeed());
        assertEquals(2, snapshot.getEntitiesCount());
        GameProto.EntityState first = snapshot.getEntities(0);
        assertEquals(1, first.getPlayerId());
        assertEquals(GameProto.EntityKind.KIND_PLAYER, first.getKind());
        assertEquals(simulation.player(0).posX, first.getPos().getX());
        assertEquals(simulation.player(0).entityId, first.getEntityId());
    }

    @Test
    void snapshotCarriesCrouchPose() throws Exception {
        spawn(0, 1);
        simulation.player(0).crouching = true;
        GameProto.Snapshot snapshot = parse(FrameEncoder.encodeSnapshot(sink, simulation, 1, 7))
                .getSnapshot();
        assertTrue(snapshot.getEntities(0).getCrouch(), "crouch pose must reach the client");
    }

    @Test
    void welcomeCarriesAutoFireFlag() throws Exception {
        CharacterConfig config = new CharacterConfig(
                1, "desantnik", "rebels",
                new CharacterConfig.Weapon("bolter", "Bolter", true, true, 1200, 3000),
                null, new CharacterConfig.Stats(100, 80_000, 1000, 1000),
                new CharacterConfig.Sprite("rebels", "melee", "palette", 1,
                        java.util.List.of("torso_stand")));
        GameProto.Welcome welcome = parse(FrameEncoder.encodeWelcome(sink, 1, config, world, 5, 1000, 0))
                .getWelcome();
        assertTrue(welcome.getConfig().getPrimary().getAutoFire(),
                "auto_fire must make the wire so the client chooses its input mode");
    }

    @Test
    void welcomeCarriesMagazineShapeForRangedWeaponsOnly() throws Exception {
        CharacterConfig config = new CharacterConfig(
                1, "desantnik", "rebels",
                new CharacterConfig.Weapon("bolter", "Bolter", true, true, 1200, 3000),
                new CharacterConfig.Weapon("sword", "Sword", false, false, 1000, 1000),
                new CharacterConfig.Stats(100, 80_000, 1000, 1000),
                new CharacterConfig.Sprite("rebels", "melee", "palette", 1,
                        java.util.List.of("torso_stand")));
        GameProto.Welcome welcome = parse(FrameEncoder.encodeWelcome(sink, 1, config, world, 5, 1000, 0))
                .getWelcome();
        assertEquals(WeaponProfile.magazineCapacity("bolter"),
                welcome.getConfig().getPrimary().getMagazineSize());
        assertEquals(WeaponProfile.reloadTicks("bolter"),
                welcome.getConfig().getPrimary().getReloadTicks());
        assertEquals(0, welcome.getConfig().getSecondary().getMagazineSize(),
                "melee has no magazine");
    }

    @Test
    void snapshotCarriesMaxHealthAndLiveMagazine() throws Exception {
        spawn(0, 1);
        com.coop.platformer.sim.PlayerState p = simulation.player(0);
        p.maxHealth = 180;
        p.primaryId = "bolter";
        p.primaryMag = 4;
        p.primaryReload = 0;
        p.hasSecondary = true;
        p.secondaryId = "las_pistol";
        p.secondaryMag = 7;
        p.secondaryReload = 30;
        GameProto.Snapshot snapshot = parse(FrameEncoder.encodeSnapshot(sink, simulation, 1, 7))
                .getSnapshot();
        GameProto.EntityState e = snapshot.getEntities(0);
        assertEquals(180, e.getMaxHealth(), "max health rides the player entity");
        assertEquals(4, e.getPrimaryMag());
        assertEquals(0, e.getPrimaryMagReload());
        assertEquals(7, e.getSecondaryMag());
        assertEquals(30, e.getSecondaryMagReload());
    }

    @Test
    void updateEmitsWhenOnlyMaxHealthChanges() throws Exception {
        spawn(0, 1);
        PlayerLink link = newLink(0, 1);
        link.resetBaseline(simulation);
        simulation.player(0).maxHealth = 180;
        GameProto.SnapshotUpdate update = parse(FrameEncoder.encodeUpdate(sink, simulation, link, 10))
                .getUpdate();
        assertEquals(1, update.getEntitiesCount(), "a max-health change is a real delta");
        assertEquals(180, update.getEntities(0).getMaxHealth());
    }

    @Test
    void welcomeCarriesConfigAndWorld() throws Exception {
        CharacterConfig config = ConfigFactory.build(ConfigFactory.seedFor(1, 1, "bot"));
        GameProto.Welcome welcome = parse(FrameEncoder.encodeWelcome(sink, 1, config, world, 5, 1000, 0))
                .getWelcome();
        assertEquals(1, welcome.getPlayerId());
        assertEquals(config.configSeed(), welcome.getConfig().getConfigSeed());
        assertEquals(config.archetype(), welcome.getConfig().getArchetype());
        assertEquals(config.stats().movePermille(), welcome.getConfig().getStats().getMovePermille());
        assertEquals(config.sprite().parts().size(), welcome.getConfig().getSprite().getPartsCount());
        assertEquals(world.platforms().length, welcome.getWorld().getPlatformsCount());
        assertEquals(world.layoutHash(), welcome.getWorld().getLayoutHash());
        assertEquals(GameConstants.TICK_HZ, welcome.getTimeSync().getTickHz());
    }

    @Test
    void updateSendsOnlyChangedEntities() throws Exception {
        spawn(0, 1);
        PlayerLink link = newLink(0, 1);
        link.resetBaseline(simulation);

        GameProto.SnapshotUpdate quiet = parse(FrameEncoder.encodeUpdate(sink, simulation, link, 10))
                .getUpdate();
        assertEquals(0, quiet.getEntitiesCount());
        assertEquals(0, quiet.getRemovedCount());

        simulation.player(0).posX += 3 * GameConstants.SUBPIXELS_PER_PIXEL;
        GameProto.SnapshotUpdate delta = parse(FrameEncoder.encodeUpdate(sink, simulation, link, 11))
                .getUpdate();
        assertEquals(1, delta.getEntitiesCount());
        assertEquals(simulation.player(0).posX, delta.getEntities(0).getPos().getX());
    }

    @Test
    void updateReportsDespawnedEntityOnce() throws Exception {
        spawn(0, 1);
        PlayerLink link = newLink(0, 1);
        link.resetBaseline(simulation);
        int entityId = simulation.player(0).entityId;

        simulation.despawn(0);
        GameProto.SnapshotUpdate first = parse(FrameEncoder.encodeUpdate(sink, simulation, link, 12))
                .getUpdate();
        assertEquals(1, first.getRemovedCount());
        assertEquals(entityId, first.getRemoved(0));

        GameProto.SnapshotUpdate second = parse(FrameEncoder.encodeUpdate(sink, simulation, link, 13))
                .getUpdate();
        assertEquals(0, second.getRemovedCount());
    }

    @Test
    void eventsRoundTrip() throws Exception {
        int[] kind = {GameConstants.EVENT_PLAYER_JOINED};
        long[] tick = {9};
        int[] entity = {4};
        int[] other = {2};
        int[] x = {-40};
        int[] y = {96};
        GameProto.EventBatch batch = parse(FrameEncoder.encodeEvents(sink, 1, kind, tick, entity,
                other, x, y)).getEvents();
        assertEquals(1, batch.getEventsCount());
        assertEquals(GameConstants.EVENT_PLAYER_JOINED, batch.getEvents(0).getKind());
        assertEquals(-40, batch.getEvents(0).getX());
        assertEquals(96, batch.getEvents(0).getY());
    }

    @Test
    void timeSyncEchoesClientTime() throws Exception {
        GameProto.TimeSync sync = parse(FrameEncoder.encodeTimeSync(sink, 1234, 5678, 20)).getTimeSync();
        assertEquals(1234, sync.getClientTimeMs());
        assertEquals(5678, sync.getServerTimeMs());
        assertEquals(20, sync.getTick());
        assertEquals(GameConstants.TICK_HZ, sync.getTickHz());
    }

    @Test
    void closedAndErrorRoundTrip() throws Exception {
        GameProto.SessionClosed closed = parse(FrameEncoder.encodeClosed(sink, "no players", 77))
                .getClosed();
        assertEquals("no players", closed.getReason());
        assertEquals(77, closed.getTick());

        GameProto.Error error = parse(FrameEncoder.encodeError(sink,
                GameProto.ErrorCode.PROTOCOL_MISMATCH.getNumber(), "bad frame")).getError();
        assertEquals(GameProto.ErrorCode.PROTOCOL_MISMATCH, error.getCode());
        assertEquals("bad frame", error.getMessage());
    }

    @Test
    void snapshotCarriesLiveProjectiles() throws Exception {
        spawn(0, 1);
        simulation.launchProjectile(WeaponProfile.TYPE_BULLET, 100, 60, 30, 0, false);
        simulation.launchProjectile(WeaponProfile.TYPE_DROPLET, 120, 60, 12, -4, false);
        GameProto.Snapshot snapshot = parse(FrameEncoder.encodeSnapshot(sink, simulation, 9, 7))
                .getSnapshot();
        int projectiles = 0;
        for (int i = 0; i < snapshot.getEntitiesCount(); i++) {
            GameProto.EntityState e = snapshot.getEntities(i);
            if (e.getKind() == GameProto.EntityKind.KIND_PROJECTILE) {
                projectiles++;
                assertTrue(e.hasPos(), "a projectile must carry its position");
                assertTrue(e.hasVel(), "a projectile must carry its velocity");
                // TYPE_BULLET is 0, so per-type presence is checked in
                // {@code projectileTypeSurvivesRoundTrip}.
            }
        }
        assertEquals(2, projectiles, "both launched rounds must reach the snapshot");
    }

    @Test
    void updateCarriesLiveProjectilesWholesale() throws Exception {
        spawn(0, 1);
        PlayerLink link = newLink(0, 1);
        link.resetBaseline(simulation);

        GameProto.SnapshotUpdate quiet = parse(FrameEncoder.encodeUpdate(sink, simulation, link, 10))
                .getUpdate();
        assertEquals(0, quiet.getEntitiesCount(), "no players changed, no projectiles live");

        simulation.launchProjectile(WeaponProfile.TYPE_ROCKET, 100, 60, 10, 0, true);
        GameProto.SnapshotUpdate withRocket = parse(
                FrameEncoder.encodeUpdate(sink, simulation, link, 11)).getUpdate();
        assertEquals(1, withRocket.getEntitiesCount());
        assertEquals(GameProto.EntityKind.KIND_PROJECTILE,
                withRocket.getEntities(0).getKind());
        assertEquals(WeaponProfile.TYPE_ROCKET,
                withRocket.getEntities(0).getProjectileType());
    }

    @Test
    void projectileTypeSurvivesRoundTrip() throws Exception {
        simulation.launchProjectile(WeaponProfile.TYPE_GRENADE, 100, 60, 12, 20, false);
        GameProto.Snapshot snapshot = parse(FrameEncoder.encodeSnapshot(sink, simulation, 1, 7))
                .getSnapshot();
        GameProto.EntityState pr = snapshot.getEntities(0);
        assertEquals(GameProto.EntityKind.KIND_PROJECTILE, pr.getKind());
        assertEquals(WeaponProfile.TYPE_GRENADE, pr.getProjectileType());
        assertEquals(simulation.projectile(0).posX, pr.getPos().getX());
        assertEquals(simulation.projectile(0).posY, pr.getPos().getY());
        assertEquals(simulation.projectile(0).velX, pr.getVel().getX());
    }

    @Test
    void encoderBufferIsReused() throws Exception {
        spawn(0, 1);
        PlayerLink link = newLink(0, 1);
        link.resetBaseline(simulation);
        FrameEncoder.encodeSnapshot(sink, simulation, 1, 7);
        int capacity = sink.array().length;
        for (int i = 0; i < 200; i++) {
            FrameEncoder.encodeUpdate(sink, simulation, link, i);
        }
        assertEquals(capacity, sink.array().length);
        assertFalse(capacity > 1 << 20);
    }

    @Test
    void snapshotCarriesEnemiesAndTheirIds() throws Exception {
        spawn(0, 1);
        com.coop.platformer.sim.EnemyTemplate tpl =
                com.coop.platformer.sim.EnemyTemplates.of(0, 2); // rebels/shooter
        com.coop.platformer.sim.Hostile h = simulation.spawnEnemy(42, tpl, 100, 60);
        GameProto.Snapshot snapshot = parse(FrameEncoder.encodeSnapshot(sink, simulation, 3, 7))
                .getSnapshot();
        boolean found = false;
        for (GameProto.EntityState e : snapshot.getEntitiesList()) {
            if (e.getKind() != GameProto.EntityKind.KIND_ENEMY) {
                continue;
            }
            found = true;
            assertEquals(42, e.getEntityId());
            assertEquals("rebels", e.getRaceId());
            assertEquals("shooter", e.getRoleId());
            assertEquals(GameProto.EntityKind.KIND_ENEMY, e.getKind());
            assertEquals(h.posX, e.getPos().getX());
            assertEquals(h.posY, e.getPos().getY());
            assertTrue(e.hasVel(), "an enemy must carry its velocity");
        }
        assertTrue(found, "the snapshot must include the spawned enemy");
    }

    @Test
    void snapshotCarriesCorpseFlagsAndParticles() throws Exception {
        spawn(0, 1);
        com.coop.platformer.sim.PlayerState p = simulation.player(0);
        p.primaryId = "bolt_pistol";
        p.primaryDamage = 1000;
        p.primaryRatePermille = 5000;
        p.aimX = 1;
        p.aimY = 0;
        // A static (AI-less) body right in front of the muzzle: a guaranteed hit.
        // The corpse is the *same* hostile entity re-tagged, never a new kind.
        com.coop.platformer.sim.Hostile h = simulation.spawnHostile(77,
                p.posX / SUB + 3 * GameConstants.TILE_PX, p.posY / SUB, 14, 80, 40, 0);
        int id = h.entityId;
        // Shoot the body to death through the public fire channel (a corpse is
        // a state of the entity, never manufactured directly).
        for (int i = 0; i < 200 && h.state != com.coop.platformer.sim.Hostile.STATE_CORPSE; i++) {
            simulation.applyInput(0, p.lastInputSeq + 1, 0, 0,
                    com.coop.platformer.sim.Simulation.Buttons.FIRE);
            simulation.step();
        }
        assertTrue(h.state == com.coop.platformer.sim.Hostile.STATE_CORPSE,
                "the body must be a corpse before encoding");
        assertEquals(id, h.entityId, "a corpse keeps the same entity id");

        // Ensure a particle is still live in the pool when the snapshot is
        // taken (the kill itself already emitted a blood burst).
        simulateUntilParticle();
        GameProto.Snapshot snapshot = parse(FrameEncoder.encodeSnapshot(sink, simulation, 12, 7))
                .getSnapshot();
        boolean seenCorpse = false;
        boolean seenParticle = false;
        boolean corpseFalling = false;
        for (GameProto.EntityState e : snapshot.getEntitiesList()) {
            if (e.getEntityId() == id) {
                assertEquals(GameProto.EntityKind.KIND_ENEMY, e.getKind());
                assertEquals(GameProto.EntityStateCode.STATE_CORPSE, e.getState(),
                        "a dead body must be wire-marked CORPSE, not a new kind");
                seenCorpse = true;
                // The corpse keeps its race/role id for the static dead frame.
                assertEquals(GameConstants.RACES[h.raceIndex], e.getRaceId());
                assertEquals(GameConstants.ROLES[h.roleIndex], e.getRoleId());
                corpseFalling = e.getCorpseFalling();
            } else if (e.getKind() == GameProto.EntityKind.KIND_PARTICLE) {
                seenParticle = true;
                assertTrue(e.getEntityId() >= 100_000,
                        "particles live in the dedicated id range");
            }
        }
        assertTrue(seenCorpse, "the corpse must reach the snapshot");
        assertTrue(seenParticle, "a pooled particle must reach the snapshot");
        // Either it is still falling (flag set) or it already landed (flag off)
        // but the corpse entity always reaches the wire as a corpse.
        assertEquals(h.corpseFalling, corpseFalling,
                "the wire corpse_falling flag must mirror the server state");
    }

    private void simulateUntilParticle() {
        for (int i = 0; i < 4; i++) {
            simulation.step();
            if (simulation.particleCount() > 0) {
                return;
            }
        }
    }

    private GameProto.ServerMessage parse(int length) throws Exception {
        byte[] copy = new byte[length];
        System.arraycopy(sink.array(), 0, copy, 0, length);
        return GameProto.ServerMessage.parseFrom(copy);
    }

    private void spawn(int slot, int playerId) {
        CharacterConfig config = ConfigFactory.build(ConfigFactory.seedFor(1, playerId, "p" + playerId));
        simulation.spawn(slot, playerId, config);
    }

    private PlayerLink newLink(int slot, int playerId) throws Exception {
        Constructor<PlayerLink> constructor = PlayerLink.class.getDeclaredConstructor(
                int.class, int.class, String.class, String.class, CharacterConfig.class,
                com.coop.platformer.sim.PlayerState.class);
        constructor.setAccessible(true);
        CharacterConfig config = ConfigFactory.build(ConfigFactory.seedFor(1, playerId, "p" + playerId));
        return constructor.newInstance(slot, playerId, "p" + playerId, "tok", config,
                simulation.player(slot));
    }
}
