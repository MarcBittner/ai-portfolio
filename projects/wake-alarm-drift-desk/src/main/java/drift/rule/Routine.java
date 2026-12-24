package drift.rule;

import java.time.DayOfWeek;
import java.time.LocalTime;
import java.time.ZoneId;
import java.util.Set;

/** The wake alarm as the customer saved it. */
public record Routine(LocalTime wake, Set<DayOfWeek> days, boolean on, ZoneId zone) {
    public Routine {
        days = Set.copyOf(days);
    }
}
