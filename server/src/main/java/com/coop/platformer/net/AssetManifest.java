package com.coop.platformer.net;

import com.coop.platformer.Log;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

/**
 * Serves the baked asset manifest (`assets/baked_manifest.json`) written by
 * the asset board (`game/asset_board.py`) and folded into the §13 gate by the
 * content validator.
 *
 * <p>The bake maps every required asset id to the concrete file that ships
 * (formal art preferred, fallback stand-in otherwise) plus the source tree it
 * came from.  The manifest is overwritten on every build, so the server reads
 * it lazily on each request rather than caching a stale copy for the whole
 * process lifetime.
 */
final class AssetManifest {
    private AssetManifest() {
    }

    /**
     * Locate the baked manifest from the working directory, searching upward
     * so the server works from `server/`, the repo root, or a packed jar dir.
     * Returns the file content as UTF-8 JSON, or null when no baked manifest
     * exists.  The manifest is generated at build time, so its absence means
     * the build did not run the asset board.
     */
    static byte[] load() {
        Path current = Path.of("").toAbsolutePath();
        for (int depth = 0; depth < 4 && current != null; depth++) {
            Path file = current.resolve("assets/baked_manifest.json");
            if (Files.isRegularFile(file)) {
                try {
                    return Files.readAllBytes(file);
                } catch (IOException e) {
                    Log.warn("asset manifest unreadable: " + file + ": " + e);
                    return null;
                }
            }
            current = current.getParent();
        }
        return null;
    }
}