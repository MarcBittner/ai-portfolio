package drift.rule;

import java.time.Duration;
import java.time.Instant;

/** The next ring the customer wants against the next ring the device will give. */
public record Verdict(Kind kind, long minutes, Instant wanted, Instant actual) {

    public enum Kind { RIGHT, LATE, EARLY, SILENT, UNWANTED }

    /** Further apart than this, the two rings are not the same alarm at a wrong time. */
    private static final Duration SAME_ALARM = Duration.ofHours(12);

    public static Verdict of(Routine saved, Held held, Instant now) {
        Instant wanted = NextRing.of(saved, now).orElse(null);
        Instant actual = NextRing.of(held, now).orElse(null);
        return compare(wanted, actual, wanted != null
                && NextRing.of(held, wanted.minusSeconds(60)).filter(wanted::equals).isPresent());
    }

    public static Verdict compare(Instant wanted, Instant actual, boolean alsoRingsWhenWanted) {
        if (wanted == null) {
            return new Verdict(actual == null ? Kind.RIGHT : Kind.UNWANTED, 0, null, actual);
        }
        if (actual == null || actual.isAfter(wanted.plus(SAME_ALARM))) {
            return new Verdict(Kind.SILENT, 0, wanted, actual);
        }
        long minutes = Duration.between(wanted, actual).toMinutes();
        if (minutes == 0) {
            return new Verdict(Kind.RIGHT, 0, wanted, actual);
        }
        if (minutes > 0) {
            return new Verdict(Kind.LATE, minutes, wanted, actual);
        }
        if (alsoRingsWhenWanted || actual.isBefore(wanted.minus(SAME_ALARM))) {
            return new Verdict(Kind.UNWANTED, 0, wanted, actual);
        }
        return new Verdict(Kind.EARLY, -minutes, wanted, actual);
    }

    public boolean right() {
        return kind == Kind.RIGHT;
    }

    /** The moment by which something must have happened. */
    public Instant deadline() {
        if (wanted == null) {
            return actual;
        }
        return actual != null && actual.isBefore(wanted) ? actual : wanted;
    }
}
