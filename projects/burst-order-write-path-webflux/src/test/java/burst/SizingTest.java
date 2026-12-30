package burst;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class SizingTest {
    @Test
    void podsBacklogAndDrainTimeFollowTheInputs() {
        Sizing.Plan p = Sizing.plan(new Sizing.Input(200, 2000, 120, 500, 2, 500, 1000, 24));
        assertEquals(2, p.minPods());
        assertEquals(7, p.maxPods());
        assertEquals(1000, p.writerRowsPerSecond());
        assertEquals(120_000, p.backlogAtPeak());
        assertEquals(150, p.drainSeconds());
        assertTrue(p.kubernetes().contains("maxReplicas: 7"));
        assertTrue(p.k6().contains("rate(2000, '120s')"));
    }

    @Test
    void writersSlowerThanSteadyTrafficNeverDrain() {
        Sizing.Plan p = Sizing.plan(new Sizing.Input(800, 2000, 60, 500, 1, 500, 1000, 1));
        assertNull(p.drainSeconds());
        assertTrue(p.warnings().get(0).contains("without end"));
    }
}
