package ringcheck.core;

import com.fasterxml.jackson.annotation.JsonInclude;
import java.time.Instant;
import java.util.List;

/** The shadow document the cloud sends. Exact ring times, when present, replace the recurring rule from ringAtFrom until ringAtUntil. */
@JsonInclude(JsonInclude.Include.NON_EMPTY)
public record Document(int version, List<Alarm> alarms, ClockRule clock, List<RingAt> ringAt, Instant ringAtFrom, Instant ringAtUntil) {
    public Document {
        alarms = List.copyOf(alarms);
        ringAt = ringAt == null ? List.of() : List.copyOf(ringAt);
    }

    public static Document plain(int version, Wish wish, Firmware firmware, Instant now) {
        return new Document(version, wish.alarms(), ClockRule.forFirmware(firmware, wish.zone(), now), List.of(), null, null);
    }

    public Document withRingTimes(List<RingAt> times, Instant from, Instant until) {
        return new Document(version, alarms, clock, times, from, until);
    }
}
