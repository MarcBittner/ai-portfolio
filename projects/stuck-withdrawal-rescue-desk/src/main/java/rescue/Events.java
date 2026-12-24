package rescue;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import jakarta.annotation.PreDestroy;
import java.time.Duration;
import java.util.List;
import java.util.Map;
import java.util.concurrent.TimeUnit;
import org.apache.kafka.clients.consumer.KafkaConsumer;
import org.apache.kafka.clients.producer.KafkaProducer;
import org.apache.kafka.clients.producer.ProducerRecord;
import org.apache.kafka.common.errors.WakeupException;
import org.apache.kafka.common.serialization.StringDeserializer;
import org.apache.kafka.common.serialization.StringSerializer;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.core.env.Environment;
import org.springframework.dao.DataAccessException;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;
import org.springframework.transaction.support.TransactionTemplate;

/**
 * Events are written to the outbox in the same transaction as the change they describe, then published.
 * A crash in between publishes twice, never not at all, so the ledger that reads them ignores repeats.
 */
@Component
public class Events {
    static final String TOPIC = "withdrawal-events";
    private static final Logger log = LoggerFactory.getLogger(Events.class);

    public record Event(String id, String run, String withdrawal, String type, String detail, long amount) {}

    private record Row(long id, String run, String withdrawalId, String type, String detail, long amount) {}

    private final JdbcClient db;
    private final TransactionTemplate tx;
    private final ObjectMapper json;
    private final KafkaProducer<String, String> producer;
    private final KafkaConsumer<String, String> consumer;
    private Thread reader;
    private volatile boolean closing;

    public Events(JdbcClient db, TransactionTemplate tx, ObjectMapper json, Environment env) {
        this.db = db;
        this.tx = tx;
        this.json = json;
        String brokers = env.getProperty("KAFKA_BOOTSTRAP");
        if (brokers == null || brokers.isBlank()) {
            producer = null;
            consumer = null;
            return;
        }
        producer = new KafkaProducer<>(Map.of("bootstrap.servers", brokers, "acks", "all", "enable.idempotence", true,
                "delivery.timeout.ms", 10_000, "request.timeout.ms", 5_000, "max.block.ms", 5_000),
                new StringSerializer(), new StringSerializer());
        consumer = new KafkaConsumer<>(Map.of("bootstrap.servers", brokers, "group.id", "ledger",
                "auto.offset.reset", "earliest", "enable.auto.commit", false),
                new StringDeserializer(), new StringDeserializer());
        reader = new Thread(this::read, "ledger-consumer");
        reader.start();
    }

    public boolean onKafka() { return producer != null; }

    void add(String run, String withdrawal, String type, String detail, long amount) {
        db.sql("INSERT INTO outbox (run, withdrawal_id, type, detail, amount) VALUES (?,?,?,?,?)")
                .params(run, withdrawal, type, detail, amount).update();
    }

    /** Publishes what is waiting, oldest first. Also runs on a timer, for what a crash or a dead broker left behind. */
    @Scheduled(fixedDelay = 5, initialDelay = 20, timeUnit = TimeUnit.SECONDS)
    public void drain() {
        try {
            tx.executeWithoutResult(s -> {
                List<Row> waiting = db.sql("""
                        SELECT id, run, withdrawal_id, type, detail, amount FROM outbox
                        WHERE NOT published ORDER BY id LIMIT 200 FOR UPDATE""").query(Row.class).list();
                for (Row r : waiting) {
                    publish(new Event(r.run() + ":" + r.id(), r.run(), r.withdrawalId(), r.type(), r.detail(), r.amount()));
                    db.sql("UPDATE outbox SET published = true WHERE id = ?").param(r.id()).update();
                }
            });
        } catch (RuntimeException e) {
            log.warn("events stay in the outbox: {}", e.toString());
        }
    }

    private void publish(Event e) {
        if (producer == null) {
            post(e);
            return;
        }
        try {
            producer.send(new ProducerRecord<>(TOPIC, e.withdrawal(), json.writeValueAsString(e))).get(10, TimeUnit.SECONDS);
        } catch (Exception x) {
            throw new IllegalStateException("Kafka did not take the event", x);
        }
    }

    private void read() {
        try {
            consumer.subscribe(List.of(TOPIC));
            while (true) {
                var batch = consumer.poll(Duration.ofSeconds(1));
                for (var r : batch) handle(r.value());
                if (!batch.isEmpty()) consumer.commitSync();
            }
        } catch (WakeupException | InterruptedException stop) {
            log.info("ledger consumer stopped");
        } finally {
            consumer.close();
        }
    }

    /** An unreadable event is logged and passed over; a database that is away is waited for. */
    private void handle(String value) throws InterruptedException {
        Event event;
        try {
            event = json.readValue(value, Event.class);
        } catch (JsonProcessingException e) {
            log.error("skipped an unreadable event: {}", e.getOriginalMessage());
            return;
        }
        while (!closing) {
            try {
                post(event);
                return;
            } catch (DataAccessException e) {
                log.warn("ledger not reachable, trying again: {}", e.toString());
                Thread.sleep(1_000);
            }
        }
        throw new WakeupException();
    }

    /** The ledger: one entry per withdrawal, written when its payment is final. */
    void post(Event e) {
        if (!e.type().equals("paid")) return;
        db.sql("""
                INSERT INTO ledger_entry (event_id, withdrawal_id, amount)
                SELECT ?, ?, ? FROM wallet WHERE run = ? ON CONFLICT DO NOTHING""")
                .params(e.id(), e.withdrawal(), e.amount(), e.run()).update();
    }

    @PreDestroy
    void close() throws InterruptedException {
        if (producer == null) return;
        closing = true;
        consumer.wakeup();
        reader.join(5_000);
        producer.close(Duration.ofSeconds(2));
    }
}
