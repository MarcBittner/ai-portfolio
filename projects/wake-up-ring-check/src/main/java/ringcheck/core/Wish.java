package ringcheck.core;

import java.time.ZoneId;
import java.util.List;

/** What the customer set in the phone app. */
public record Wish(ZoneId zone, List<Alarm> alarms) {
    public Wish {
        alarms = List.copyOf(alarms);
    }
}
