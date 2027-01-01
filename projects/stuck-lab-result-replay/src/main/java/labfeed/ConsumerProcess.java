package labfeed;

import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.List;
import java.util.Map;
import java.util.concurrent.TimeUnit;
import java.util.function.Consumer;

/** A running consumer service: its process, its log lines and its command channel. */
final class ConsumerProcess {
    private static final int KEPT_LINES = 1500;

    private final Process process;
    private final Deque<Map<String, Object>> lines = new ArrayDeque<>();

    private ConsumerProcess(Process process) {
        this.process = process;
    }

    static ConsumerProcess start(String bootstrap, String topic, String session, String database) throws IOException {
        return start(bootstrap, topic, session, database, line -> {});
    }

    static ConsumerProcess start(String bootstrap, String topic, String session, String database, Consumer<Map<String, Object>> onLine)
            throws IOException {
        String java = Path.of(System.getProperty("java.home"), "bin", "java").toString();
        ProcessBuilder builder = new ProcessBuilder(java, "-Xms16m", "-Xmx32m", "-XX:+UseSerialGC", "-XX:TieredStopAtLevel=1",
                "-Xss512k", "-XX:ReservedCodeCacheSize=24m", "-cp", System.getProperty("java.class.path"),
                Worker.class.getName(), bootstrap, topic, session);
        builder.environment().put("DATABASE_URL", database);
        builder.environment().remove("JAVA_TOOL_OPTIONS");
        builder.redirectError(ProcessBuilder.Redirect.INHERIT);
        ConsumerProcess consumer = new ConsumerProcess(builder.start());
        Thread reader = new Thread(() -> consumer.read(onLine), "consumer-log");
        reader.setDaemon(true);
        reader.start();
        return consumer;
    }

    private void read(Consumer<Map<String, Object>> onLine) {
        try (var in = new BufferedReader(new InputStreamReader(process.getInputStream(), StandardCharsets.UTF_8))) {
            for (String text = in.readLine(); text != null; text = in.readLine()) {
                Map<String, Object> line = Json.read(text);
                if (line != null) {
                    add(line);
                    onLine.accept(line);
                }
            }
        } catch (IOException e) {
            // The stream closes under the reader when the process is killed.
        }
    }

    synchronized void add(Map<String, Object> line) {
        lines.add(line);
        if (lines.size() > KEPT_LINES) {
            lines.removeFirst();
        }
    }

    synchronized List<Map<String, Object>> lines() {
        return List.copyOf(lines);
    }

    boolean saw(String event) {
        return lines().stream().anyMatch(l -> event.equals(l.get("event")));
    }

    void command(String line) {
        try {
            OutputStream out = process.getOutputStream();
            out.write((line + "\n").getBytes(StandardCharsets.UTF_8));
            out.flush();
        } catch (IOException e) {
            throw new IllegalStateException("the consumer is not running", e);
        }
    }

    boolean alive() {
        return process.isAlive();
    }

    /** SIGKILL: no shutdown hook runs, nothing is committed on the way out. Returns the exit code. */
    int kill() {
        process.destroyForcibly();
        try {
            if (!process.waitFor(10, TimeUnit.SECONDS)) {
                throw new IllegalStateException("the consumer did not die");
            }
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
        return process.isAlive() ? -1 : process.exitValue();
    }
}
