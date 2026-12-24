package rescue;

import static org.assertj.core.api.Assertions.assertThat;

import com.sun.net.httpserver.HttpServer;
import java.net.InetSocketAddress;
import java.time.Duration;
import java.time.Instant;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.kafka.test.context.EmbeddedKafka;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

/** The two outside systems the hosted demo runs without: a Kafka broker and an OpenTelemetry collector. */
@SpringBootTest(properties = "KAFKA_BOOTSTRAP=${spring.embedded.kafka.brokers}", webEnvironment = SpringBootTest.WebEnvironment.NONE)
@EmbeddedKafka(partitions = 3, topics = Events.TOPIC)
@DirtiesContext
class KafkaAndCollectorTest {
    static final AtomicInteger TRACES = new AtomicInteger();
    static HttpServer collector;

    @Autowired Desk desk;
    @Autowired Events events;
    @Autowired Tracing tracing;
    @Autowired JdbcClient db;

    @DynamicPropertySource
    static void collector(DynamicPropertyRegistry registry) throws Exception {
        collector = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
        collector.createContext("/v1/traces", x -> {
            x.getRequestBody().readAllBytes();
            TRACES.incrementAndGet();
            x.sendResponseHeaders(200, -1);
            x.close();
        });
        collector.start();
        registry.add("OTEL_EXPORTER_OTLP_ENDPOINT", () -> "http://127.0.0.1:" + collector.getAddress().getPort());
    }

    @AfterAll
    static void stop() { collector.stop(0); }

    @Test
    void theLedgerIsBookedThroughTheBrokerAndARepeatChangesNothing() throws Exception {
        assertThat(events.onKafka()).isTrue();
        assertThat(ledgerReaches(3)).isTrue();
        db.sql("UPDATE outbox SET published = false").update();
        events.drain();
        desk.move("W-2004", Rules.Move.SPEED_UP, null);
        desk.mine(3, null);
        // W-2004, 2005 and 2006 follow the first three; 2007 and 2008 still wait.
        assertThat(ledgerReaches(6)).isTrue();
        Thread.sleep(500);
        assertThat(entries()).isEqualTo(6);
        tracing.flush();
        assertThat(TRACES.get()).isPositive();
    }

    private int entries() { return db.sql("SELECT count(*) FROM ledger_entry").query(Integer.class).single(); }

    private boolean ledgerReaches(int n) throws InterruptedException {
        var end = Instant.now().plus(Duration.ofSeconds(30));
        while (entries() < n && Instant.now().isBefore(end)) Thread.sleep(100);
        return entries() == n;
    }
}
