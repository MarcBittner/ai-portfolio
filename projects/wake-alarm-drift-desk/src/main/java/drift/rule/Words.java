package drift.rule;

import drift.rule.RepairPlan.Cause;

import java.time.Instant;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

/** The sentences on the screen. Each is built from the same facts the rules used, so text and verdict cannot differ. */
public final class Words {
    private static final DateTimeFormatter TIME = DateTimeFormatter.ofPattern("HH:mm", Locale.ENGLISH);

    private Words() {
    }

    public static String outcome(Verdict v, ZoneId zone) {
        return switch (v.kind()) {
            case RIGHT -> v.wanted() == null ? "Stays quiet, as saved" : "Rings " + RepairPlan.at(v.wanted(), zone) + ", as saved";
            case LATE -> "Rings " + span(v.minutes()) + " late, at " + time(v.actual(), zone) + " instead of " + time(v.wanted(), zone);
            case EARLY -> "Rings " + span(v.minutes()) + " early, at " + time(v.actual(), zone) + " instead of " + time(v.wanted(), zone);
            case SILENT -> "Does not ring at " + time(v.wanted(), zone);
            case UNWANTED -> "Rings " + RepairPlan.at(v.actual(), zone) + ", which nobody asked for";
        };
    }

    public static String why(Situation s, RepairPlan plan, Instant lastSeen) {
        String why = switch (plan.cause()) {
            case NONE -> "The device holds what was saved.";
            case BOTH_CHANGED -> "The phone and the device were both changed while they could not reach each other.";
            case OFFLINE -> "Offline" + (lastSeen == null ? "" : " since " + RepairPlan.at(lastSeen, s.saved().zone()))
                    + ". Revision " + s.savedRevision() + " never arrived.";
            case NOT_CONFIRMED -> "Revision " + s.savedRevision() + " was published but the device never confirmed it. It still holds revision "
                    + s.held().revision() + ".";
            case ROLLED_BACK -> "An older message arrived late and put revision " + s.held().revision() + " back over revision "
                    + s.highestReported() + ".";
            case HALF_APPLIED -> "The device says revision " + s.held().revision() + " but holds " + String.join(" and ", differences(s)) + ".";
            case CLOCK_CHANGE -> clockChange(s);
            case WRONG_ZONE -> "The device runs on " + clock(s.held()) + ", the customer lives in " + s.saved().zone() + ".";
        };
        return plan.before().right() && plan.cause() != Cause.NONE && plan.cause() != Cause.BOTH_CHANGED
                ? why + " The next ring is still right." : why;
    }

    private static String clockChange(Situation s) {
        var rules = s.saved().zone().getRules();
        boolean stillToCome = rules.getOffset(s.now()).getTotalSeconds() == s.held().utcOffsetMinutes() * 60;
        String change = stillToCome
                ? "The clocks change " + DateTimeFormatter.ofPattern("EEE HH:mm", Locale.ENGLISH).format(rules.nextTransition(s.now()).getDateTimeBefore())
                : "The clocks have changed";
        return change + ". This device keeps " + clock(s.held()) + " and does not know.";
    }

    private static List<String> differences(Situation s) {
        List<String> out = new ArrayList<>();
        if (s.held().on() != s.saved().on()) {
            out.add("the alarm " + (s.held().on() ? "on" : "off"));
        }
        if (!s.held().wake().equals(s.saved().wake())) {
            out.add(s.held().wake().toString());
        }
        if (!s.held().days().equals(s.saved().days())) {
            out.add("other days (" + Merge.days(s.held().days()) + ")");
        }
        return out;
    }

    public static String customerWarning(Verdict v, ZoneId zone) {
        String what = switch (v.kind()) {
            case SILENT -> "It will not ring at " + time(v.wanted(), zone) + ". Please set an alarm on your phone.";
            case LATE -> "It will ring at " + time(v.actual(), zone) + ", not at " + time(v.wanted(), zone) + ". Please set an alarm on your phone.";
            case EARLY -> "It will ring at " + time(v.actual(), zone) + ", not at " + time(v.wanted(), zone) + ". You can change it on the device.";
            case UNWANTED -> "It will still ring " + RepairPlan.at(v.actual(), zone) + ". You can switch it off on the device.";
            case RIGHT -> "Your next alarm is not affected.";
        };
        return "We cannot reach your bedside device. " + what;
    }

    public static String clock(Held h) {
        if (!h.fixedOffset()) {
            return h.zone() + " rules";
        }
        return h.utcOffsetMinutes() == 0 ? "UTC" : "UTC" + ZoneOffset.ofTotalSeconds(h.utcOffsetMinutes() * 60);
    }

    public static String describe(Routine r) {
        return r.on() ? r.wake() + " " + Merge.days(r.days()) : "alarm off (" + r.wake() + " " + Merge.days(r.days()) + ")";
    }

    public static String time(Instant i, ZoneId zone) {
        return TIME.format(i.atZone(zone));
    }

    private static String span(long minutes) {
        long h = minutes / 60;
        long m = minutes % 60;
        return h == 0 ? m + " min" : m == 0 ? h + " h" : h + " h " + m + " min";
    }
}
