package dev.desk;

import static org.assertj.core.api.Assertions.assertThat;

import dev.desk.Model.Drone;
import dev.desk.Model.Release;
import java.util.List;
import org.junit.jupiter.api.Test;

class PreflightTest {
    private final Release release = new Release("2.4.0", "n", List.of("rev A"), 50, true, true, true);

    @Test
    void readyAircraftHasNoBlockers() {
        assertThat(Preflight.blockers(drone("rev A", 50, false, false, 60, 1000), release, 1000)).isEmpty();
    }

    @Test
    void everyReasonIsListed() {
        assertThat(Preflight.blockers(drone("rev B", 49, true, true, 59, 0), release, Preflight.STALE_AFTER_MS + 1))
            .containsExactly("no telemetry for over 2 minutes", "release not built for rev B", "in flight",
                "battery 49%, needs 50%", "radio link 59%, needs 60%");
    }

    @Test
    void armedOnTheGroundIsHeld() {
        assertThat(Preflight.blockers(drone("rev A", 90, true, false, 90, 0), release, 0)).containsExactly("motors armed");
    }

    private Drone drone(String hw, int battery, boolean armed, boolean inFlight, int link, long seen) {
        return new Drone("KT-99", hw, "u", "2.3.2", battery, armed, inFlight, link, seen);
    }
}
