package com.coop.platformer.net;

import static org.junit.jupiter.api.Assertions.assertFalse;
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
 * Static guard for the Stage 1 rule "no JSON and no Java serialization on the
 * game tick".  The tick path is the session package plus the wire encoders and
 * the simulation; the HTTP control plane is allowed to use the protobuf JSON
 * mapping because it never runs inside a tick.
 */
class TickPathPurityTest {
    private static final List<String> TICK_PACKAGES =
            List.of("session", "sim", "wire");

    private static final List<String> FORBIDDEN_IMPORTS = List.of(
            "com.google.gson",
            "com.google.protobuf.util.JsonFormat",
            "java.io.ObjectOutputStream",
            "java.io.ObjectInputStream",
            "java.io.Serializable",
            "com.fasterxml.jackson",
            "javax.json",
            "org.json");

    @Test
    void tickPathHasNoJsonOrJavaSerialization() throws IOException {
        List<String> violations = new ArrayList<>();
        for (String pkg : TICK_PACKAGES) {
            for (Path source : sources(pkg)) {
                String text = Files.readString(source, StandardCharsets.UTF_8);
                for (String forbidden : FORBIDDEN_IMPORTS) {
                    if (text.contains("import " + forbidden)) {
                        violations.add(source.getFileName() + " imports " + forbidden);
                    }
                }
            }
        }
        assertTrue(violations.isEmpty(), "tick path must stay protobuf only: " + violations);
    }

    @Test
    void onlyTheHttpPlaneUsesTheJsonMapping() throws IOException {
        List<String> users = new ArrayList<>();
        try (Stream<Path> files = Files.walk(Path.of("src", "main", "java"))) {
            for (Path source : files.filter(p -> p.toString().endsWith(".java")).toList()) {
                if (Files.readString(source, StandardCharsets.UTF_8)
                        .contains("import com.google.protobuf.util.JsonFormat")) {
                    users.add(source.getFileName().toString());
                }
            }
        }
        assertEqualsList(List.of("HttpApi.java"), users);
    }

    @Test
    void tickPathDoesNotTouchTheNettyPipeline() throws IOException {
        // Session code may depend on the transport interface, never on a Netty
        // channel: that is what keeps "queued on the tick" enforceable.
        List<String> violations = new ArrayList<>();
        for (String pkg : TICK_PACKAGES) {
            for (Path source : sources(pkg)) {
                String text = Files.readString(source, StandardCharsets.UTF_8);
                if (text.contains("import io.netty")) {
                    violations.add(source.getFileName().toString());
                }
            }
        }
        assertTrue(violations.isEmpty(), "tick path imports Netty: " + violations);
    }

    private static List<Path> sources(String pkg) throws IOException {
        Path dir = Path.of("src", "main", "java", "com", "coop", "platformer", pkg);
        assertTrue(Files.isDirectory(dir), "missing package directory " + dir);
        try (Stream<Path> files = Files.list(dir)) {
            return files.filter(p -> p.toString().endsWith(".java")).toList();
        }
    }

    private static void assertEqualsList(List<String> expected, List<String> actual) {
        assertFalse(actual.isEmpty(), "expected " + expected + " but nothing matched");
        assertTrue(expected.equals(actual), "expected " + expected + " but was " + actual);
    }
}
