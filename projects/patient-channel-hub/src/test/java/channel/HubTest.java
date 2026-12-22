package channel;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import org.junit.jupiter.api.Test;

class HubTest {
    private static JsonNode bundle(String name) throws Exception {
        try (var in = HubTest.class.getResourceAsStream("/bundles/" + name + ".json")) {
            return new ObjectMapper().readTree(in);
        }
    }

    private static long count(List<Hub.Outcome> out, String result) {
        return out.stream().filter(o -> o.result().equals(result)).count();
    }

    @Test
    void redeliveryAndOldVersionsChangeNothing() throws Exception {
        Hub hub = new Hub();
        var first = hub.ingest("lakeside", bundle("lakeside"));
        assertEquals(1, count(first, "stale"));
        var before = hub.timeline("p-100");
        assertEquals(3, before.size());
        var again = hub.ingest("lakeside", bundle("lakeside"));
        assertEquals(0, count(again, "added"));
        assertEquals(before, hub.timeline("p-100"));
    }

    @Test
    void concurrentRedeliveryAppliesEachResourceOnce() throws Exception {
        Hub hub = new Hub();
        JsonNode b = bundle("lakeside");
        int added = 0;
        try (var pool = Executors.newVirtualThreadPerTaskExecutor()) {
            List<Future<List<Hub.Outcome>>> runs = new ArrayList<>();
            for (int i = 0; i < 50; i++) {
                runs.add(pool.submit(() -> hub.ingest("lakeside", b)));
            }
            for (var r : runs) {
                added += (int) count(r.get(), "added");
            }
        }
        assertEquals(4, added);
    }

    @Test
    void unknownPatientIsHeldAndNameAloneNeverLinks() throws Exception {
        Hub hub = new Hub();
        hub.ingest("hillcrest", bundle("hillcrest"));
        assertEquals(2, hub.timeline("p-100").size());
        assertEquals(2, hub.held().size());
        assertThrows(IllegalStateException.class, () -> hub.link("hillcrest", "HC-5550", "p-100"));
        hub.link("hillcrest", "HC-9921", "p-100");
        assertEquals(3, hub.timeline("p-100").size());
        assertEquals(1, hub.held().size());
    }

    @Test
    void writeBackSurvivesAnOutageAndArrivesOnce() throws Exception {
        Hub hub = new Hub();
        hub.ingest("hillcrest", bundle("hillcrest"));
        hub.setOnline("hillcrest", false);
        assertEquals("retrying", hub.confirm("p-100", "hillcrest", "a-700").state());
        hub.confirm("p-100", "hillcrest", "a-700");
        hub.setOnline("hillcrest", true);
        hub.confirm("p-100", "hillcrest", "a-700");
        hub.deliver(true);
        assertEquals("delivered", hub.outbox().get(0).state());
        assertEquals(1, hub.emrReceived().get("confirm:hillcrest:a-700"));
    }

    @Test
    void anotherPatientsAppointmentCannotBeConfirmed() throws Exception {
        Hub hub = new Hub();
        hub.ingest("lakeside", bundle("lakeside"));
        assertThrows(IllegalArgumentException.class, () -> hub.confirm("p-100", "lakeside", "a-150"));
    }
}
