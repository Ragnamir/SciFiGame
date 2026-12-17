package com.coop.platformer.content;

import com.coop.platformer.GameConstants;
import com.coop.platformer.sim.WaveSpawn;
import com.google.gson.JsonArray;
import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.Reader;
import java.nio.charset.StandardCharsets;

/**
 * Loads a Stage 6 test-wave JSON document into a sorted {@link WaveSpawn}
 * queue.  Lives in the content package so the JSON parser never appears on the
 * compiled tick path (sim/session/wire); the simulation only ever sees a plain
 * array and no JSON dependency can leak into a hot tick.
 *
 * <p>The file is a list of waves, each with exactly one {@code race}, a base
 * {@code at} tick and a list of {@code spawns} (each a {@code role} plus an
 * optional {@code delay} in ticks, so a wave unfolds as a loose group).  An
 * optional explicit {@code x}/{@code y} may pin a spawn to a world point;
 * omitted coordinates use the reachable nearest-visible picker.  Unknown
 * race/role ids are skipped with a warning so a mistyped config cannot wedge
 * a session.
 */
public final class WaveConfigLoader {
    private WaveConfigLoader() {
    }

    /** Parses a wave document from an open stream (e.g. a classpath resource). */
    public static WaveSpawn[] load(InputStream in) {
        try (Reader reader = new InputStreamReader(in, StandardCharsets.UTF_8)) {
            JsonObject root = JsonParser.parseReader(reader).getAsJsonObject();
            JsonArray waves = root.has("waves") ? root.getAsJsonArray("waves")
                    : new JsonArray();
            int total = 0;
            for (int w = 0; w < waves.size(); w++) {
                total += waves.get(w).getAsJsonObject().getAsJsonArray("spawns").size();
            }
            WaveSpawn[] out = new WaveSpawn[total];
            int write = 0;
            for (int w = 0; w < waves.size(); w++) {
                JsonObject wave = waves.get(w).getAsJsonObject();
                int race = indexOf(GameConstants.RACES, str(wave, "race"));
                int at = wave.has("at") ? wave.get("at").getAsInt() : 0;
                if (race < 0) {
                    System.err.println("[wave] skip wave " + w + ": unknown race "
                            + str(wave, "race"));
                    continue;
                }
                JsonArray spawns = wave.getAsJsonArray("spawns");
                for (int i = 0; i < spawns.size(); i++) {
                    JsonObject spawn = spawns.get(i).getAsJsonObject();
                    write = parseInto(spawn, race, at, out, write);
                }
            }
            if (write == out.length) {
                return out;
            }
            WaveSpawn[] trimmed = new WaveSpawn[write];
            System.arraycopy(out, 0, trimmed, 0, write);
            return trimmed;
        } catch (Exception e) {
            throw new IllegalArgumentException("invalid wave config", e);
        }
    }

    /** Fills one spawn slot; returns the next write index (unchanged on skip). */
    private static int parseInto(JsonObject spawn, int race, int waveAt,
                                 WaveSpawn[] out, int index) {
        int role = indexOf(GameConstants.ROLES, str(spawn, "role"));
        if (role < 0) {
            System.err.println("[wave] skip spawn " + index + ": unknown role "
                    + str(spawn, "role"));
            return index;
        }
        int delay = spawn.has("delay") ? spawn.get("delay").getAsInt() : 0;
        int x = spawn.has("x") ? spawn.get("x").getAsInt() : 0;
        int y = spawn.has("y") ? spawn.get("y").getAsInt() : 0;
        out[index] = new WaveSpawn(Math.max(0, waveAt + delay), race, role, x, y);
        return index + 1;
    }

    private static String str(JsonObject obj, String key) {
        JsonElement e = obj.get(key);
        return e == null || e.isJsonNull() ? "" : e.getAsString();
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