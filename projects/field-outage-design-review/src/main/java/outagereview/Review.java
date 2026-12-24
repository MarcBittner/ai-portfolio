package outagereview;

import java.util.ArrayList;
import java.util.List;
import java.util.Optional;

/** The verdict on one design: three drills at launch size, plus the rules that need no drill. */
public record Review(boolean ready, String headline, String summary, List<Stage> path, List<Finding> findings,
                     List<Outcome> drills, List<String> defaults) {
    public enum State { OK, WATCH, FAILS }

    /** One step on the way of a reading: what the design has there and what the launch asks of it. */
    public record Stage(String id, String title, String has, String needs, State state, String where) {}

    public record Finding(boolean blocks, String title, String detail, String where) {}

    /** @param holdsUpTo the largest fleet that passes this drill, 0 when no fleet does */
    public record Outcome(Drill.Result result, boolean passes, String text, int holdsUpTo) {}

    private static final int LARGEST = 1_000_000;

    public static Review of(Design.Read read, Facts f) {
        Design d = read.design();
        List<Drill.Result> results = new ArrayList<>();
        for (Drill drill : Drill.values()) results.add(Simulator.run(d, f, drill));
        List<Finding> findings = findings(read, f, results);
        boolean ready = results.stream().allMatch(Drill.Result::passes) && rules(read).stream().noneMatch(Finding::blocks);
        List<Outcome> outcomes = results.stream()
                .map(r -> new Outcome(r, r.passes(), describe(r, f), holdsUpTo(d, f, r.drill(), r.passes()))).toList();
        return new Review(ready, headline(ready, f), summary(ready, d, results, outcomes, f), path(read, f, results), findings, outcomes, read.defaults());
    }

    /** The first reason the design fails, or empty when it passes. Stops at the first failure. */
    static Optional<String> firstFailure(Design.Read read, Facts f) {
        Design d = read.design();
        Optional<Finding> rule = rules(read).stream().filter(Finding::blocks).findFirst();
        if (rule.isPresent()) return Optional.of(rule.get().title);
        // Two sums that settle most candidates without a simulation.
        if (d.buffer() * (long) d.intervalS() < f.unreachableMin() * 60L) {
            return Optional.of("Devices keep " + Text.minutes(d.bufferMinutes()) + " of readings and overwrite the rest of a "
                    + Text.span(f.unreachableMin()) + " outage");
        }
        if (d.survivesS() < f.databaseDownMin() * 60L) {
            return Optional.of("The queue gives up on a message after " + Text.minutes(d.survivesS() / 60.0) + ", before the database is back");
        }
        for (Drill drill : Drill.values()) {
            Drill.Result r = Simulator.run(d, f, drill);
            if (!r.passes()) return Optional.of((name(drill) + ": " + describe(r, f)).replaceFirst("\\.$", ""));
        }
        return Optional.empty();
    }

    private static int holdsUpTo(Design d, Facts f, Drill drill, boolean launchPasses) {
        int small = launchPasses ? f.launchFleet() : Math.min(f.pilotFleet(), 100);
        if (!launchPasses && !Simulator.run(d, f.withFleet(small), drill).passes()) return 0;
        if (Simulator.run(d, f.withFleet(LARGEST), drill).passes()) return LARGEST;
        double low = small;
        double high = LARGEST;
        while (high / low > 1.02) {
            double middle = Math.sqrt(low * high);
            if (Simulator.run(d, f.withFleet((int) middle), drill).passes()) low = middle; else high = middle;
        }
        double unit = Math.pow(10, Math.max(0, Math.floor(Math.log10(low)) - 1));
        int rounded = (int) (Math.floor(low / unit) * unit);
        return launchPasses ? Math.max(rounded, f.launchFleet()) : rounded;
    }

    static String name(Drill drill) {
        return switch (drill) {
            case NORMAL_DAY -> "Normal day";
            case CLOUD_UNREACHABLE -> "Cloud unreachable";
            case DATABASE_DOWN -> "Database down";
        };
    }

    private static String describe(Drill.Result r, Facts f) {
        if (r.passes()) {
            return r.drill() == Drill.NORMAL_DAY ? "Every reading is stored and no backlog is left."
                    : "Every reading is stored. Caught up " + Text.minutes(Math.ceil(r.catchUpS() / 6.0) / 10) + " after the outage.";
        }
        List<String> parts = new ArrayList<>();
        if (r.lost() > 0) parts.add(Text.readings(r.lost(), "is", "are") + " overwritten on the devices and gone for good");
        if (r.parked() > 0) parts.add(Text.readings(r.parked(), "ends", "end") + " in the dead-letter queue");
        if (r.catchUpS() < 0) {
            parts.add(Text.readings(r.waitingAtEnd(), "still waits", "still wait") + " "
                    + (r.drill() == Drill.NORMAL_DAY ? "after " + Text.minutes(r.endS() / 60.0) + ", with nothing broken" : f.catchUpMin() + " minutes after the outage"));
        }
        return String.join(", ", parts) + ".";
    }

    private static String headline(boolean ready, Facts f) {
        return ready ? "Ready for " + Text.count(f.launchFleet()) + " devices" : "Do not launch " + Text.count(f.launchFleet()) + " devices on this design";
    }

    private static String summary(boolean ready, Design d, List<Drill.Result> results, List<Outcome> outcomes, Facts f) {
        if (ready) {
            Outcome first = outcomes.stream().reduce((a, b) -> b.holdsUpTo < a.holdsUpTo ? b : a).orElseThrow();
            return "All three drills pass with no reading lost. " + (first.holdsUpTo >= LARGEST
                    ? "They still pass at a million devices, the most this review tries."
                    : "The first to fail as the fleet grows is \"" + name(first.result.drill()) + "\", above about "
                            + Text.count(first.holdsUpTo) + " devices.");
        }
        long failed = results.stream().filter(r -> !r.passes()).count();
        long gone = results.stream().mapToLong(r -> r.lost() + r.parked()).max().orElse(0);
        boolean pilotWasFine = outcomes.get(0).holdsUpTo >= f.pilotFleet();
        String start = failed == 0 ? "The drills pass, but a rule below blocks the launch."
                : failed + " of 3 drills " + (failed == 1 ? "fails" : "fail") + ". The worst one leaves " + Text.amount(gone) + " readings lost, or parked in the dead-letter queue.";
        return start + (pilotWasFine ? " The pilot of " + Text.count(f.pilotFleet()) + " devices could not show this: its normal days were fine." : "");
    }

    private static List<Stage> path(Design.Read read, Facts f, List<Drill.Result> results) {
        Design d = read.design();
        long lost = results.stream().mapToLong(Drill.Result::lost).max().orElse(0);
        long peak = results.stream().mapToLong(Drill.Result::peakRequests).max().orElse(0);
        boolean behind = results.stream().anyMatch(r -> r.catchUpS() < 0 && r.turnedAway() > 0);
        boolean turned = results.stream().anyMatch(r -> r.turnedAway() > 0);
        int workers = results.stream().mapToInt(Drill.Result::peakWorkers).max().orElse(0);
        boolean refused = results.stream().anyMatch(r -> r.refusedCalls() > 0);
        boolean timedOut = results.stream().anyMatch(r -> r.timedOutCalls() > 0);
        boolean storeHurts = results.stream().anyMatch(r -> !r.passes() && (r.refusedCalls() > 0 || r.timedOutCalls() > 0));
        boolean shortBuffer = d.buffer() * (long) d.intervalS() < f.unreachableMin() * 60L;
        boolean shortHold = d.survivesS() < f.databaseDownMin() * 60L;
        return List.of(
                new Stage("device", "Device buffer", "Keeps " + Text.minutes(d.bufferMinutes()) + " of readings",
                        "Cloud unreachable for " + Text.minutes(f.unreachableMin()),
                        shortBuffer || lost > 0 ? State.FAILS : State.OK, read.where("fw.OFFLINE_BUFFER_READINGS").orElse("")),
                new Stage("gateway", "API gateway", "Lets in " + Text.count(d.throttleRate()) + " a second, " + Text.count(d.throttleBurst()) + " burst",
                        Text.count(peak) + " requests in the busiest second",
                        behind ? State.FAILS : turned ? State.WATCH : State.OK, read.where("throttling_rate_limit").orElse("account default")),
                new Stage("queue", "Queue", "Retries a message for " + Text.minutes(d.survivesS() / 60.0),
                        "Database down for " + Text.minutes(f.databaseDownMin()),
                        shortHold ? State.FAILS : State.OK, read.where("maxReceives").orElse("no redrive policy")),
                new Stage("connections", "Function to database", Text.count(d.freeConnections(f)) + " free connections" + (d.proxy() ? ", shared by a proxy" : ""),
                        Text.count(workers) + " function workers at the peak" + (timedOut ? ", calls time out" : ""),
                        storeHurts ? State.FAILS : refused || timedOut ? State.WATCH : State.OK,
                        read.where("connections").or(() -> read.where("db")).orElse("")),
                new Stage("table", "Readings table", d.once() == StoreSql.Once.YES ? "Stores a repeated reading once" : "No working guard against repeats",
                        "The queue may deliver a message twice", d.once() == StoreSql.Once.YES ? State.OK : State.FAILS,
                        read.where("sql.insert").orElse("")));
    }

    /** What the drills show, in the order a reading travels, then the rules. */
    private static List<Finding> findings(Design.Read read, Facts f, List<Drill.Result> results) {
        Design d = read.design();
        List<Finding> out = new ArrayList<>();
        if (d.buffer() * (long) d.intervalS() < f.unreachableMin() * 60L) {
            long each = f.unreachableMin() * 60L / d.intervalS() - d.buffer();
            out.add(new Finding(true, "The device forgets before the cloud is back",
                    d.buffer() + " readings, one every " + d.intervalS() + " s, are " + Text.minutes(d.bufferMinutes()) + ". A "
                            + Text.span(f.unreachableMin()) + " outage overwrites at least " + each + " readings on each device.",
                    read.where("fw.OFFLINE_BUFFER_READINGS").orElse("")));
        }
        Drill.Result normal = results.get(0);
        if (d.onClock() && normal.turnedAway() > 0) {
            out.add(new Finding(!normal.passes(), "The fleet reports in the same second",
                    "On average " + Text.count(f.launchFleet() / (double) d.intervalS()) + " requests a second would "
                            + (f.launchFleet() / (double) d.intervalS() <= d.throttleRate() ? "fit" : "not fit either") + ", but all "
                            + Text.count(f.launchFleet()) + " arrive together and the gateway lets in "
                            + Text.count(d.throttleRate() + d.throttleBurst()) + " at most."
                            + (d.jitter() ? "" : " Without jitter, those turned away come back together too."),
                    read.where("fw.REPORT_ON_CLOCK").orElse("")));
        } else if (results.stream().anyMatch(r -> r.turnedAway() > 0 && r.catchUpS() < 0)) {
            out.add(new Finding(true, "The gateway is too narrow for the recovery",
                    "Fresh readings take " + Text.count(f.launchFleet() / (double) d.intervalS()) + " of " + Text.count(d.throttleRate())
                            + " requests a second. The backlog has to fit in the rest, " + d.uploadMax() + " reading"
                            + (d.uploadMax() == 1 ? "" : "s") + " to a request.",
                    read.where("throttling_rate_limit").orElse("account default")));
        }
        if (d.survivesS() < f.databaseDownMin() * 60L) {
            out.add(new Finding(true, "The queue gives up before the database is back",
                    d.maxReceives() + " attempts, " + d.visibilityS() + " s apart: the last one comes " + Text.minutes(d.survivesS() / 60.0)
                            + " after the first, then the message is parked. The drill keeps the database down for " + Text.minutes(f.databaseDownMin()) + ".",
                    read.where("maxReceives").or(() -> read.where("queue")).orElse("")));
        }
        for (Drill.Result r : results) {
            if (r.refusedCalls() > 0) {
                out.add(new Finding(!r.passes(), "More function workers than database connections",
                        name(r.drill()) + ": Lambda starts up to " + Text.count(r.peakWorkers()) + " workers for the backlog, the database has "
                                + Text.count(d.freeConnections(f)) + " connections left. " + Text.count(r.refusedCalls())
                                + " calls are refused, and each refusal uses up an attempt of every message in its batch.",
                        read.where("cap").or(() -> read.where("mapping")).orElse("")));
                break;
            }
        }
        for (Drill.Result r : results) {
            if (r.timedOutCalls() > 0) {
                out.add(new Finding(!r.passes(), "So many writers that none finishes in time",
                        name(r.drill()) + ": the database takes " + Text.count(d.rowsPerSecond(f)) + " rows a second. Shared by the workers of the backlog, a batch takes longer than the "
                                + d.functionTimeoutS() + " s function timeout.",
                        read.where("timeout").or(() -> read.where("function")).orElse("")));
                break;
            }
        }
        if (out.isEmpty() && results.stream().anyMatch(r -> r.catchUpS() < 0)) {
            out.add(new Finding(true, "The store is too slow to catch up",
                    "Fresh readings need " + Text.count(f.launchFleet() / (double) d.intervalS()) + " rows a second. The workers and the database do not clear the backlog on top of that within "
                            + f.catchUpMin() + " minutes.", read.where("mapping").orElse("")));
        }
        out.addAll(rules(read));
        return out;
    }

    private static List<Finding> rules(Design.Read read) {
        Design d = read.design();
        List<Finding> out = new ArrayList<>();
        String insert = read.where("sql.insert").orElse("");
        String why = "A standard queue may deliver a message more than once, and a device resends when it misses the answer. ";
        switch (d.once()) {
            case YES -> { }
            case NO_KEY -> out.add(new Finding(true, "A repeated reading is stored twice", why + "The table has no unique key.", insert));
            case KEY_DOES_NOT_IDENTIFY_READING -> out.add(new Finding(true, "A repeated reading is stored twice",
                    why + "The table has a key, but not one that names a reading by values the device sends.", insert));
            case NO_ON_CONFLICT -> out.add(new Finding(true, "A repeated reading fails its whole batch",
                    why + "The key refuses the repeat, and without \"on conflict\" the insert fails until the batch is parked.", insert));
            case CONFLICT_TARGET_HAS_NO_KEY -> out.add(new Finding(true, "The insert names a key that does not exist",
                    "PostgreSQL refuses \"on conflict\" for columns without a matching unique key.", insert));
        }
        if (d.visibilityS() < d.functionTimeoutS()) {
            out.add(new Finding(true, "AWS refuses this queue for this function",
                    "The visibility timeout (" + d.visibilityS() + " s) must not be shorter than the function timeout (" + d.functionTimeoutS() + " s).",
                    read.where("visibility_timeout_seconds").or(() -> read.where("queue")).orElse("")));
        } else if (d.visibilityS() < 6 * d.functionTimeoutS()) {
            out.add(new Finding(false, "Visibility timeout below the AWS advice",
                    "AWS advises six times the function timeout, here " + 6 * d.functionTimeoutS() + " s. It is " + d.visibilityS()
                            + " s, so a slow batch can be handed out again while it is still being written.",
                    read.where("visibility_timeout_seconds").or(() -> read.where("queue")).orElse("")));
        }
        if (d.batchSize() > 10 && d.windowS() == 0) {
            out.add(new Finding(true, "AWS refuses this batch size", "A batch over 10 messages needs maximum_batching_window_in_seconds of at least 1.",
                    read.where("batch_size").orElse("")));
        }
        if (d.reservedConcurrency() != Design.NONE && (d.maxConcurrency() == Design.NONE || d.maxConcurrency() > d.reservedConcurrency())) {
            out.add(new Finding(false, "The queue may start more workers than the function reserves",
                    "Throttled calls also use up attempts. Set maximum_concurrency to " + d.reservedConcurrency() + " or less.",
                    read.where("reserved_concurrent_executions").orElse("")));
        }
        if (!d.partialBatch()) {
            out.add(new Finding(false, "One bad reading fails its whole batch",
                    "Without ReportBatchItemFailures the other " + (d.batchSize() - 1) + " messages are sent again with it. The handler has to report which one failed.",
                    read.where("mapping").orElse("")));
        }
        if (d.maxReceives() == Design.NONE) {
            out.add(new Finding(false, "No dead-letter queue", "A message that can never be stored is retried until it expires after "
                    + Text.minutes(d.retentionS() / 60.0) + ", and then it is gone without a trace.", read.where("queue").orElse("")));
        } else if (d.dlqRetentionS() != Design.NONE && d.dlqRetentionS() <= d.retentionS()) {
            out.add(new Finding(false, "Parked messages may expire before anyone looks",
                    "The dead-letter queue keeps the original age of a message. Give it a longer message_retention_seconds than the main queue.",
                    read.where("maxReceives").orElse("")));
        }
        return out;
    }
}
