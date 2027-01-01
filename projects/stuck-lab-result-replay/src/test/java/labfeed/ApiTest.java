package labfeed;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.time.Duration;
import java.util.List;
import java.util.Map;
import java.util.function.Predicate;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

/** Each fault from start to proof, through the GraphQL API, on the real broker, database and consumer process. */
class ApiTest {
    private static final String FIELDS = """
            phase cause canRepair waiting stuckPartitions since exitCode
            partitions { partition lag stuck }
            record { correlationId partition field found body }
            blocker { application state }
            evidence { query matches lines follow followMatches }
            proof { sent stored setAside held redelivered doubles missing balanced }
            runbook { title text }""";

    private Incidents incidents;
    private Api api;

    @BeforeEach
    void start() throws Exception {
        String database = System.getenv("DATABASE_URL");
        try (var c = Store.connect(database, "test")) {
            Store.createSchema(c);
        }
        incidents = new Incidents(System.getenv("KAFKA_BOOTSTRAP"), database);
        api = new Api(incidents);
    }

    @AfterEach
    void stop() {
        incidents.closeAll();
    }

    @SuppressWarnings("unchecked")
    private <T> T call(String query, Map<String, Object> variables, String field) {
        Map<String, Object> response = api.execute(Map.of("query", query, "variables", variables));
        assertEquals(null, response.get("errors"));
        return (T) ((Map<String, Object>) response.get("data")).get(field);
    }

    private Map<String, Object> await(String session, Predicate<Map<String, Object>> done) throws InterruptedException {
        long end = System.nanoTime() + Duration.ofSeconds(60).toNanos();
        while (true) {
            Map<String, Object> i = call("query($s: ID!) { incident(session: $s) { " + FIELDS + " } }", Map.of("s", session), "incident");
            assertNotNull(i);
            if (done.test(i)) {
                return i;
            }
            assertTrue(System.nanoTime() < end, "timed out, last seen " + i);
            Thread.sleep(500);
        }
    }

    @ParameterizedTest
    @CsvSource({"BAD_RECORD,BAD_RECORD,1", "CONSUMER_DIES,CONSUMER_DOWN,3", "SLOW_DATABASE,DATABASE_BLOCKED,3"})
    void faultIsFoundRepairedAndProven(String fault, String cause, int stuckPartitions) throws Exception {
        Map<String, Object> opened = call("mutation($f: Fault!) { open(fault: $f) { session busy } }", Map.of("f", fault), "open");
        String session = (String) opened.get("session");

        Map<String, Object> stuck = await(session, i -> i.get("cause").equals(cause)
                && ((List<?>) i.get("stuckPartitions")).size() == stuckPartitions);
        assertTrue((boolean) stuck.get("canRepair"));
        assertTrue((int) stuck.get("waiting") > 0);
        Map<?, ?> evidence = (Map<?, ?>) stuck.get("evidence");
        assertTrue((int) evidence.get("matches") > 0);
        switch (fault) {
            case "BAD_RECORD" -> {
                assertEquals(List.of(2), stuck.get("stuckPartitions"));
                assertEquals("Observation.valueQuantity.value", ((Map<?, ?>) stuck.get("record")).get("field"));
            }
            case "CONSUMER_DIES" -> assertEquals(137, stuck.get("exitCode"));
            default -> assertEquals("care-report", ((Map<?, ?>) stuck.get("blocker")).get("application"));
        }

        call("mutation($s: ID!) { repair(session: $s) { phase } }", Map.of("s", session), "repair");
        Map<String, Object> done = await(session, i -> i.get("phase").equals("PROVEN"));
        Map<?, ?> proof = (Map<?, ?>) done.get("proof");
        assertEquals(true, proof.get("balanced"), proof.toString());
        assertEquals(0, proof.get("doubles"));
        assertEquals(0, proof.get("missing"));
        assertEquals((int) proof.get("sent"), (int) proof.get("stored") + (int) proof.get("setAside"));
        assertEquals(fault.equals("BAD_RECORD") ? 3 : 0, proof.get("setAside"));
        if (fault.equals("CONSUMER_DIES")) {
            assertTrue((int) proof.get("redelivered") > 0);
        }
        assertEquals(List.of(0, 0, 0), ((List<?>) done.get("partitions")).stream().map(p -> ((Map<?, ?>) p).get("lag")).toList());
        assertEquals(4, ((List<?>) done.get("runbook")).size());
    }

    @Test
    void oneRequestCannotStartSeveralIncidents() {
        String open = "open(fault: BAD_RECORD) { session }";
        Map<String, Object> response = api.execute(Map.of("query", "mutation { a: " + open + " b: " + open + " }"));
        assertNotNull(response.get("errors"));
        assertEquals(null, response.get("data"));
    }

    @Test
    void twoVisitorsHaveSeparateIncidentsAndAFullHouseSaysSo() throws Exception {
        String first = incidents.open(Incident.Fault.BAD_RECORD, null);
        String second = incidents.open(Incident.Fault.BAD_RECORD, null);
        await(first, i -> i.get("cause").equals("BAD_RECORD"));
        await(second, i -> i.get("cause").equals("BAD_RECORD"));
        call("mutation($s: ID!) { repair(session: $s) { phase } }", Map.of("s", first), "repair");
        await(first, i -> i.get("phase").equals("PROVEN"));
        assertEquals("LIVE", await(second, i -> true).get("phase"));
        String third = incidents.open(Incident.Fault.BAD_RECORD, null);
        assertNotNull(third);
        await(first, i -> true);
        await(second, i -> true);
        await(third, i -> true);
        assertEquals(null, incidents.open(Incident.Fault.BAD_RECORD, null));
        for (String s : List.of(first, second, third)) {
            incidents.open(Incident.Fault.BAD_RECORD, s);
        }
    }
}
