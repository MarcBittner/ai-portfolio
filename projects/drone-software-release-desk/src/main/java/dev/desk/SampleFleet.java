package dev.desk;

import dev.desk.Model.Drone;
import dev.desk.Model.Release;
import java.time.Clock;
import java.util.List;
import org.springframework.stereotype.Component;

/** Invented aircraft and releases, plus a stand-in for the aircraft that answer an update order. */
@Component
public class SampleFleet {
    static final String SILENT = "KT-11";

    private final Store store;
    private final RolloutService rollouts;
    private final Clock clock;

    public SampleFleet(Store store, RolloutService rollouts, Clock clock) {
        this.store = store;
        this.rollouts = rollouts;
        this.clock = clock;
    }

    public synchronized void reset() {
        store.clear();
        drone("KT-01", "rev A", "Survey team 1", 92, false, false, 96);
        drone("KT-02", "rev A", "Survey team 1", 81, false, false, 88);
        drone("KT-03", "rev A", "Survey team 1", 34, false, false, 91);
        drone("KT-04", "rev B", "Survey team 2", 88, false, false, 94);
        drone("KT-05", "rev B", "Survey team 2", 76, false, true, 72);
        drone("KT-06", "rev B", "Survey team 2", 90, true, false, 97);
        drone("KT-07", "rev A", "Training flight", 67, false, false, 85);
        drone("KT-08", "rev B", "Training flight", 83, false, false, 41);
        drone("KT-09", "rev A", "Training flight", 95, false, false, 99);
        drone("KT-10", "rev B", "Training flight", 71, false, false, 90);
        store.save(new Drone(SILENT, "rev A", "Training flight", "2.3.2", 77, false, false, 82, clock.millis() - 3_600_000));
        var both = List.of("rev A", "rev B");
        store.add(new Release("2.4.0", "New camera stabiliser and position hold", both, 50, true, true, true));
        store.add(new Release("2.4.1", "2.4.0 with the rev B motion sensor start-up fix", both, 50, true, true, true));
        store.add(new Release("2.5.0", "Return-to-home rewrite", both, 60, true, false, true));
    }

    /** Each aircraft with an open order installs and self-tests. On 2.4.0 the rev B motion sensor fails to start. */
    public synchronized int report() {
        var rollout = store.latestRollout().orElse(null);
        if (rollout == null) return 0;
        int reported = 0;
        for (var order : store.orders(rollout.id())) {
            var open = rollouts.openOrder(order.droneId());
            if (open.isEmpty()) continue;
            var drone = store.drone(order.droneId()).orElseThrow();
            boolean fails = rollout.version().equals("2.4.0") && drone.hardware().equals("rev B");
            rollouts.result(drone.id(), !fails, fails ? "motion sensor did not calibrate" : "self-test passed");
            reported++;
        }
        return reported;
    }

    private void drone(String id, String hardware, String unit, int battery, boolean armed, boolean inFlight, int link) {
        store.save(new Drone(id, hardware, unit, "2.3.2", battery, armed, inFlight, link, clock.millis()));
    }
}
