package ringcheck.core;

import com.fasterxml.jackson.annotation.JsonInclude;
import java.time.Instant;
import java.util.HashSet;
import java.util.List;

/** What a device reports that it holds. driftSeconds is positive when its clock runs ahead. */
@JsonInclude(JsonInclude.Include.NON_EMPTY)
public record Held(int version, String firmware, int driftSeconds, List<Alarm> alarms, ClockRule clock,
                   List<RingAt> ringAt, Instant ringAtUntil) {
    public Held {
        Firmware.parse(firmware);
        if (clock == null) throw new BadInput("reported needs a clock with tz or offsetMinutes.");
        alarms = alarms == null ? List.of() : List.copyOf(alarms);
        ringAt = ringAt == null ? List.of() : List.copyOf(ringAt);
        if (!ringAt.isEmpty() && ringAtUntil == null) throw new BadInput("ringAt needs ringAtUntil.");
        if (Math.abs(driftSeconds) > 86_400) throw new BadInput("driftSeconds must be within one day.");
    }

    /** A device ignores a version it already has. A document it takes also sets its clock. */
    public Held apply(Document d) {
        if (d.version() <= version) return this;
        return new Held(d.version(), firmware, 0, d.alarms(), d.clock(), d.ringAt(), d.ringAtUntil());
    }

    /** Whether the content arrived, whatever version number the device claims. */
    public boolean carries(Document d) {
        return new HashSet<>(alarms).equals(new HashSet<>(d.alarms())) && clock.equals(d.clock())
                && new HashSet<>(ringAt).equals(new HashSet<>(d.ringAt()));
    }
}
