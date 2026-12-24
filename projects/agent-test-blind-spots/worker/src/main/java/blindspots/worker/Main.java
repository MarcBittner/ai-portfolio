package blindspots.worker;

import java.io.DataInputStream;
import java.io.IOException;
import java.io.PrintStream;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

/** One check per process: old code, new code and tests on standard input, the report as JSON on standard output. */
public final class Main {
    private Main() {}

    public static void main(String[] args) throws IOException {
        PrintStream out = System.out;
        System.setOut(System.err);
        DataInputStream in = new DataInputStream(System.in);
        String before = text(in);
        String after = text(in);
        String tests = text(in);
        out.write(Json.of(Checker.check(before, after, tests, Duration.ofSeconds(Long.parseLong(args[0]))))
            .getBytes(StandardCharsets.UTF_8));
        out.flush();
    }

    private static String text(DataInputStream in) throws IOException {
        return new String(in.readNBytes(in.readInt()), StandardCharsets.UTF_8);
    }
}
