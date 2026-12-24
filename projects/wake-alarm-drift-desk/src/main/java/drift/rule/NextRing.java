package drift.rule;

import java.time.DayOfWeek;
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.LocalTime;
import java.time.ZoneId;
import java.util.Optional;
import java.util.Set;

public final class NextRing {
    private NextRing() {
    }

    public static Optional<Instant> of(Routine r, Instant after) {
        return of(r.wake(), r.days(), r.on(), r.zone(), after);
    }

    public static Optional<Instant> of(Held h, Instant after) {
        return of(h.wake(), h.days(), h.on(), h.clock(), after);
    }

    private static Optional<Instant> of(LocalTime wake, Set<DayOfWeek> days, boolean on, ZoneId zone, Instant after) {
        if (!on || days.isEmpty()) {
            return Optional.empty();
        }
        LocalDate today = after.atZone(zone).toLocalDate();
        for (int i = 0; i <= 8; i++) {
            LocalDate date = today.plusDays(i);
            if (days.contains(date.getDayOfWeek())) {
                Instant ring = resolve(date.atTime(wake), zone);
                if (ring.isAfter(after)) {
                    return Optional.of(ring);
                }
            }
        }
        return Optional.empty();
    }

    /** A time that is skipped rings at the moment the clocks jump; a time that comes twice rings the first time. */
    private static Instant resolve(LocalDateTime local, ZoneId zone) {
        var change = zone.getRules().getTransition(local);
        if (change == null) {
            return local.atZone(zone).toInstant();
        }
        return change.isGap() ? change.getInstant() : local.toInstant(change.getOffsetBefore());
    }
}
