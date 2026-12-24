package ringcheck.shadow;

import java.time.ZoneId;
import java.time.temporal.ChronoUnit;
import java.util.List;
import ringcheck.core.Alarm;
import ringcheck.core.Causes;
import ringcheck.core.Outcome;
import ringcheck.core.Planner;
import ringcheck.core.Repair;

public record NightView(Summary summary, List<Row> rows) {
    /** wrongButSynced and behindButRight are what a plain version comparison would get wrong. */
    public record Summary(int due, int wrong, int covered, int wrongButSynced, int behindButRight, int waiting) {}

    public enum State { WRONG, COVERED, RIGHT, NOTHING_DUE }

    public record Row(String thing, String place, String zone, String firmware, boolean online, boolean phonePush,
                      int docVersion, int heldVersion, State state, List<Ring> rings, List<String> causes,
                      List<Alarm> alarms, List<Line> compare, List<Planner.Option> options, Repair repair,
                      DeliveryView delivery) {}

    /** Times are the customer's wall-clock time. */
    public record Ring(String alarmId, String promised, String actual, Outcome.Verdict verdict, long minutesOff, String words, boolean covered) {
        static Ring of(Outcome o, ZoneId zone, boolean covered) {
            long off = o.promised() == null || o.actual() == null ? 0 : Math.round(ChronoUnit.SECONDS.between(o.promised(), o.actual()) / 60.0);
            return new Ring(o.alarmId(), o.promised() == null ? null : Causes.local(o.promised(), zone),
                    o.actual() == null ? null : Causes.local(o.actual(), zone), o.verdict(), off, Causes.result(o, zone), covered);
        }
    }

    /** One line of the comparison between what was sent and what the device holds. */
    public record Line(String what, String sent, String held, boolean same) {
        static Line of(String what, String sent, String held) {
            return new Line(what, sent, held, sent.equals(held));
        }
    }

    public record DeliveryView(int version, String kind, String status, int attempts) {}
}
