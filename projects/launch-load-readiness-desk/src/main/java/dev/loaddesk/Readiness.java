package dev.loaddesk;

import java.util.List;
import java.util.Locale;

/** Turns a sizing estimate and the run's counts into the three questions a client asks before launch. */
final class Readiness {
    static final double PEAK = 1.5;
    static final double MS_PER_WRITE = 4;
    static final double MS_PER_ROW = 0.2;

    private Readiness() {
    }

    /** A sizing assumption, not a measurement: each write costs a round trip plus a cost per row. */
    static int ratePerConsumer(int batchSize) {
        return (int) (batchSize * 1000 / (MS_PER_WRITE + MS_PER_ROW * batchSize));
    }

    static RunResult judge(Program program, Design design, Ingest.Counts c) {
        int rate = ratePerConsumer(design.batchSize());
        int capacity = rate * design.activeConsumers();
        int launch = (int) Math.ceil(program.launchPerSecond());
        long backlog = Math.max(0, launch - capacity) * 3600L;
        boolean keepsUp = capacity >= launch * PEAK;

        String idle = design.consumers() > design.partitions()
                ? " " + (design.consumers() - design.partitions()) + " consumers sit idle: a partition has one reader."
                : "";
        var speed = new RunResult.Gate("Keeps up on launch day", keepsUp,
                number(capacity) + " readings/s capacity against " + number(launch) + "/s from "
                        + number(program.launchDevices()) + " devices (" + number((int) Math.ceil(program.pilotPerSecond()))
                        + "/s in pilot), with 50% room for peaks."
                        + (backlog > 0 ? " Backlog after one hour: " + number(backlog) + "." : "") + idle,
                keepsUp ? "" : "Write in larger batches, then add partitions and consumers together.");
        var exact = new RunResult.Gate("Totals stay exact", c.duplicates() == 0,
                c.duplicates() == 0
                        ? "Consumer restarts redelivered " + number(c.redelivered()) + " readings; none was counted twice."
                        : number(c.duplicates()) + " readings were counted twice after consumer restarts.",
                c.duplicates() == 0 ? "" : "Turn on skip repeats, so a redelivered reading is ignored.");
        var flowing = new RunResult.Gate("One bad message stops nothing", c.blocked() == 0,
                c.blocked() == 0
                        ? "All good readings stored; " + c.parked() + " unreadable ones parked for review."
                        : number(c.blocked()) + " good readings are stuck behind unreadable messages.",
                c.blocked() == 0 ? "" : "Turn on dead-letter parking.");
        var gates = List.of(speed, exact, flowing);
        return new RunResult(design, Ingest.SENT, Ingest.BROKEN, c.redelivered(), c.stored(), c.duplicates(), c.parked(),
                c.blocked(), rate, capacity, launch, backlog, gates, gates.stream().allMatch(RunResult.Gate::passed));
    }

    private static String number(long n) {
        return String.format(Locale.US, "%,d", n);
    }
}
