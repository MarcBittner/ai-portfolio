package app;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

final class Fixtures {
    static final Path HOME = Path.of(".").toAbsolutePath().normalize();
    static final Path JARS = HOME.resolve("build/claims");

    /** A private copy of the claims program that a test may edit. */
    static Path copy(Path into) throws IOException {
        for (String tree : new String[] {"claims-app", "claims-upgrade"}) {
            try (Stream<Path> files = Files.walk(HOME.resolve(tree))) {
                for (Path file : files.toList()) {
                    Path target = into.resolve(HOME.relativize(file).toString());
                    if (Files.isDirectory(file)) {
                        Files.createDirectories(target);
                    } else {
                        Files.copy(file, target);
                    }
                }
            }
        }
        return into;
    }

    static void edit(Path file, String find, String replace) throws IOException {
        String text = Files.readString(file);
        if (!text.contains(find)) {
            throw new AssertionError("fixture text not found: " + find);
        }
        Files.writeString(file, text.replace(find, replace));
    }
}
