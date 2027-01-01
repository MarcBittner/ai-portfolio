package demo.flow.app;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.nio.file.Path;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class RestartTest {

    @TempDir
    Path dir;

    private record Run(int exit, String out) {

        String first() {
            return out.lines().findFirst().orElse("");
        }

        String body() {
            return out.substring(out.indexOf('\n') + 1);
        }
    }

    private Run node(String mode) throws Exception {
        Process process = new ProcessBuilder(Path.of(System.getProperty("java.home"), "bin", "java").toString(),
                "-cp", System.getProperty("java.class.path"), NodeMain.class.getName(), dir.toString(), mode)
                .redirectError(ProcessBuilder.Redirect.INHERIT).start();
        String out = new String(process.getInputStream().readAllBytes());
        assertTrue(process.waitFor(60, TimeUnit.SECONDS));
        return new Run(process.exitValue(), out);
    }

    @Test
    void stoppedBetweenDeliveryAndReceiptThenStartedAgainThereIsStillOneOrder() throws Exception {
        Run crashed = node("crash");
        assertEquals(9, crashed.exit());
        assertEquals("", crashed.out(), "no receipt left the process");

        Run restarted = node("send");
        assertEquals("ACCEPTED repeat=false orders=1", restarted.first());

        Run resent = node("send");
        assertEquals("ACCEPTED repeat=true orders=1", resent.first());
        assertEquals(restarted.body(), resent.body(), "the same answer as the first time");

        assertEquals("REFUSED repeat=false orders=1", node("altered").first());
    }
}
