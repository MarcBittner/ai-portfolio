package drift.cloud;

import drift.cloud.RoutineRow.Source;
import drift.rig.DeviceRig;
import drift.rule.Held;
import drift.rule.Routine;

import java.time.DayOfWeek;
import java.time.Duration;
import java.time.Instant;
import java.time.LocalTime;
import java.time.ZoneId;
import java.util.ArrayList;
import java.util.EnumSet;
import java.util.List;
import java.util.Set;

/** The invented fleet: 24 devices on the evening before the clocks go forward. */
final class Sample {
    static final Instant NOW = Instant.parse("2027-03-14T05:00:00Z");

    private static final Set<DayOfWeek> DAILY = EnumSet.allOf(DayOfWeek.class);
    private static final Set<DayOfWeek> WORK = EnumSet.range(DayOfWeek.MONDAY, DayOfWeek.FRIDAY);
    private static final Set<DayOfWeek> WEEKEND = EnumSet.of(DayOfWeek.SATURDAY, DayOfWeek.SUNDAY);
    private static final String LA = "America/Los_Angeles";
    private static final String DENVER = "America/Denver";
    private static final String PHOENIX = "America/Phoenix";
    private static final String CHICAGO = "America/Chicago";
    private static final String NEW_YORK = "America/New_York";
    private static final String TORONTO = "America/Toronto";
    private static final String HALIFAX = "America/Halifax";

    record Entry(DeviceRow device, List<RoutineRow> revisions, DeviceRig.Setup setup, boolean published) {
    }

    private final List<Entry> entries = new ArrayList<>();

    private Sample() {
    }

    static List<Entry> fleet() {
        Sample s = new Sample();
        s.wrongTonight();
        s.wrongLater();
        s.fine();
        return s.entries;
    }

    private void wrongTonight() {
        Routine r = routine("06:30", DAILY, LA);
        add("BD-2041", "Main bedroom", "2.6", 7, null, r, offset(7, r, -480));
        r = routine("07:00", WEEKEND, DENVER);
        add("BD-2077", "Nursery", "2.6", 3, null, r, offset(3, r, -420));

        Routine old = routine("06:45", DAILY, NEW_YORK);
        add("BD-3015", "Main bedroom", "4.1", 9, old, routine("05:15", DAILY, NEW_YORK), rules(8, old));

        old = routine("04:00", DAILY, TORONTO);
        add("BD-2093", "Guest room", "2.6", 12, old, routine("06:00", DAILY, TORONTO), offset(11, old, -300)).device().highestReported = 12;

        old = off(routine("06:30", DAILY, CHICAGO));
        Entry offline = add("BD-3120", "Main bedroom", "4.1", 4, old, routine("06:00", DAILY, CHICAGO), rules(3, old));
        offline.device().online = false;
        offline.device().lastSeen = NOW.minus(Duration.ofHours(49).plusMinutes(17));
        // While it was offline somebody used its buttons. The cloud cannot know that until it reconnects.
        replaceSetup(offline, new DeviceRig.Setup("BD-3120", rules(3, routine("06:45", DAILY, CHICAGO)), false, true));

        old = routine("07:00", DAILY, LA);
        Held edited = rules(5, off(old));
        Entry both = add("BD-3188", "Kids' room", "4.1", 6, old, routine("06:15", DAILY, LA), edited);
        both.device().editBase = 5L;
        both.device().editWake = edited.wake();
        both.device().editOn = false;
        replaceSetup(both, new DeviceRig.Setup("BD-3188", edited, true, true));

        old = routine("07:00", DAILY, PHOENIX);
        add("BD-2110", "Main bedroom", "2.6", 3, old, off(old), offset(2, old, -420));

        r = routine("06:20", DAILY, HALIFAX);
        add("BD-3202", "Studio", "4.1", 5, null, r, rules(5, routine("06:20", WORK, HALIFAX)));
    }

    private void wrongLater() {
        Routine r = routine("06:15", WORK, LA);
        add("BD-2058", "Main bedroom", "2.6", 4, null, r, offset(4, r, -480));
        r = routine("05:45", WORK, CHICAGO);
        add("BD-2064", "Main bedroom", "2.6", 2, null, r, offset(2, r, -360));
    }

    private void fine() {
        Routine r = routine("07:00", DAILY, PHOENIX);
        add("BD-2115", "Main bedroom", "2.6", 6, null, r, offset(6, r, -420));
        r = routine("06:30", DAILY, NEW_YORK);
        add("BD-2102", "Main bedroom", "2.6", 5, null, r, offset(5, r, -240));
        r = routine("23:30", EnumSet.of(DayOfWeek.SATURDAY), LA);
        add("BD-2069", "Night shift", "2.6", 8, null, r, offset(8, r, -480));

        Routine old = routine("07:15", DAILY, DENVER);
        Set<DayOfWeek> noWednesday = EnumSet.complementOf(EnumSet.of(DayOfWeek.WEDNESDAY));
        add("BD-3044", "Guest room", "4.0", 3, old, routine("07:15", noWednesday, DENVER), rules(2, old));

        String[][] rest = {
                {"BD-3007", "Main bedroom", "4.1", "06:00", LA}, {"BD-3009", "Nursery", "4.1", "06:45", LA},
                {"BD-3021", "Main bedroom", "4.0", "07:30", DENVER}, {"BD-3033", "Kids' room", "4.1", "08:00", CHICAGO},
                {"BD-3058", "Main bedroom", "4.1", "05:30", NEW_YORK}, {"BD-3071", "Guest room", "4.0", "09:00", TORONTO},
                {"BD-3086", "Main bedroom", "4.1", "06:10", HALIFAX}, {"BD-3099", "Studio", "4.1", "07:20", PHOENIX},
                {"BD-3104", "Nursery", "4.0", "06:50", NEW_YORK}, {"BD-3143", "Main bedroom", "4.1", "02:30", LA}};
        int revision = 1;
        for (String[] d : rest) {
            Routine same = routine(d[3], DAILY, d[4]);
            add(d[0], d[1], d[2], ++revision, null, same, rules(revision, same));
        }
    }

    private Entry add(String id, String room, String firmware, long revision, Routine previous, Routine saved, Held held) {
        DeviceRow d = new DeviceRow();
        d.id = id;
        d.room = room;
        d.firmware = firmware;
        d.online = true;
        d.lastSeen = NOW;
        d.savedRevision = revision;
        d.held(held);
        List<RoutineRow> revisions = new ArrayList<>();
        if (previous != null) {
            revisions.add(new RoutineRow(id, revision - 1, previous, Source.PHONE, NOW.minus(Duration.ofDays(20))));
        }
        revisions.add(new RoutineRow(id, revision, saved, Source.PHONE, NOW.minus(Duration.ofHours(previous == null ? 200 : 26))));
        Entry e = new Entry(d, revisions, new DeviceRig.Setup(id, held, true, false), previous != null);
        entries.add(e);
        return e;
    }

    private void replaceSetup(Entry e, DeviceRig.Setup setup) {
        entries.set(entries.indexOf(e), new Entry(e.device(), e.revisions(), setup, e.published()));
    }

    private static Routine routine(String wake, Set<DayOfWeek> days, String zone) {
        return new Routine(LocalTime.parse(wake), days, true, ZoneId.of(zone));
    }

    private static Routine off(Routine r) {
        return new Routine(r.wake(), r.days(), false, r.zone());
    }

    private static Held offset(long revision, Routine r, int minutes) {
        return new Held(revision, r.wake(), r.days(), r.on(), minutes, null);
    }

    private static Held rules(long revision, Routine r) {
        return new Held(revision, r.wake(), r.days(), r.on(), null, r.zone());
    }
}
