package drift.rule;

import java.time.DayOfWeek;
import java.time.Instant;
import java.time.LocalTime;
import java.time.format.TextStyle;
import java.util.List;
import java.util.Locale;
import java.util.Set;
import java.util.TreeSet;
import java.util.stream.Collectors;

/**
 * Joins a change made on the phone with one made on the device, both starting from the same saved alarm.
 * Where they contradict each other it errs towards ringing: an extra ring annoys, a missed one costs a morning.
 */
public record Merge(Routine result, List<Field> fields) {

    public record Field(String name, String base, String phone, String device, String result, String reason, boolean conflict) {
    }

    private record Choice<T>(T value, String reason, boolean conflict) {
    }

    public boolean needsCustomer() {
        return fields.stream().anyMatch(Field::conflict);
    }

    public static Merge safe(Routine base, Routine phone, Routine device, Instant now) {
        Choice<Set<DayOfWeek>> days = pick(base.days(), phone.days(), device.days());
        if (days == null) {
            Set<DayOfWeek> both = new TreeSet<>(phone.days());
            both.addAll(device.days());
            days = new Choice<>(Set.copyOf(both), "Both changed the days. Every day either side chose is kept.", true);
        }

        Choice<LocalTime> wake = pick(base.wake(), phone.wake(), device.wake());
        if (wake == null) {
            Routine a = new Routine(phone.wake(), days.value(), true, phone.zone());
            Routine b = new Routine(device.wake(), days.value(), true, phone.zone());
            Instant ringA = NextRing.of(a, now).orElse(Instant.MAX);
            Instant ringB = NextRing.of(b, now).orElse(Instant.MAX);
            wake = new Choice<>(ringB.isBefore(ringA) ? device.wake() : phone.wake(),
                    "Both changed the time. The one that rings first is kept, so nobody oversleeps.", true);
        }

        Choice<Boolean> on = pick(base.on(), phone.on(), device.on());
        Routine other = phone.on() ? phone : device;
        boolean otherMovedIt = !other.wake().equals(base.wake()) || !other.days().equals(base.days());
        if (phone.on() != device.on() && !on.value() && otherMovedIt) {
            on = new Choice<>(true, "One side switched it off, the other set it to something new. It stays on, "
                    + "because an alarm somebody just set must not be missed.", true);
        }

        Routine result = new Routine(wake.value(), days.value(), on.value(), phone.zone());
        return new Merge(result, List.of(
                new Field("Alarm", onOff(base.on()), onOff(phone.on()), onOff(device.on()), onOff(on.value()), on.reason(), on.conflict()),
                new Field("Wake time", base.wake().toString(), phone.wake().toString(), device.wake().toString(),
                        wake.value().toString(), wake.reason(), wake.conflict()),
                new Field("Days", days(base.days()), days(phone.days()), days(device.days()), days(days.value()), days.reason(), days.conflict())));
    }

    /** Null when both sides changed the value and disagree. */
    private static <T> Choice<T> pick(T base, T phone, T device) {
        if (phone.equals(device)) {
            return new Choice<>(phone, phone.equals(base) ? "Nobody changed it." : "Both made the same change.", false);
        }
        if (device.equals(base)) {
            return new Choice<>(phone, "Only the phone changed it.", false);
        }
        if (phone.equals(base)) {
            return new Choice<>(device, "Only the device changed it.", false);
        }
        return null;
    }

    private static String onOff(boolean on) {
        return on ? "on" : "off";
    }

    public static String days(Set<DayOfWeek> days) {
        if (days.size() == 7) {
            return "every day";
        }
        return days.isEmpty() ? "no day" : new TreeSet<>(days).stream()
                .map(d -> d.getDisplayName(TextStyle.SHORT, Locale.ENGLISH)).collect(Collectors.joining(" "));
    }
}
