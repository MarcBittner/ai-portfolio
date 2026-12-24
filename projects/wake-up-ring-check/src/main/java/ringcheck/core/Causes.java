package ringcheck.core;

import java.time.Instant;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;

import static java.time.format.DateTimeFormatter.ofPattern;

/** Says in words why a device will ring wrong. */
public final class Causes {
    private Causes() {}

    public static List<String> of(Wish wish, Held held, int currentVersion, List<Outcome> outcomes) {
        Set<String> causes = new LinkedHashSet<>();
        for (Outcome o : outcomes) {
            if (!o.wrong()) continue;
            Instant at = o.promised() != null ? o.promised() : o.actual();
            boolean listed = held.ringAtUntil() != null && at.isBefore(held.ringAtUntil());
            Alarm want = byId(wish.alarms(), o.alarmId());
            Alarm has = byId(held.alarms(), o.alarmId());
            if (want == null || !want.equals(has)) causes.add(stale(want, has, held.version(), currentVersion));
            else if (listed) causes.add("The device follows a list of exact ring times that no longer matches the alarm.");
            ZoneOffset needs = wish.zone().getRules().getOffset(at);
            ZoneOffset uses = held.clock().offsetAt(at);
            if (!listed && !needs.equals(uses)) causes.add(clock(wish.zone(), held, needs, uses));
            if (Math.abs(held.driftSeconds()) > Night.TOLERANCE.toSeconds()) {
                causes.add("The device clock runs " + Math.abs(held.driftSeconds()) / 60 + " min " + (held.driftSeconds() > 0 ? "ahead." : "behind."));
            }
        }
        return List.copyOf(causes);
    }

    private static String stale(Alarm want, Alarm has, int heldVersion, int currentVersion) {
        String device = has == null ? "has no such alarm" : "still has " + has.words();
        String customer = want == null ? "deleted it" : "set " + want.words();
        String version = heldVersion < currentVersion
                ? "Version " + currentVersion + " has not reached the device, which holds version " + heldVersion + "."
                : "The device confirmed version " + heldVersion + " but did not store it.";
        return "The device " + device + ". The customer " + customer + ". " + version;
    }

    private static String clock(ZoneId zone, Held held, ZoneOffset needs, ZoneOffset uses) {
        String place = zone.getId().substring(zone.getId().lastIndexOf('/') + 1).replace('_', ' ');
        String utc = place + " is at UTC" + needs + " at that hour, the device counts with UTC" + uses + ". ";
        return utc + (held.clock().tz() == null
                ? "Firmware " + held.firmware() + " keeps the offset it was last sent and cannot change it overnight."
                : "It was sent the wrong clock rule, " + held.clock().tz() + ".");
    }

    static Alarm byId(List<Alarm> alarms, String id) {
        return alarms.stream().filter(a -> a.id().equals(id)).findFirst().orElse(null);
    }

    /** "07:30 instead of 06:30" in the customer's wall-clock time. */
    public static String result(Outcome o, ZoneId zone) {
        String want = o.promised() == null ? null : local(o.promised(), zone);
        String got = o.actual() == null ? null : local(o.actual(), zone);
        return switch (o.verdict()) {
            case ON_TIME -> "rings at " + want;
            case SILENT -> "stays silent at " + want;
            case UNWANTED -> "rings at " + got + " although the customer wants silence";
            case LATE, EARLY -> "rings at " + got + " instead of " + want;
        };
    }

    /** To the nearest minute: a clock that is three seconds ahead does not make 06:30 into 06:29. */
    public static String local(Instant at, ZoneId zone) {
        return ofPattern("HH:mm").format(at.plusSeconds(30).atZone(zone));
    }
}
