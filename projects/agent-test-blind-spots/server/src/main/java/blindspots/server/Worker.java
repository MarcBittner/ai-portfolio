package blindspots.server;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.DataOutputStream;
import java.io.File;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

/**
 * Runs each check in a process of its own: small heap, no environment, killed when it takes too long.
 * One at a time, because two would not fit in the memory of the container.
 */
@Component
class Worker {
    private static final int CHECK_SECONDS = 40;
    private static final int KILL_SECONDS = 55;
    private static final int QUEUE_SECONDS = 45;
    private static final int OUT_OF_MEMORY = 3;
    /** Every waiting check holds a server thread; a long queue would leave none for the page itself. */
    private static final int MOST_WAITING = 4;
    private static final String BUSY = "Other visitors are running checks right now. Try again in a minute.";

    private final List<String> command;
    private final ObjectMapper json;
    private final Semaphore turn = new Semaphore(1, true);
    private final Map<List<String>, JsonNode> sampleReports = new ConcurrentHashMap<>();
    private final Samples samples;

    Worker(@Value("${worker.lib}") String lib, ObjectMapper json, Samples samples) {
        this.json = json;
        this.samples = samples;
        this.command = new ArrayList<>(List.of(Path.of(System.getProperty("java.home"), "bin", "java").toString(),
            "-Xmx64m", "-Xss512k", "-XX:MaxMetaspaceSize=48m", "-XX:ReservedCodeCacheSize=16m", "-XX:+UseSerialGC",
            "-XX:TieredStopAtLevel=1", "-XX:+ExitOnOutOfMemoryError", "-Xshare:auto"));
        Path archive = Path.of(lib, "worker.jsa");
        if (Files.exists(archive)) {
            command.add("-XX:SharedArchiveFile=" + archive);
        }
        File[] jars = new File(lib).listFiles((d, n) -> n.endsWith(".jar"));
        if (jars == null) {
            throw new IllegalStateException("No worker in " + lib);
        }
        command.addAll(List.of("-cp", String.join(File.pathSeparator, java.util.Arrays.stream(jars).map(File::getPath).sorted().toList()),
            "blindspots.worker.Main", String.valueOf(CHECK_SECONDS)));
    }

    JsonNode check(String before, String after, String tests) {
        List<String> input = List.of(before, after, tests);
        JsonNode kept = sampleReports.get(input);
        if (kept != null) {
            return kept;
        }
        JsonNode report = inTurn(input);
        // Only the shipped samples are kept, never what a visitor sent.
        if (samples.all().stream().anyMatch(s -> input.equals(List.of(s.before(), s.after(), s.tests())))
            && !report.get("verdict").asText().equals("unfinished")) {
            sampleReports.put(input, report);
        }
        return report;
    }

    private JsonNode inTurn(List<String> input) {
        if (turn.getQueueLength() >= MOST_WAITING) {
            throw new Refusal(409, BUSY);
        }
        try {
            if (!turn.tryAcquire(QUEUE_SECONDS, TimeUnit.SECONDS)) {
                throw new Refusal(409, BUSY);
            }
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new Refusal(409, "The check was interrupted. Try again.");
        }
        try {
            return run(input);
        } finally {
            turn.release();
        }
    }

    private JsonNode run(List<String> input) {
        Process process = null;
        try {
            ProcessBuilder builder = new ProcessBuilder(command).redirectError(ProcessBuilder.Redirect.DISCARD);
            builder.environment().clear();
            process = builder.start();
            Process started = process;
            CompletableFuture<byte[]> answer = CompletableFuture.supplyAsync(() -> {
                try {
                    return started.getInputStream().readAllBytes();
                } catch (IOException e) {
                    return new byte[0];
                }
            });
            try (DataOutputStream out = new DataOutputStream(process.getOutputStream())) {
                for (String text : input) {
                    byte[] bytes = text.getBytes(StandardCharsets.UTF_8);
                    out.writeInt(bytes.length);
                    out.write(bytes);
                }
            }
            if (!process.waitFor(KILL_SECONDS, TimeUnit.SECONDS)) {
                throw new Refusal(422, "The check was stopped after " + KILL_SECONDS + " seconds. Try a smaller change.");
            }
            if (process.exitValue() == OUT_OF_MEMORY) {
                throw new Refusal(422, "The code or a test used too much memory, so the check was stopped.");
            }
            if (process.exitValue() != 0) {
                throw new Refusal(422, "The check stopped without an answer. The code may be nested too deeply.");
            }
            return json.readTree(answer.join());
        } catch (IOException e) {
            throw new Refusal(422, "The check stopped without an answer. Try again.");
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new Refusal(409, "The check was interrupted. Try again.");
        } finally {
            if (process != null) {
                process.destroyForcibly();
            }
        }
    }
}
