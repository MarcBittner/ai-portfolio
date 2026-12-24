package drift.rule;

import java.time.Duration;
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;
import java.time.zone.ZoneOffsetTransition;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

/** Why a device will ring wrong, and what can be done about it from the cloud. */
public record RepairPlan(Verdict before, Cause cause, Action action, Desired message, Verdict after, Instant notBefore,
                         List<String> notes) {

    public enum Cause { NONE, BOTH_CHANGED, OFFLINE, NOT_CONFIRMED, ROLLED_BACK, HALF_APPLIED, CLOCK_CHANGE, WRONG_ZONE }

    public enum Action { NOTHING, SEND, WAIT, WARN, DECIDE }

    private static final DateTimeFormatter WHEN = DateTimeFormatter.ofPattern("EEE HH:mm", Locale.ENGLISH);

    public static RepairPlan of(Situation s) {
        Verdict before = Verdict.of(s.saved(), s.held(), s.now());
        Cause cause = cause(s, before);
        List<String> notes = new ArrayList<>();
        if (cause == Cause.NONE) {
            return new RepairPlan(before, cause, Action.NOTHING, null, before, null, notes);
        }
        if (cause == Cause.BOTH_CHANGED) {
            return new RepairPlan(before, cause, Action.DECIDE, null, null, null, notes);
        }

        Desired message = message(s);
        Verdict after = Verdict.of(s.saved(), s.held().apply(message), s.now());
        if (!s.online() && before.right()) {
            notes.add("Offline, but the next ring is right. Nobody has to be warned.");
            return new RepairPlan(before, cause, Action.WAIT, message, after, null, notes);
        }
        if (!s.online()) {
            notes.add("Nothing sent from the cloud can reach it. The customer has to hear about it before the alarm is due.");
            return new RepairPlan(before, cause, Action.WARN, message, after, null, notes);
        }
        if (!after.right()) {
            Instant notBefore = after.wanted().minus(Duration.ofHours(24));
            notes.add("Sent now, the device would ring an extra time at " + at(after.actual(), s.saved().zone())
                    + ". Send it after " + at(notBefore, s.saved().zone()) + ".");
            return new RepairPlan(before, cause, Action.WAIT, message, after, notBefore, notes);
        }
        if (s.held().fixedOffset() && after.wanted() != null) {
            fixedOffsetNotes(s, message, after, notes);
        }
        return new RepairPlan(before, cause, Action.SEND, message, after, null, notes);
    }

    /** True when the device holds exactly the saved alarm and will ring on time. This is what counts as delivered. */
    public static boolean settled(Situation s) {
        return !s.bothChanged() && s.held().revision() == s.savedRevision() && sameContent(s) && Verdict.of(s.saved(), s.held(), s.now()).right();
    }

    private static boolean sameContent(Situation s) {
        return s.held().wake().equals(s.saved().wake()) && s.held().days().equals(s.saved().days()) && s.held().on() == s.saved().on();
    }

    private static Cause cause(Situation s, Verdict before) {
        if (s.bothChanged()) {
            return Cause.BOTH_CHANGED;
        }
        if (s.held().revision() < s.savedRevision()) {
            if (s.highestReported() >= s.savedRevision()) {
                return Cause.ROLLED_BACK;
            }
            return s.online() ? Cause.NOT_CONFIRMED : Cause.OFFLINE;
        }
        if (!sameContent(s)) {
            return Cause.HALF_APPLIED;
        }
        if (before.right()) {
            return Cause.NONE;
        }
        return s.held().fixedOffset() && usesOffset(s) ? Cause.CLOCK_CHANGE : Cause.WRONG_ZONE;
    }

    /** Whether the held offset belongs to the customer's zone in some season, so that only the clock change is to blame. */
    private static boolean usesOffset(Situation s) {
        var rules = s.saved().zone().getRules();
        int held = s.held().utcOffsetMinutes() * 60;
        ZoneOffsetTransition next = rules.nextTransition(s.now());
        ZoneOffsetTransition last = rules.previousTransition(s.now());
        return rules.getOffset(s.now()).getTotalSeconds() == held
                || next != null && next.getOffsetAfter().getTotalSeconds() == held
                || last != null && last.getOffsetBefore().getTotalSeconds() == held;
    }

    public static Desired message(Situation s) {
        Routine r = s.saved();
        boolean fixed = s.held().fixedOffset();
        return new Desired(s.savedRevision(), r.wake(), r.days(), r.on(), fixed ? offsetForNextRing(r, s.now()) : null, fixed ? null : r.zone());
    }

    /**
     * The offset that puts the wake time on the right instant. It differs from the zone's own offset only
     * for a time that the clock change skips.
     */
    private static int offsetForNextRing(Routine r, Instant now) {
        return NextRing.of(r, now)
                .map(ring -> (int) Duration.between(ring, ring.atZone(r.zone()).toLocalDate().atTime(r.wake()).toInstant(ZoneOffset.UTC)).toMinutes())
                .orElseGet(() -> r.zone().getRules().getOffset(now).getTotalSeconds() / 60);
    }

    private static void fixedOffsetNotes(Situation s, Desired message, Verdict after, List<String> notes) {
        int shown = message.utcOffsetMinutes() - s.saved().zone().getRules().getOffset(s.now()).getTotalSeconds() / 60;
        if (shown != 0) {
            notes.add("Until the clocks change, the clock face will read " + Math.abs(shown) + " min " + (shown > 0 ? "ahead" : "behind")
                    + ". This firmware knows one offset only, and the alarm matters more than the face.");
        }
        Instant following = NextRing.of(s.saved(), after.wanted()).orElse(null);
        Instant deviceFollowing = NextRing.of(s.held().apply(message), after.wanted()).orElse(null);
        if (following != null && !following.equals(deviceFollowing)) {
            notes.add("This holds for one ring. The offset must be sent again before " + at(following, s.saved().zone()) + ".");
        }
    }

    public static String at(Instant instant, ZoneId zone) {
        return WHEN.format(instant.atZone(zone));
    }
}
