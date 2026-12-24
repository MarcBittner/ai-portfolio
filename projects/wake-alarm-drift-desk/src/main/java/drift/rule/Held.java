package drift.rule;

import java.time.DayOfWeek;
import java.time.LocalTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.Set;

/** What the device last said it holds. Older firmware holds one fixed UTC offset, newer firmware the zone rules. */
public record Held(long revision, LocalTime wake, Set<DayOfWeek> days, boolean on, Integer utcOffsetMinutes, ZoneId zone) {
    public Held {
        days = Set.copyOf(days);
        if ((utcOffsetMinutes == null) == (zone == null)) {
            throw new IllegalArgumentException("a device holds either a UTC offset or a zone");
        }
    }

    public boolean fixedOffset() {
        return utcOffsetMinutes != null;
    }

    public ZoneId clock() {
        return fixedOffset() ? ZoneOffset.ofTotalSeconds(utcOffsetMinutes * 60) : zone;
    }

    public Held apply(Desired message) {
        return new Held(message.revision(), message.wake(), message.days(), message.on(), message.utcOffsetMinutes(), message.zone());
    }

    /** The device's own buttons change the time and the on/off switch, never the clock. */
    public Held edit(LocalTime newWake, boolean newOn) {
        return new Held(revision, newWake, days, newOn, utcOffsetMinutes, zone);
    }
}
