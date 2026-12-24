package drift.rule;

import com.fasterxml.jackson.annotation.JsonFormat;
import com.fasterxml.jackson.annotation.JsonInclude;
import com.fasterxml.jackson.annotation.JsonProperty;

import java.time.DayOfWeek;
import java.time.LocalTime;
import java.time.ZoneId;
import java.util.Collections;
import java.util.Set;
import java.util.TreeSet;

/** The message that tells a device what to hold. It carries an offset or a zone, whichever the firmware understands. */
@JsonInclude(JsonInclude.Include.NON_NULL)
public record Desired(long revision, @JsonProperty("wakeTime") @JsonFormat(pattern = "HH:mm") LocalTime wake, Set<DayOfWeek> days,
                      @JsonProperty("enabled") boolean on, Integer utcOffsetMinutes, ZoneId zone) {
    public Desired {
        days = Collections.unmodifiableSet(new TreeSet<>(days));
    }
}
