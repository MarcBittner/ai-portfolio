package ringcheck.core;

import com.fasterxml.jackson.annotation.JsonInclude;
import java.time.Instant;
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;

/** How a device turns wall-clock time into an instant: a POSIX TZ string, or a fixed offset it cannot change by itself. */
@JsonInclude(JsonInclude.Include.NON_NULL)
public record ClockRule(String tz, Integer offsetMinutes) {
    public ClockRule {
        if ((tz == null) == (offsetMinutes == null)) throw new BadInput("A device clock needs either tz or offsetMinutes.");
        if (tz != null) PosixTz.parse(tz);
        else if (Math.abs(offsetMinutes) > 14 * 60) throw new BadInput("offsetMinutes must lie between -840 and 840.");
    }

    /** Firmware 4 and later understands TZ strings. Older firmware gets the offset that is right at the moment of sending. */
    public static ClockRule forFirmware(Firmware firmware, ZoneId zone, Instant now) {
        return firmware.knowsTzStrings()
                ? new ClockRule(PosixTz.of(zone, now).toString(), null)
                : new ClockRule(null, zone.getRules().getOffset(now).getTotalSeconds() / 60);
    }

    Instant instant(LocalDateTime wall) {
        return tz != null ? PosixTz.parse(tz).instant(wall) : wall.toInstant(offset());
    }

    ZoneOffset offsetAt(Instant at) {
        return tz != null ? PosixTz.parse(tz).offsetAt(at) : offset();
    }

    private ZoneOffset offset() {
        return ZoneOffset.ofTotalSeconds(offsetMinutes * 60);
    }

    public String words() {
        return tz != null ? tz : "fixed UTC" + (offset().getTotalSeconds() == 0 ? "+00:00" : offset().getId());
    }
}
