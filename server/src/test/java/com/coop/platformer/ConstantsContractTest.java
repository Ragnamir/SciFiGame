package com.coop.platformer;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.google.gson.JsonArray;
import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import java.io.Reader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;

/**
 * Guards the one contract that spans three languages: the exported JSON, the
 * Java constants and (later) the client.  Any value that exists in both places
 * must be equal, so a change has to be made deliberately in both.
 */
class ConstantsContractTest {
    private static JsonObject json;

    @BeforeAll
    static void load() throws Exception {
        Path path = Path.of("..", "protocol", "game_constants.json");
        assertTrue(Files.exists(path), "expected exported constants at " + path.toAbsolutePath());
        try (Reader reader = Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
            json = JsonParser.parseReader(reader).getAsJsonObject();
        }
    }

    @Test
    void scalarsMatchJavaConstants() {
        assertEquals(GameConstants.PROTOCOL_VERSION, json.get("protocol_version").getAsInt());
        assertEquals(GameConstants.TICK_HZ, json.get("tick_hz").getAsInt());
        assertEquals(GameConstants.MAX_PLAYERS, json.get("max_players").getAsInt());
        assertEquals(GameConstants.SUBPIXELS_PER_PIXEL, json.get("subpixels_per_pixel").getAsInt());
        assertEquals(GameConstants.MAX_ENTITIES, json.get("max_entities").getAsInt());
        assertEquals(GameConstants.COMMAND_QUEUE_CAPACITY, json.get("command_queue_capacity").getAsInt());
        assertEquals(GameConstants.MAX_COMMANDS_PER_TICK, json.get("max_commands_per_tick").getAsInt());
        assertEquals(GameConstants.MAX_INPUTS_PER_TICK, json.get("max_inputs_per_tick").getAsInt());
        assertEquals(GameConstants.FULL_SNAPSHOT_INTERVAL_TICKS,
                json.get("full_snapshot_interval_ticks").getAsInt());
        assertEquals(GameConstants.ATTACH_TIMEOUT_TICKS, json.get("attach_timeout_ticks").getAsInt());
        assertEquals(GameConstants.STOPPED_SESSION_RETENTION_MS,
                json.get("stopped_session_retention_ms").getAsLong());
        assertEquals(GameConstants.OUTBOUND_SLOTS, json.get("outbound_slots").getAsInt());
        assertEquals(GameConstants.OUTBOUND_SLOT_BYTES, json.get("outbound_slot_bytes").getAsInt());
        assertEquals(GameConstants.OUTBOUND_FLUSH_INTERVAL_MS,
                json.get("outbound_flush_interval_ms").getAsInt());
        assertEquals(GameConstants.TICK_METRIC_WINDOW, json.get("tick_metric_window").getAsInt());
        assertEquals(GameConstants.PLAYER_HITBOX_WIDTH, json.get("player_hitbox_width").getAsInt());
        assertEquals(GameConstants.PLAYER_HITBOX_STANDING,
                json.get("player_hitbox_standing").getAsInt());
        assertEquals(GameConstants.PLAYER_HITBOX_CROUCH, json.get("player_hitbox_crouch").getAsInt());
        assertEquals(GameConstants.GROUND_Y, json.get("ground_y").getAsInt());
        assertEquals(GameConstants.MOVE_SPEED_PX, json.get("move_speed_px").getAsInt());
        assertEquals(GameConstants.GRAVITY_PX, json.get("gravity_px").getAsInt());
        assertEquals(GameConstants.JUMP_SPEED_PX, json.get("jump_speed_px").getAsInt());
        assertEquals(GameConstants.STAT_JITTER_PERMILLE, json.get("stat_jitter_permille").getAsInt());
        assertEquals(GameConstants.BASE_HEALTH, json.get("base_health").getAsInt());
        assertEquals(GameConstants.BASE_MASS_GRAMS, json.get("base_mass_grams").getAsInt());
        assertEquals(GameConstants.BASE_MOVE_PERMILLE, json.get("base_move_permille").getAsInt());
        assertEquals(GameConstants.BASE_JUMP_PERMILLE, json.get("base_jump_permille").getAsInt());
        JsonObject weights = json.getAsJsonObject("archetype_weights_permille");
        assertEquals(GameConstants.DESANTNIK_WEIGHT_PERMILLE,
                weights.get("desantnik").getAsInt());
        int weightSum = 0;
        for (String id : strings("player_archetypes")) {
            weightSum += weights.get(id).getAsInt();
        }
        assertEquals(1000, weightSum, "archetype weights must sum to 1000");
        assertEquals(GameConstants.SPAWN_SPACING_PX, json.get("spawn_spacing_px").getAsInt());
        assertEquals(GameConstants.MAX_NAME_LENGTH, json.get("max_name_length").getAsInt());
        assertEquals(GameConstants.JUMP_BASE_PX, json.get("jump_base_px").getAsInt());
        assertEquals(GameConstants.JUMP_HEAVY_PX, json.get("jump_heavy_px").getAsInt());
        assertEquals(GameConstants.COVER_STD_PX, json.get("cover_std_px").getAsInt());
        assertEquals(GameConstants.CROUCH_TRANSITION_TICKS,
                json.get("crouch_transition_ticks").getAsInt());
        assertEquals(GameConstants.CROUCH_SPEED_PERMILLE,
                json.get("crouch_speed_permille").getAsInt());
        assertEquals(GameConstants.VAULT_MAX_LIP_PX, json.get("vault_max_lip_px").getAsInt());
        assertEquals(GameConstants.VAULT_TICKS, json.get("vault_ticks").getAsInt());
        assertEquals(GameConstants.JET_FUEL_TICKS, json.get("jet_fuel_ticks").getAsInt());
        assertEquals(GameConstants.JET_THRUST_ACCEL_PX, json.get("jet_thrust_accel_px").getAsInt());
        assertEquals(GameConstants.JET_MAX_VEL_PX, json.get("jet_max_vel_px").getAsInt());
        assertEquals(GameConstants.ZOOM_BASE_PERMILLE, json.get("zoom_base_permille").getAsInt());
        assertEquals(GameConstants.SECTION_SIZE_PX, json.get("section_size_px").getAsInt());
        assertEquals(GameConstants.PREGENERATION_DEPTH, json.get("pregeneration_depth").getAsInt());
        assertEquals(GameConstants.TILE_PX, json.get("tile_px").getAsInt());
        assertEquals(GameConstants.SECTION_TILES, json.get("section_tiles").getAsInt());
        assertEquals(GameConstants.WORLD_HEIGHT_TILES, json.get("world_height_tiles").getAsInt());
        assertEquals(GameConstants.NAV_CLIMB_TILES, json.get("nav_climb_tiles").getAsInt());
        assertEquals(GameConstants.NAV_JUMP_TILES, json.get("nav_jump_tiles").getAsInt());
        assertEquals(GameConstants.NAV_GAP_TILES, json.get("nav_gap_tiles").getAsInt());
        assertEquals(GameConstants.STAND_HEADROOM_TILES,
                json.get("stand_headroom_tiles").getAsInt());
        assertEquals(GameConstants.SWARM_HEADROOM_TILES,
                json.get("swarm_headroom_tiles").getAsInt());
        // Stage 5 combat tuning.
        assertEquals(GameConstants.PROJECTILE_SPEED_BULLET_PX,
                json.get("projectile_speed_bullet_px").getAsInt());
        assertEquals(GameConstants.PROJECTILE_SPEED_PLASMA_PX,
                json.get("projectile_speed_plasma_px").getAsInt());
        assertEquals(GameConstants.PROJECTILE_RADIUS_PLASMA_PX,
                json.get("projectile_radius_plasma_px").getAsInt());
        assertEquals(GameConstants.PROJECTILE_SPEED_MAX_ROCKET_PX,
                json.get("projectile_speed_max_rocket_px").getAsInt());
        assertEquals(GameConstants.PROJECTILE_SPLASH_ROCKET_PX,
                json.get("projectile_splash_rocket_px").getAsInt());
        assertEquals(GameConstants.PROJECTILE_V0_GRENADE_PX,
                json.get("projectile_v0_grenade_px").getAsInt());
        assertEquals(GameConstants.PROJECTILE_BOUNCE_GRENADE_PERMILLE,
                json.get("projectile_bounce_grenade_permille").getAsInt());
        assertEquals(GameConstants.PROJECTILE_FUSE_GRENADE_TICKS,
                json.get("projectile_fuse_grenade_ticks").getAsInt());
        assertEquals(GameConstants.PROJECTILE_SPLASH_GRENADE_PX,
                json.get("projectile_splash_grenade_px").getAsInt());
        assertEquals(GameConstants.PROJECTILE_PELLETS, json.get("projectile_pellets").getAsInt());
        assertEquals(GameConstants.PROJECTILE_SPREAD_PELLET_MILLI_RAD,
                json.get("projectile_spread_pellet_milli_rad").getAsInt());
        assertEquals(GameConstants.PROJECTILE_MAX_AGE_TICKS,
                json.get("projectile_max_age_ticks").getAsInt());
        assertEquals(GameConstants.PROJECTILE_HOMING_ACQUIRE_PX,
                json.get("projectile_homing_acquire_px").getAsInt());
        assertEquals(GameConstants.PROJECTILE_HOMING_TURN_MILLI_RAD,
                json.get("projectile_homing_turn_milli_rad").getAsInt());
        assertEquals(GameConstants.PROJECTILE_FLAME_DROPLETS,
                json.get("projectile_flame_droplets").getAsInt());
        assertEquals(GameConstants.PROJECTILE_SPREAD_FLAME_MILLI_RAD,
                json.get("projectile_spread_flame_milli_rad").getAsInt());
        assertEquals(GameConstants.SLOW_FLAME_PERMILLE,
                json.get("slow_flame_permille").getAsInt());
        assertEquals(GameConstants.SLOW_FLAME_TICKS,
                json.get("slow_flame_ticks").getAsInt());
        assertEquals(GameConstants.ARMOR_MITIGATION_PERMILLE,
                json.get("armor_mitigation_permille").getAsInt());
        assertEquals(GameConstants.SPATIAL_CELL_PX, json.get("spatial_cell_px").getAsInt());
        assertEquals(GameConstants.MAX_PROJECTILES, json.get("max_projectiles").getAsInt());
        assertEquals(GameConstants.MAX_HOSTILES, json.get("max_hostiles").getAsInt());
        assertEquals(GameConstants.COVER_LOW_PX, json.get("cover_low_px").getAsInt());
        assertEquals(GameConstants.MELEE_ARC_MILLI_RAD,
                json.get("melee_arc_milli_rad").getAsInt());
        assertEquals(GameConstants.SHIELD_BLOCK_PERMILLE,
                json.get("shield_block_permille").getAsInt());
        assertEquals(GameConstants.SHIELD_BASH_KNOCKBACK_PX,
                json.get("shield_bash_knockback_px").getAsInt());
    }

    @Test
    void identifierListsMatch() {
        assertEquals(List.of("rebels", "hive", "mech", "xenos", "undying"), strings("races"));
        assertEquals(List.of("runner", "melee", "shooter", "flyer", "shield", "heavy"),
                strings("roles"));
        assertEquals(List.of("desantnik", "rancevik", "terminator", "bibliarius",
                "tehdesantnik", "medik"), strings("player_archetypes"));
        assertEquals(List.of("ALIVE", "VAULT", "DOWNED", "CORPSE"), strings("entity_states"));
        assertEquals(List.of("bullet", "plasma", "laser", "rocket", "grenade", "pellet", "droplet"),
                strings("projectile_types"));
        assertEquals(List.of("bolt_pistol", "plasma_pistol", "las_pistol", "sword", "shield",
                "bolter", "plasma_gun", "lasgun", "flamethrower"), strings("weapons"));
        assertEquals(List.of("torso_stand", "torso_2h", "torso_crouch", "torso_crouch_2h",
                "torso_stand_t1", "torso_stand_t2", "torso_2h_t1", "torso_2h_t2", "helmet_closed",
                "helmet_visor", "helmet_light", "backpack_empty", "backpack_pack", "backpack_jet",
                "bolt_pistol", "plasma_pistol", "las_pistol", "sword", "shield", "bolter",
                "plasma_gun", "lasgun", "flamethrower"), strings("sprite_parts"));
    }

    @Test
    void javaIdentifierArraysMatchExportedLists() {
        assertEquals(strings("races"), List.of(GameConstants.RACES));
        assertEquals(strings("roles"), List.of(GameConstants.ROLES));
        assertEquals(strings("player_archetypes"), List.of(GameConstants.PLAYER_ARCHETYPES));
        assertEquals(strings("entity_states"), List.of(GameConstants.ENTITY_STATES));
        assertEquals(strings("projectile_types"), List.of(GameConstants.PROJECTILE_TYPES));
        assertEquals(strings("weapons"), List.of(GameConstants.WEAPONS));
        assertEquals(strings("sprite_parts"), List.of(GameConstants.SPRITE_PARTS));
    }

    @Test
    void spritePartsAndWeaponsExistInPlayerManifest() throws Exception {
        // The player's art is the fallback set (assets/fallback/player/); the
        // formal modular player sheets were removed.  The fallback manifest
        // names a smaller part set than the nominal sprite_parts enum (which
        // still lists parts reserved for future formal A-D sheets, e.g.
        // torso_2h, backpack_jet, helmet_visor), so this asserts subset
        // containment rather than exact equality: every shipped fallback part
        // must be a published sprite_part, and every weapon-category part it
        // ships must be a published weapon id.
        Path path = Path.of("..", "assets", "fallback", "player", "manifest_fallback.json");
        JsonObject manifest;
        try (Reader reader = Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
            manifest = JsonParser.parseReader(reader).getAsJsonObject();
        }
        List<String> generated = new ArrayList<>();
        for (JsonElement element : manifest.getAsJsonArray("parts")) {
            generated.add(element.getAsJsonObject().get("name").getAsString());
        }
        List<String> spriteParts = strings("sprite_parts");
        assertTrue(spriteParts.containsAll(generated),
                "fallback manifest parts must be a subset of the published sprite_parts: "
                        + generated);
        // Body part slots (torso/helmet/backpack) carry no weapon ids; the rest
        // are weapon attachments and must be published as weapons.
        List<String> weaponParts = generated.stream()
                .filter(p -> !p.startsWith("torso_")
                        && !p.startsWith("helmet_")
                        && !p.startsWith("backpack_"))
                .toList();
        assertTrue(strings("weapons").containsAll(weaponParts),
                "weapon-category fallback parts must be published weapon ids: " + weaponParts);
    }

    @Test
    void generatedConfigsUseOnlyContractIds() {
        for (int playerId = 1; playerId <= 64; playerId++) {
            for (int sessionSeed = 1; sessionSeed <= 4; sessionSeed++) {
                com.coop.platformer.sim.CharacterConfig config =
                        com.coop.platformer.sim.ConfigFactory.build(
                                com.coop.platformer.sim.ConfigFactory.seedFor(
                                        sessionSeed, playerId, "p" + playerId));
                assertTrue(strings("player_archetypes").contains(config.archetype()),
                        "unknown archetype " + config.archetype());
                assertTrue(strings("weapons").contains(config.primary().id()),
                        "unknown primary weapon " + config.primary().id());
                if (config.secondary() != null) {
                    assertTrue(strings("weapons").contains(config.secondary().id()),
                            "unknown secondary weapon " + config.secondary().id());
                }
                for (String part : config.sprite().parts()) {
                    assertTrue(strings("sprite_parts").contains(part),
                            "unknown sprite part " + part);
                }
                assertTrue(strings("races").contains(config.sprite().race()),
                        "unknown sprite race " + config.sprite().race());
                assertTrue(strings("roles").contains(config.sprite().role()),
                        "unknown sprite role " + config.sprite().role());
            }
        }
    }

    @Test
    void jumpTuningIsSelfConsistent() {
        // Apex from v^2 / (2g), in whole pixels.
        long apex = (long) GameConstants.JUMP_SPEED_PX * GameConstants.JUMP_SPEED_PX
                / (2L * GameConstants.GRAVITY_PX);
        assertTrue(apex >= GameConstants.JUMP_BASE_PX,
                "base jump apex " + apex + "px must reach JUMP_BASE_PX");
        assertTrue(apex < GameConstants.COVER_STD_PX,
                "base jump apex " + apex + "px must not clear COVER_STD");
        assertTrue(GameConstants.JUMP_HEAVY_PX > GameConstants.COVER_STD_PX,
                "heavy jump must clear standard cover");
        assertTrue(GameConstants.PLAYER_HITBOX_CROUCH < GameConstants.PLAYER_HITBOX_STANDING);
        assertTrue(GameConstants.PLAYER_HITBOX_WIDTH < GameConstants.SPAWN_SPACING_PX);
    }

    @Test
    void audioMixValuesMatchJavaConstants() {
        JsonObject audio = json.getAsJsonObject("audio");
        assertTrue(audio != null, "expected exported audio mix section");
        assertEquals(GameConstants.AUDIO_MASTER_GAIN_PERMILLE,
                audio.get("master_gain_permille").getAsInt());
        assertEquals(GameConstants.AUDIO_SFX_GAIN_PERMILLE,
                audio.get("sfx_gain_permille").getAsInt());
        assertEquals(GameConstants.AUDIO_UI_GAIN_PERMILLE,
                audio.get("ui_gain_permille").getAsInt());
        assertEquals(GameConstants.AUDIO_MUSIC_GAIN_PERMILLE,
                audio.get("music_gain_permille").getAsInt());
        assertEquals(GameConstants.AUDIO_VOICE_CAP,
                audio.get("voice_cap").getAsInt());
        assertEquals(GameConstants.AUDIO_SHOT_FIRED_COOLDOWN_TICKS,
                audio.get("shot_fired_cooldown_ticks").getAsInt());
        assertEquals(GameConstants.AUDIO_MELEE_HIT_COOLDOWN_TICKS,
                audio.get("melee_hit_cooldown_ticks").getAsInt());
        assertEquals(GameConstants.AUDIO_FULL_DIST_PX,
                audio.get("attenuation_full_dist_px").getAsInt());
        assertEquals(GameConstants.AUDIO_MAX_DIST_PX,
                audio.get("attenuation_max_dist_px").getAsInt());
        assertEquals(GameConstants.AUDIO_PAN_MAX_PX,
                audio.get("attenuation_pan_max_px").getAsInt());
    }

    @Test
    void raceAliasResolvesEverySpecRace() throws Exception {
        Path path = Path.of("..", "contracts", "asset_alias.json");
        JsonObject aliases;
        try (Reader reader = Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
            aliases = JsonParser.parseReader(reader).getAsJsonObject();
        }
        JsonObject races = aliases.getAsJsonObject("races");
        assertEquals(strings("races"), jsonList(races.getAsJsonArray("spec_ids")));
        JsonObject directories = races.getAsJsonObject("asset_directories");
        for (String race : strings("races")) {
            assertTrue(directories.has(race), "missing asset directory for race " + race);
        }
        assertEquals("swarm", directories.get("hive").getAsString(),
                "hive keeps the historical swarm directory");
    }

    private static List<String> strings(String key) {
        return jsonList(json.getAsJsonArray(key));
    }

    private static List<String> jsonList(JsonArray array) {
        List<String> values = new ArrayList<>(array.size());
        for (JsonElement element : array) {
            values.add(element.getAsString());
        }
        return values;
    }
}
