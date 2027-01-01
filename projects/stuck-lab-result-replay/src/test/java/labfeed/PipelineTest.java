package labfeed;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.sql.Connection;
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.function.BooleanSupplier;
import labfeed.Store.Outcome;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

/** Needs a real Kafka broker (KAFKA_BOOTSTRAP) and a real PostgreSQL (DATABASE_URL); ci.sh starts both. */
class PipelineTest {
    private final String session = "t" + UUID.randomUUID().toString().substring(0, 8);
    private final String bootstrap = require("KAFKA_BOOTSTRAP");
    private final String database = require("DATABASE_URL");
    private Feed feed;
    private Connection connection;
    private Store store;
    private ConsumerProcess consumer;

    private static String require(String name) {
        String value = System.getenv(name);
        if (value == null) {
            throw new IllegalStateException(name + " is not set");
        }
        return value;
    }

    @BeforeEach
    void open() throws Exception {
        connection = Store.connect(database, "test");
        Store.createSchema(connection);
        store = new Store(connection, session);
        feed = new Feed(bootstrap, "lab-" + session);
        feed.create();
    }

    @AfterEach
    void close() throws Exception {
        if (consumer != null) {
            consumer.kill();
        }
        feed.delete();
        store.close();
    }

    private ConsumerProcess start() throws Exception {
        return ConsumerProcess.start(bootstrap, feed.topic(), session, database);
    }

    private static void await(String what, BooleanSupplier done) throws InterruptedException {
        long end = System.nanoTime() + Duration.ofSeconds(40).toNanos();
        while (!done.getAsBoolean()) {
            assertTrue(System.nanoTime() < end, "timed out waiting for " + what);
            Thread.sleep(100);
        }
    }

    private long count(java.util.function.ToLongFunction<Store.Counts> of) {
        try {
            return of.applyAsLong(store.counts());
        } catch (java.sql.SQLException e) {
            throw new AssertionError(e);
        }
    }

    private void send(int partition, String id, String patient, String observation, int version, String value) {
        feed.send(partition, id, patient, Samples.observation(observation, patient, version, value));
    }

    private void sendGood(int n) {
        for (int i = 1; i <= n; i++) {
            send(i % 3, "LAB-" + i, "M-" + i % 3, "obs-" + i, 1, "1.5");
        }
    }

    @Test
    void killedBetweenStoreAndCommitThenRestartedAddsNothing() throws Exception {
        consumer = start();
        consumer.command("DIE_AFTER 5");
        sendGood(30);
        await("the consumer to store without committing", () -> consumer.saw("stored_offset_not_committed"));
        consumer.kill();
        long before = count(Store.Counts::feed);
        assertTrue(before >= 5 && before < 30, "stored before the kill: " + before);
        long committed = feed.committed(session).values().stream().mapToLong(Long::longValue).sum();
        assertTrue(committed < before, "the kill has to fall between store and commit");

        consumer = start();
        await("all 30 stored", () -> count(Store.Counts::stored) == 30);
        await("lag zero", () -> feed.lag(session) == 0);
        assertEquals(30, count(Store.Counts::feed));
        assertEquals(0, count(Store.Counts::doubles));
        assertEquals(before - committed, count(Store.Counts::redelivered));
    }

    @Test
    void replayingTheWholeTopicTwiceAddsNothing() throws Exception {
        sendGood(12);
        consumer = start();
        await("12 stored and committed", () -> count(Store.Counts::stored) == 12 && feed.lag(session) == 0);
        for (int replay = 1; replay <= 2; replay++) {
            consumer.kill();
            await("the group to empty", () -> feed.members(session) == 0);
            feed.rewind(session);
            consumer = start();
            long expected = 12L * replay;
            await("replay " + replay, () -> count(Store.Counts::redelivered) == expected);
        }
        assertEquals(12, count(Store.Counts::feed));
        assertEquals(0, count(Store.Counts::doubles));
    }

    @Test
    void anOlderVersionNeverOverwritesANewerOne() throws Exception {
        // FHIR version ids have no order, so the later change is the one with the later meta.lastUpdated.
        String newer = Samples.observation("o", "M-1", 1, "2", "2027-01-01T10:00:05Z");
        String older = Samples.observation("o", "M-1", 9, "1", "2027-01-01T11:00:00+02:00");
        assertEquals(Outcome.STORED, store.apply(new Message("A", "M-1", 0, 0, newer)));
        assertEquals(Outcome.OLDER, store.apply(new Message("B", "M-1", 0, 1, older)));
        assertEquals(Instant.parse("2027-01-01T10:00:05Z"), store.updatedAt("Observation", "o"));
        assertEquals(1, store.counts().feed());
    }

    @Test
    void aBadRecordStopsOnlyItsOwnPartitionAndLaterRecordsOfThatPatientWaitBehindIt() throws Exception {
        send(0, "OK-0", "M-0", "a", 1, "1");
        send(2, "BAD", "M-2", "b", 1, "\"<0.01\"");
        send(2, "FIX", "M-2", "b", 2, "0.01");
        send(2, "OTHER", "M-5", "c", 1, "3");
        send(1, "OK-1", "M-1", "d", 1, "1");
        consumer = start();
        await("the bad record to fail", () -> consumer.saw("record_failed"));
        await("the other partitions", () -> count(Store.Counts::stored) == 2);
        assertEquals(3, feed.lag(session));

        consumer.command("SET_ASIDE 2 0");
        await("lag zero", () -> feed.lag(session) == 0);
        assertEquals(3, count(Store.Counts::stored));
        assertEquals(2, count(Store.Counts::setAside));
        assertEquals(1, count(Store.Counts::held));
        assertEquals(null, store.updatedAt("Observation", "b"), "the correction must not arrive before what it corrects");
        Map<String, Object> line = LogSearch.run("event=record_held correlationId=FIX", consumer.lines()).getFirst();
        assertEquals("BAD", line.get("waitingBehind"));
        assertEquals(List.of(), LogSearch.run("event=record_held correlationId=OTHER", consumer.lines()));
    }
}
