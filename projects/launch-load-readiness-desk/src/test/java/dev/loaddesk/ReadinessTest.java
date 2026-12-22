package dev.loaddesk;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class ReadinessTest {
    private final Program bike = Program.ALL.get(0);

    private final Ingest.Counts clean = new Ingest.Counts(3, 2997, 0, 3, 0);

    @Test
    void consumersBeyondPartitionsAddNothing() {
        var result = Readiness.judge(bike, new Design(2, 10, 100, true, true), clean);
        assertEquals(8332, result.capacityPerSecond());
        assertFalse(result.ready());
        assertTrue(result.gates().get(0).finding().contains("8 consumers sit idle"));
    }

    @Test
    void readyNeedsPeakRoom() {
        assertFalse(Readiness.judge(bike, new Design(24, 3, 500, true, true), clean).ready());
        assertTrue(Readiness.judge(bike, new Design(24, 4, 500, true, true), clean).ready());
    }

    @Test
    void thePilotDesignCarriesThePilotFleetOnly() {
        int capacity = Readiness.judge(bike, Design.PILOT, clean).capacityPerSecond();
        assertTrue(capacity > bike.pilotPerSecond() * Readiness.PEAK);
        assertTrue(capacity < bike.launchPerSecond());
    }

    @Test
    void unreadablePayloadIsRejected() {
        assertNull(Ingest.parse("d1,??,firmware-garbage"));
    }
}
