package com.coop.platformer.wire;

import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Stream;
import org.junit.jupiter.api.Test;

/**
 * Bytecode-level guard for "no JSON and no Java serialization on the game
 * tick".  A source scan can be defeated by a fully qualified name, so this test
 * inspects the compiled classes of the simulation, session and wire packages
 * for the constant-pool entries those libraries leave behind.
 */
class CompiledTickPathTest {
    private static final String[] TICK_PACKAGES = {"sim", "session", "wire"};

    private static final String[] FORBIDDEN = {
            "com/google/gson",
            "com/google/protobuf/util/JsonFormat",
            "com/fasterxml/jackson",
            "java/io/ObjectOutputStream",
            "java/io/ObjectInputStream",
            "java/io/Serializable",
            "io/netty",
    };

    @Test
    void compiledTickClassesAreProtobufOnly() throws IOException {
        Path classes = Path.of("target", "classes");
        assertTrue(Files.isDirectory(classes), "compile before running this test");
        List<String> violations = new ArrayList<>();
        int scanned = 0;
        for (String pkg : TICK_PACKAGES) {
            Path dir = classes.resolve(Path.of("com", "coop", "platformer", pkg));
            assertTrue(Files.isDirectory(dir), "missing compiled package " + dir);
            try (Stream<Path> files = Files.walk(dir)) {
                for (Path file : files.filter(p -> p.toString().endsWith(".class")).toList()) {
                    scanned++;
                    String text = new String(Files.readAllBytes(file), StandardCharsets.ISO_8859_1);
                    for (String forbidden : FORBIDDEN) {
                        if (text.contains(forbidden)) {
                            violations.add(file.getFileName() + " references " + forbidden);
                        }
                    }
                }
            }
        }
        assertTrue(scanned >= 10, "only " + scanned + " classes scanned, check the paths");
        assertTrue(violations.isEmpty(), "tick bytecode is not protobuf-only: " + violations);
    }
}
