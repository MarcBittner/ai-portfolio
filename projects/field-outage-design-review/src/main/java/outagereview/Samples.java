package outagereview;

import java.io.IOException;
import java.io.InputStream;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.util.List;

/** The invented programs shown before a visitor brings their own files. */
public record Samples(String id, String name, String product, Files3 files, Facts facts) {

    public static List<Samples> all() {
        return List.of(
                new Samples("cold-room", "Cold-room probes", "Temperature probes in restaurant cold rooms",
                        files("cold-room"),
                        new Facts(250, 40_000, 45, 10, 60, 60, 40, 2, 0.05, 4000, 24_000, "db.t4g.medium", false)),
                new Samples("leak-valve", "Leak shut-off valves", "Water valves that close when a pipe leaks",
                        files("leak-valve"),
                        new Facts(400, 12_000, 60, 15, 45, 40, 60, 2, 0.05, 3000, 18_000, "db.t4g.micro", false)));
    }

    static Files3 files(String folder) {
        return new Files3(text(folder, Files3.FIRMWARE), text(folder, Files3.TERRAFORM), text(folder, Files3.SQL));
    }

    private static String text(String folder, String file) {
        try (InputStream in = Samples.class.getResourceAsStream("/samples/" + folder + "/" + file)) {
            return new String(in.readAllBytes(), StandardCharsets.UTF_8);
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }
}
