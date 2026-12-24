package ringcheck.shadow;

import java.time.DayOfWeek;
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalTime;
import java.time.ZoneId;
import java.util.EnumSet;
import java.util.List;
import java.util.Set;
import ringcheck.core.Alarm;
import ringcheck.core.ClockRule;
import ringcheck.core.Document;
import ringcheck.core.Firmware;
import ringcheck.core.Held;
import ringcheck.core.Night;
import ringcheck.core.Wish;

/** Twenty invented bedrooms on the weekend the clocks go forward in most of North America. */
public final class Seed {
    public record Sample(String thing, String place, Wish wish, Document sent, Held held, boolean online, boolean phonePush) {}

    private static final Instant LAST_SYNC = Night.of(LocalDate.of(2027, 3, 11)).now();
    private static final Set<DayOfWeek> DAILY = EnumSet.allOf(DayOfWeek.class);
    private static final Set<DayOfWeek> WEEKDAYS = EnumSet.range(DayOfWeek.MONDAY, DayOfWeek.FRIDAY);
    private static final Set<DayOfWeek> WEEKEND = EnumSet.range(DayOfWeek.SATURDAY, DayOfWeek.SUNDAY);
    private static final LocalDate SUNDAY = LocalDate.of(2027, 3, 14);

    private Seed() {}

    public static List<Sample> samples() {
        return List.of(
                fine("bed-1007", "Boston", "America/New_York", "4.2.0", 12, daily("06:45")),
                offsetOnly("bed-1012", "New York", "America/New_York", "3.6.2", 7, true, daily("06:30")),
                offsetOnly("bed-1019", "Toronto", "America/Toronto", "3.5.1", 4, true, daily("05:45")),
                offsetOnly("bed-1026", "Halifax", "America/Halifax", "3.5.1", 9, true, alarm("weekend", "07:00", WEEKEND), alarm("work", "06:00", WEEKDAYS)),
                offsetOnly("bed-1033", "Salt Lake City", "America/Denver", "3.2.0", 5, false, daily("06:00")),
                lost("bed-1040", "Chicago", "America/Chicago", "4.2.0", 7, true, daily("05:15"), daily("06:30")),
                lost("bed-1048", "Denver", "America/Denver", "4.1.3", 11, false, daily("05:30"), daily("07:00")),
                lost("bed-1055", "Los Angeles", "America/Los_Angeles", "4.2.0", 6, false,
                        new Alarm("daily", LocalTime.of(6, 0), DAILY, true, Set.of(SUNDAY)), daily("06:00")),
                notStored("bed-1061", "Milwaukee", "America/Chicago", "4.1.3", 9, daily("06:15"), daily("07:00")),
                wrongRule("bed-1068", "Phoenix", "America/Phoenix", "4.2.0", 3, "MST7MDT,M3.2.0,M11.1.0", daily("06:30")),
                slowClock("bed-1074", "Montreal", "America/Toronto", "4.2.0", 8, -660, daily("06:20")),
                weekdayChange("bed-1081", "Seattle", "America/Los_Angeles", "4.2.0", 4, true),
                weekdayChange("bed-1089", "Atlanta", "America/New_York", "4.1.3", 6, false),
                fine("bed-1094", "Tucson", "America/Phoenix", "3.6.2", 2, daily("06:10")),
                fine("bed-1101", "Regina", "America/Regina", "3.2.0", 5, daily("07:15")),
                fine("bed-1108", "St. John's", "America/St_Johns", "4.1.3", 3, daily("02:30")),
                fine("bed-1116", "Portland", "America/Los_Angeles", "4.2.0", 10, daily("07:30")),
                fine("bed-1123", "Ottawa", "America/Toronto", "4.2.0", 6, alarm("weekend", "08:00", WEEKEND), alarm("work", "06:40", WEEKDAYS)),
                fine("bed-1130", "Dallas", "America/Chicago", "4.1.3", 7, daily("06:50")),
                offsetOnly("bed-1137", "Miami", "America/New_York", "3.6.2", 3, true, alarm("work", "05:50", WEEKDAYS)));
    }

    private static Alarm alarm(String id, String time, Set<DayOfWeek> days) {
        return new Alarm(id, LocalTime.parse(time), days, true, Set.of());
    }

    private static Alarm daily(String time) {
        return alarm("daily", time, DAILY);
    }

    private static Held holding(Document d, String firmware, int drift) {
        return new Held(d.version(), firmware, drift, d.alarms(), d.clock(), d.ringAt(), d.ringAtFrom(), d.ringAtUntil());
    }

    private static Sample fine(String thing, String place, String zone, String firmware, int version, Alarm... alarms) {
        Wish wish = new Wish(ZoneId.of(zone), List.of(alarms));
        Document sent = Document.plain(version, wish, Firmware.parse(firmware), LAST_SYNC);
        return new Sample(thing, place, wish, sent, holding(sent, firmware, 3), true, true);
    }

    /** In sync, on old firmware that only knows the offset of last Thursday. */
    private static Sample offsetOnly(String thing, String place, String zone, String firmware, int version, boolean push, Alarm... alarms) {
        Sample s = fine(thing, place, zone, firmware, version, alarms);
        return new Sample(thing, place, s.wish(), s.sent(), s.held(), true, push);
    }

    private static Sample lost(String thing, String place, String zone, String firmware, int version, boolean online, Alarm wants, Alarm has) {
        Sample now = fine(thing, place, zone, firmware, version, wants);
        Sample before = fine(thing, place, zone, firmware, version - 1, has);
        return new Sample(thing, place, now.wish(), now.sent(), before.held(), online, true);
    }

    private static Sample notStored(String thing, String place, String zone, String firmware, int version, Alarm wants, Alarm has) {
        Sample now = fine(thing, place, zone, firmware, version, wants);
        return new Sample(thing, place, now.wish(), now.sent(), fine(thing, place, zone, firmware, version, has).held(), true, true);
    }

    private static Sample wrongRule(String thing, String place, String zone, String firmware, int version, String tz, Alarm alarm) {
        Wish wish = new Wish(ZoneId.of(zone), List.of(alarm));
        Document sent = new Document(version, wish.alarms(), new ClockRule(tz, null), List.of(), null, null);
        return new Sample(thing, place, wish, sent, holding(sent, firmware, 0), true, true);
    }

    private static Sample slowClock(String thing, String place, String zone, String firmware, int version, int drift, Alarm alarm) {
        Sample s = fine(thing, place, zone, firmware, version, alarm);
        return new Sample(thing, place, s.wish(), s.sent(), holding(s.sent(), firmware, drift), true, true);
    }

    /** One version behind, but only the weekday alarm differs. */
    private static Sample weekdayChange(String thing, String place, String zone, String firmware, int version, boolean online) {
        Alarm sunday = alarm("weekend", "08:15", WEEKEND);
        Sample now = fine(thing, place, zone, firmware, version, sunday, alarm("work", "05:40", WEEKDAYS));
        Sample before = fine(thing, place, zone, firmware, version - 1, sunday, alarm("work", "06:40", WEEKDAYS));
        return new Sample(thing, place, now.wish(), now.sent(), before.held(), online, true);
    }
}
