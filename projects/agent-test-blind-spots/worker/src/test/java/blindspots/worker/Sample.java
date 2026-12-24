package blindspots.worker;

import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.util.Set;
import java.util.stream.Collectors;

/** The samples the server ships, and small helpers to read a report. */
record Sample(String before, String after, String tests) {
    static Sample load(String name) {
        Path dir = Path.of("../server/src/main/resources/samples", name);
        try {
            return new Sample(Files.readString(dir.resolve("before.java")), Files.readString(dir.resolve("after.java")),
                Files.readString(dir.resolve("tests.java")));
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }

    Report check() {
        return check(before, after, tests);
    }

    static Report check(String before, String after, String tests) {
        return Checker.check(before, after, tests, Duration.ofSeconds(60));
    }

    static Set<String> versions(Report report, String result) {
        return report.versions().stream().filter(v -> v.result().equals(result))
            .map(v -> v.original() + " => " + v.replacement()).collect(Collectors.toSet());
    }

    static Report.Version version(Report report, String original, String replacement) {
        return report.versions().stream()
            .filter(v -> v.original().equals(original) && v.replacement().equals(replacement))
            .findFirst().orElseThrow(() -> new AssertionError(original + " => " + replacement + " not in " + report.versions()));
    }
}
