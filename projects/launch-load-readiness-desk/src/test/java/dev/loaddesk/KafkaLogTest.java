package dev.loaddesk;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import org.springframework.kafka.test.EmbeddedKafkaBroker;
import org.springframework.kafka.test.EmbeddedKafkaKraftBroker;

/** The broker adapter against a real embedded Kafka broker. */
class KafkaLogTest {
    static EmbeddedKafkaBroker broker;

    @BeforeAll
    static void start() {
        broker = new EmbeddedKafkaKraftBroker(1, 1);
        broker.brokerProperties(java.util.Map.of("offsets.topic.num.partitions", "1"));
        broker.afterPropertiesSet();
    }

    @AfterAll
    static void stop() {
        broker.destroy();
    }

    @Test
    void uncommittedRecordsComeBackAfterARestart() {
        try (var log = new KafkaLog(broker.getBrokersAsString(), 2)) {
            for (int i = 0; i < 5; i++) log.send(1, "d1", "d1," + i + ",0");
            log.flush();
            assertEquals(List.of(), log.poll(0, 10));
            assertEquals(List.of("d1,0,0", "d1,1,0"), log.poll(1, 2));
            log.commit(1);
            assertEquals(List.of("d1,2,0", "d1,3,0"), log.poll(1, 2));
            log.restart(1);
            assertEquals(List.of("d1,2,0", "d1,3,0", "d1,4,0"), log.poll(1, 10));
        }
    }
}
