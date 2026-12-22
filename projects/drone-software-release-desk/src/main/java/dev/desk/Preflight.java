package dev.desk;

import dev.desk.Model.Drone;
import dev.desk.Model.Release;
import java.util.ArrayList;
import java.util.List;

/** Why an aircraft may not be sent an update right now. An empty list means it may. */
public final class Preflight {
    public static final int MIN_LINK_PCT = 60;
    public static final long STALE_AFTER_MS = 120_000;

    private Preflight() {}

    public static List<String> blockers(Drone d, Release r, long now) {
        var out = new ArrayList<String>();
        if (now - d.lastSeen() > STALE_AFTER_MS) out.add("no telemetry for over 2 minutes");
        if (!r.hardware().contains(d.hardware())) out.add("release not built for " + d.hardware());
        if (d.inFlight()) out.add("in flight");
        else if (d.armed()) out.add("motors armed");
        if (d.battery() < r.minBattery()) out.add("battery " + d.battery() + "%, needs " + r.minBattery() + "%");
        if (d.link() < MIN_LINK_PCT) out.add("radio link " + d.link() + "%, needs " + MIN_LINK_PCT + "%");
        return out;
    }
}
