package labfeed;

import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.sql.Connection;
import java.sql.SQLException;
import java.sql.Statement;
import java.time.Duration;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentLinkedQueue;
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.apache.kafka.clients.consumer.KafkaConsumer;
import org.apache.kafka.clients.consumer.OffsetAndMetadata;
import org.apache.kafka.common.TopicPartition;
import org.apache.kafka.common.serialization.StringDeserializer;

/**
 * The consumer service, run as its own process so that it can be killed. It reads one topic, writes
 * each record to PostgreSQL, and only then commits the offset. Commands arrive on standard input.
 */
public final class Worker {
    private static final long RETRY_NANOS = Duration.ofSeconds(3).toNanos();

    private final Store store;
    private final KafkaConsumer<String, String> consumer;
    private final ConcurrentLinkedQueue<String> commands = new ConcurrentLinkedQueue<>();
    private final Map<TopicPartition, Long> retryAt = new HashMap<>();
    private final Map<TopicPartition, Integer> attempts = new HashMap<>();
    private String setAside = "";
    private int dieAfter = -1;

    private Worker(Store store, KafkaConsumer<String, String> consumer) {
        this.store = store;
        this.consumer = consumer;
    }

    public static void main(String[] args) throws Exception {
        String bootstrap = args[0];
        String topic = args[1];
        String session = args[2];
        Connection connection = Store.connect(System.getenv("DATABASE_URL"), "lab-consumer-" + session);
        try (Statement s = connection.createStatement()) {
            // A write that waits longer than this is logged as failed and tried again.
            s.execute("SET lock_timeout = '2500ms'");
        }
        Map<String, Object> config = Map.of(
                "bootstrap.servers", bootstrap,
                "group.id", Feed.group(session),
                "enable.auto.commit", false,
                "auto.offset.reset", "earliest",
                "max.poll.records", 30,
                "session.timeout.ms", 3000,
                "heartbeat.interval.ms", 500,
                "fetch.max.bytes", 1_000_000);
        try (Store store = new Store(connection, session);
                var consumer = new KafkaConsumer<>(config, new StringDeserializer(), new StringDeserializer())) {
            Worker worker = new Worker(store, consumer);
            worker.listen();
            consumer.subscribe(List.of(topic));
            log("INFO", "started", "group", Feed.group(session));
            worker.run();
        }
    }

    private static synchronized void log(String level, String event, Object... pairs) {
        System.out.println(Json.write(Json.line("lab-consumer", level, event, pairs)));
        System.out.flush();
    }

    private void listen() {
        Thread t = new Thread(() -> {
            try (var in = new BufferedReader(new InputStreamReader(System.in, StandardCharsets.UTF_8))) {
                for (String line = in.readLine(); line != null; line = in.readLine()) {
                    commands.add(line);
                }
            } catch (IOException e) {
                log("ERROR", "command_channel_closed");
            }
            // The parent is gone: nobody could stop this process later.
            Runtime.getRuntime().halt(0);
        });
        t.setDaemon(true);
        t.start();
    }

    private void run() throws InterruptedException {
        while (true) {
            obey();
            resumeDue();
            var records = consumer.poll(Duration.ofMillis(200));
            Map<TopicPartition, OffsetAndMetadata> done = new HashMap<>();
            boolean databaseFailed = false;
            for (TopicPartition partition : records.partitions()) {
                for (ConsumerRecord<String, String> record : records.records(partition)) {
                    if (databaseFailed || !handle(partition, Feed.message(record))) {
                        consumer.seek(partition, record.offset());
                        break;
                    }
                    done.put(partition, new OffsetAndMetadata(record.offset() + 1));
                }
                databaseFailed |= databaseDown;
            }
            databaseDown = false;
            if (!done.isEmpty()) {
                commit(done);
            }
        }
    }

    private boolean databaseDown;

    private void commit(Map<TopicPartition, OffsetAndMetadata> done) {
        try {
            consumer.commitSync(done);
            Map<String, Long> positions = new java.util.TreeMap<>();
            done.forEach((p, o) -> positions.put(String.valueOf(p.partition()), o.offset()));
            log("INFO", "offsets_committed", "offsets", positions);
        } catch (org.apache.kafka.clients.consumer.CommitFailedException e) {
            // The records come again and are recognised by their message ids.
            log("WARN", "commit_refused");
        }
    }

    /** True when the record is dealt with and its offset may be committed. */
    private boolean handle(TopicPartition partition, Message m) throws InterruptedException {
        long begun = System.nanoTime();
        try {
            String key = m.partition() + " " + m.offset();
            Store.Outcome outcome;
            try {
                outcome = store.apply(m);
            } catch (BadRecord bad) {
                if (!setAside.equals(key)) {
                    int attempt = attempts.merge(partition, 1, Integer::sum);
                    log("ERROR", "record_failed", "correlationId", m.id(), "partition", m.partition(), "offset", m.offset(),
                            "field", bad.field, "expected", bad.expected, "found", bad.found, "attempt", attempt);
                    consumer.pause(List.of(partition));
                    retryAt.put(partition, System.nanoTime() + RETRY_NANOS);
                    return false;
                }
                outcome = store.setAside(m, bad.getMessage());
            }
            attempts.remove(partition);
            String event = switch (outcome) {
                case STORED -> "record_stored";
                case OLDER -> "record_older_than_stored";
                case DUPLICATE -> "duplicate_skipped";
                case HELD -> "record_held";
                case SET_ASIDE -> "record_set_aside";
            };
            List<Object> fields = new ArrayList<>(List.of("correlationId", m.id(), "partition", m.partition(), "offset", m.offset()));
            if (outcome == Store.Outcome.HELD) {
                fields.add("waitingBehind");
                fields.add(store.setAsideList(1000).stream().filter(a -> a.messageId().equals(m.id())).findFirst().orElseThrow().waitingBehind());
            }
            log("INFO", event, fields.toArray());
            if (outcome == Store.Outcome.STORED && dieAfter > 0 && --dieAfter == 0) {
                log("WARN", "stored_offset_not_committed", "correlationId", m.id(), "partition", m.partition(), "offset", m.offset());
                // Waits here, between the database commit and the offset commit, to be killed.
                Thread.sleep(Long.MAX_VALUE);
            }
            return true;
        } catch (SQLException e) {
            log("ERROR", "db_write_failed", "correlationId", m.id(), "partition", m.partition(), "offset", m.offset(),
                    "waitedMs", (System.nanoTime() - begun) / 1_000_000, "sqlState", e.getSQLState(), "error", e.getMessage().lines().findFirst().orElse(""));
            databaseDown = true;
            Thread.sleep(300);
            return false;
        }
    }

    private void obey() {
        for (String command = commands.poll(); command != null; command = commands.poll()) {
            String[] word = command.split(" ");
            if (word[0].equals("SET_ASIDE")) {
                setAside = word[1] + " " + word[2];
                retryAt.replaceAll((p, at) -> System.nanoTime());
                log("INFO", "set_aside_requested", "partition", Integer.parseInt(word[1]), "offset", Long.parseLong(word[2]));
            } else if (word[0].equals("DIE_AFTER")) {
                dieAfter = Integer.parseInt(word[1]);
            }
        }
    }

    private void resumeDue() {
        var due = retryAt.entrySet().stream().filter(e -> System.nanoTime() >= e.getValue()).map(Map.Entry::getKey).toList();
        for (TopicPartition p : due) {
            retryAt.remove(p);
            if (consumer.assignment().contains(p)) {
                consumer.resume(List.of(p));
            }
        }
    }
}
