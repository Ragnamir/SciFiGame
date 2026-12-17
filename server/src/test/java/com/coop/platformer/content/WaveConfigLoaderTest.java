package com.coop.platformer.content;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.coop.platformer.GameConstants;
import com.coop.platformer.sim.WaveSpawn;
import java.io.ByteArrayInputStream;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;

/**
 * Stage 6 wave config parsing.  The file groups units into waves, one race per
 * wave; the loader flattens that into a {@link WaveSpawn} queue ordered by
 * absolute tick.  Ids resolve against game constants, and a mistyped id is
 * skipped (a warning) instead of poisoning the session.
 */
class WaveConfigLoaderTest {

    @Test
    void parsesGroupedWavesIntoAbsoluteTicks() {
        String json = """
                {
                  "waves": [
                    { "race": "rebels", "at": 180, "spawns": [
                      { "role": "melee", "delay": 0 },
                      { "role": "melee", "delay": 20 },
                      { "role": "shooter", "delay": 40 }
                    ]},
                    { "race": "hive", "at": 360, "spawns": [
                      { "role": "runner", "delay": 0 }
                    ]}
                  ]
                }
                """;
        WaveSpawn[] out = WaveConfigLoader.load(
                new ByteArrayInputStream(json.getBytes(StandardCharsets.UTF_8)));
        assertEquals(4, out.length);
        assertEquals(180, out[0].atTick);
        assertEquals(200, out[1].atTick);
        assertEquals(220, out[2].atTick);
        assertEquals(360, out[3].atTick);
        assertEquals(indexOf(GameConstants.RACES, "rebels"), out[0].raceIndex);
        assertEquals(indexOf(GameConstants.RACES, "rebels"), out[1].raceIndex);
        assertEquals(indexOf(GameConstants.RACES, "rebels"), out[2].raceIndex);
        assertEquals(indexOf(GameConstants.RACES, "hive"), out[3].raceIndex);
        assertEquals(indexOf(GameConstants.ROLES, "melee"), out[0].roleIndex);
        assertEquals(indexOf(GameConstants.ROLES, "shooter"), out[2].roleIndex);
        assertEquals(indexOf(GameConstants.ROLES, "runner"), out[3].roleIndex);
    }

    @Test
    void skipsUnknownRoleWithoutLosingTheRest() {
        String json = """
                {
                  "waves": [
                    { "race": "rebels", "at": 0, "spawns": [
                      { "role": "melee" },
                      { "role": "not_a_role" },
                      { "role": "shooter" }
                    ]}
                  ]
                }
                """;
        WaveSpawn[] out = WaveConfigLoader.load(
                new ByteArrayInputStream(json.getBytes(StandardCharsets.UTF_8)));
        assertEquals(2, out.length);
        assertEquals(indexOf(GameConstants.ROLES, "melee"), out[0].roleIndex);
        assertEquals(indexOf(GameConstants.ROLES, "shooter"), out[1].roleIndex);
    }

    @Test
    void skipsUnknownRaceWholly() {
        String json = """
                {
                  "waves": [
                    { "race": "not_a_race", "at": 0, "spawns": [
                      { "role": "melee" }
                    ]},
                    { "race": "rebels", "at": 10, "spawns": [
                      { "role": "melee" }
                    ]}
                  ]
                }
                """;
        WaveSpawn[] out = WaveConfigLoader.load(
                new ByteArrayInputStream(json.getBytes(StandardCharsets.UTF_8)));
        assertEquals(1, out.length);
        assertEquals(indexOf(GameConstants.RACES, "rebels"), out[0].raceIndex);
    }

    @Test
    void malformedJsonIsRejected() {
        String json = "{ \"waves\": [ { ";
        assertThrows(IllegalArgumentException.class, () -> WaveConfigLoader.load(
                new ByteArrayInputStream(json.getBytes(StandardCharsets.UTF_8))));
    }

    @Test
    void onboardingResourceLoadsAndNeverInterleavesRaces() {
        WaveSpawn[] out = WaveConfigs.load(WaveConfigs.ONBOARDING);
        assertTrue(out != null && out.length > 0, "the bundled onboarding wave must load");
        // One race per wave: the flattened queue may switch race only when a
        // new wave begins, and must never return to an earlier race.
        for (int i = 1; i < out.length; i++) {
            if (out[i].raceIndex != out[i - 1].raceIndex) {
                for (int j = 0; j < i; j++) {
                    assertTrue(out[j].raceIndex != out[i].raceIndex,
                            "race " + out[i].raceIndex + " appeared, disappeared and reappeared");
                }
            }
        }
    }

    private static int indexOf(String[] arr, String value) {
        for (int i = 0; i < arr.length; i++) {
            if (arr[i].equals(value)) {
                return i;
            }
        }
        return -1;
    }
}