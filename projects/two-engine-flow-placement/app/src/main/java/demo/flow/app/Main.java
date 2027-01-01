package demo.flow.app;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

public final class Main {

    public static void main(String[] args) throws IOException {
        if (args.length > 0 && args[0].equals("--check")) {
            // Run while the image is built, as another user: load everything and leave nothing behind.
            Path scratch = Files.createTempDirectory("check");
            new Web(0, scratch).close();
            Desk.delete(scratch);
            return;
        }
        int port = Integer.parseInt(System.getenv().getOrDefault("PORT", "8080"));
        Web web = new Web(port, Path.of(System.getProperty("java.io.tmpdir"), "flow-visits"));
        System.out.println("Listening on " + web.port());
    }
}
