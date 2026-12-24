package switchdesk;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.locks.ReadWriteLock;
import java.util.concurrent.locks.ReentrantReadWriteLock;
import java.util.function.Supplier;

/** Moves record series from the old system to the new one while staff keep editing. */
final class Desk {
    static final int BATCH = 40;
    static final String NO_EDITS = "The old system is not taking edits right now.";

    record CopyResult(String state, String from, int read, int written, int unchanged, Integer stoppedAfter) {}

    record HelpfulResult(List<Advisor.Option> rules, CopyResult copy) {}

    record MoveResult(boolean done, String headline, List<String> steps) {}

    record Lookup(String answeredBy, Answer answer, int rev, String access, Answer oldAnswer, Answer newAnswer, String note) {}

    record Waiting(String id, int edits, String reason) {}

    private static final class CopyStopped extends RuntimeException {
        CopyStopped() {
            super(null, null, false, false);
        }
    }

    /** Edits share {@code route}; a switch takes it alone, which is the only moment staff have to wait. */
    private record Gate(ReadWriteLock route, Object copying, Object delivering) {}

    private final OldStore old = new OldStore();
    private final NewStore fresh = new NewStore();
    private final Map<String, Series> series = new LinkedHashMap<>();
    private final Map<String, Gate> gates = new HashMap<>();
    private final int thisYear;

    private Desk(int thisYear) {
        this.thisYear = thisYear;
    }

    static Desk sample(int thisYear) {
        var desk = new Desk(thisYear);
        Seed.fill(desk);
        return desk;
    }

    void addSeries(Series s, List<OldRow> rows, Rules rules, int alreadyCopied) {
        series.put(s.code(), s);
        gates.put(s.code(), new Gate(new ReentrantReadWriteLock(true), new Object(), new Object()));
        old.inTransaction(() -> {
            rows.forEach(old::insert);
            return null;
        });
        fresh.inTransaction(() -> {
            rows.stream().limit(alreadyCopied).forEach(r -> fresh.load(Loader.load(r, s, rules, null)));
            boolean done = alreadyCopied >= rows.size();
            fresh.createSeries(s.code(), "OLD", rules, done ? null : rows.get(alreadyCopied).id(), done ? "DONE" : "STOPPED");
            return null;
        });
        fresh.log(s.code(), alreadyCopied >= rows.size() ? "All " + rows.size() + " records were copied once."
            : "The copy stopped after " + alreadyCopied + " of " + rows.size() + " records.");
    }

    void close() {
        old.close();
        fresh.close();
    }

    List<Series> series() {
        return List.copyOf(series.values());
    }

    Series series(String code) {
        var s = code == null ? null : series.get(code);
        if (s == null) throw new Missing("There is no series \"" + code + "\".");
        return s;
    }

    private <T> T sharing(String code, Supplier<T> work) {
        var lock = gates.get(series(code).code()).route().readLock();
        lock.lock();
        try {
            return work.get();
        } finally {
            lock.unlock();
        }
    }

    private <T> T alone(String code, Supplier<T> work) {
        var lock = gates.get(series(code).code()).route().writeLock();
        lock.lock();
        try {
            return work.get();
        } finally {
            lock.unlock();
        }
    }

    // Reading

    Rules rules(String code) {
        return fresh.rules(series(code).code());
    }

    String answering(String code) {
        return fresh.answering(series(code).code());
    }

    NewStore.Copy copyState(String code) {
        return fresh.copy(series(code).code());
    }

    List<OldRow> oldRows(String code) {
        return old.rows(series(code).code());
    }

    OldRow oldRow(String id) {
        return old.row(id).orElseThrow(() -> new Missing("There is no record \"" + id + "\"."));
    }

    List<NewStore.Event> events(String code) {
        return fresh.events(series(code).code());
    }

    List<NewStore.Decided> decisions(String code) {
        return fresh.decisions(series(code).code());
    }

    private Map<String, Decision> decided(String code) {
        var out = new HashMap<String, Decision>();
        fresh.decisions(code).forEach(d -> out.put(d.id(), d.decision()));
        return out;
    }

    List<Waiting> waiting(String code) {
        return fresh.pending(series(code).code()).stream().map(p -> new Waiting(p.id(), p.edits(), p.reason())).toList();
    }

    boolean oldSystemTakesEdits() {
        return old.takesEdits();
    }

    Check check(String code) {
        return sharing(code, () -> compareAll(series(code)));
    }

    private Check compareAll(Series s) {
        var tally = new Check.Tally();
        var there = fresh.rows(s.code());
        var decisions = decided(s.code());
        var rules = fresh.rules(s.code());
        boolean oldAnswers = fresh.answering(s.code()).equals("OLD");
        for (var was : old.rows(s.code())) {
            var now = there.remove(was.id());
            if (now == null) {
                tally.missing(was.id());
                continue;
            }
            var decision = decisions.get(was.id());
            boolean edited = was.rev() != now.rev();
            if (edited && !oldAnswers) {
                tally.edited();
                continue;
            }
            // An edited record is judged on what the switch would load, so an edit that opens a record shows at once.
            var judged = edited ? Loader.load(was, s, rules, decision) : now;
            var found = RecordCheck.differences(was, judged, s, decision, thisYear);
            if (!found.isEmpty()) tally.different(found);
            else if (edited) tally.edited();
            else if (RecordCheck.carriesAcceptedDamage(was, decision)) tally.accepted();
            else tally.same();
        }
        there.keySet().stream().sorted().forEach(tally::extra);
        return tally.result();
    }

    private Advisor advisor(String code) {
        var s = series(code);
        return new Advisor(s, old.rows(s.code()), decided(s.code()), thisYear);
    }

    Map<Cause, List<Advisor.Option>> advice(String code) {
        return advisor(code).options(rules(code));
    }

    Lookup lookup(String code, String id) {
        return sharing(code, () -> {
            var s = series(code);
            var was = inSeries(s, id);
            var now = fresh.row(id).orElse(null);
            var oldAnswer = OldSystem.answer(was, s, thisYear);
            var newAnswer = now == null ? null : NewSystem.answer(now, thisYear);
            boolean byNew = fresh.answering(s.code()).equals("NEW");
            return new Lookup(byNew ? "NEW" : "OLD", byNew ? newAnswer : oldAnswer, byNew ? now.rev() : was.rev(),
                byNew ? now.access() : was.code(), oldAnswer, newAnswer, now == null ? null : now.note());
        });
    }

    private OldRow inSeries(Series s, String id) {
        return old.row(id == null ? "" : id).filter(r -> r.series().equals(s.code()))
            .orElseThrow(() -> new Missing("There is no record \"" + id + "\" in " + s.name() + "."));
    }

    List<Answer> export(String code, boolean fromNew) {
        var s = series(code);
        return fromNew
            ? fresh.rows(s.code()).values().stream().sorted(java.util.Comparator.comparing(NewRow::id)).map(r -> NewSystem.answer(r, thisYear)).toList()
            : old.rows(s.code()).stream().map(r -> OldSystem.answer(r, s, thisYear)).toList();
    }

    // Copying

    private void onlyWhileOldAnswers(Series s, String what) {
        if (fresh.answering(s.code()).equals("NEW")) {
            throw new Conflict(what + " would write over edits made in the new system. Go back to the old system first.");
        }
    }

    CopyResult changeRules(String code, Rules rules, Integer stopAfter) {
        return sharing(code, () -> {
            var s = series(code);
            onlyWhileOldAnswers(s, "A copy with other rules");
            fresh.rules(s.code(), rules);
            fresh.log(s.code(), "Loading rules saved: " + describe(rules) + ".");
            return runCopy(s, stopAfter);
        });
    }

    List<String> unmappedCodes(String code) {
        var known = rules(code).codes().keySet();
        return oldRows(code).stream().map(OldRow::code).distinct().filter(c -> !known.contains(c)).sorted().toList();
    }

    static String describe(Rules rules) {
        return Rules.label(rules.text()) + "; " + Rules.label(rules.year()).toLowerCase() + "; " + Rules.label(rules.files()).toLowerCase()
            + "; codes " + String.join(", ", rules.codes().entrySet().stream()
                .map(e -> e.getKey() + " = " + NewSystem.ACCESS.get(e.getValue()).toLowerCase()).toList());
    }

    HelpfulResult useHelpfulRules(String code, Integer stopAfter) {
        var chosen = advisor(code).helpful(rules(code));
        var rules = chosen.isEmpty() ? rules(code) : chosen.getLast().rules();
        return new HelpfulResult(chosen, changeRules(code, rules, stopAfter));
    }

    CopyResult copy(String code, Integer stopAfter) {
        return sharing(code, () -> {
            var s = series(code);
            onlyWhileOldAnswers(s, "A copy");
            return runCopy(s, stopAfter);
        });
    }

    private CopyResult runCopy(Series s, Integer stopAfter) {
        if (stopAfter != null && stopAfter < 1) throw new Invalid("The copy can only be stopped after at least one record.");
        synchronized (gates.get(s.code()).copying()) {
            var rules = fresh.rules(s.code());
            var last = fresh.copy(s.code());
            boolean goOn = last.state().equals("STOPPED") && last.next() != null && last.rules().equals(rules.stored());
            String from = goOn ? last.next() : old.batch(s.code(), "", 1).getFirst().id();
            var decisions = decided(s.code());
            int[] count = new int[2];
            fresh.copy(s.code(), new NewStore.Copy(from, "STOPPED", rules.stored()));
            String next = from;
            try {
                while (next != null) {
                    var batch = old.batch(s.code(), next, BATCH + 1);
                    String following = batch.size() > BATCH ? batch.getLast().id() : null;
                    int before = count[0];
                    int written = fresh.inTransaction(() -> {
                        int n = 0;
                        int w = 0;
                        for (var row : batch.subList(0, Math.min(BATCH, batch.size()))) {
                            if (stopAfter != null && before + n >= stopAfter) throw new CopyStopped();
                            if (fresh.load(Loader.load(row, s, rules, decisions.get(row.id())))) w++;
                            n++;
                        }
                        fresh.copy(s.code(), new NewStore.Copy(following, following == null ? "DONE" : "STOPPED", rules.stored()));
                        return w;
                    });
                    count[0] += Math.min(BATCH, batch.size());
                    count[1] += written;
                    next = following;
                }
            } catch (CopyStopped e) {
                fresh.log(s.code(), "The copy stopped after " + stopAfter + " records. " + count[0] + " of them are saved, the open batch was undone.");
                return new CopyResult("STOPPED", from, count[0], count[1], count[0] - count[1], stopAfter);
            }
            fresh.log(s.code(), "Copied from " + from + ": " + Words.count(count[1], "record") + " written, " + (count[0] - count[1]) + " already right.");
            return new CopyResult("DONE", from, count[0], count[1], count[0] - count[1], null);
        }
    }

    void decide(String code, String id, Decision decision, String reason) {
        sharing(code, () -> {
            var s = series(code);
            onlyWhileOldAnswers(s, "Loading this file again");
            var row = inSeries(s, id);
            if (decision == null) throw new Invalid("Choose what to do with the file.");
            if (reason == null || reason.isBlank() || reason.length() > 200) throw new Invalid("Give a reason of at most 200 characters. It goes into the sign-off report.");
            if (Hash.sha256(row.file()).equals(row.recordedSha256())) throw new Invalid("The file of " + id + " matches its checksum. There is nothing to decide.");
            if (decision == Decision.USE_SPARE && (row.spare() == null || !Hash.sha256(row.spare()).equals(row.recordedSha256()))) {
                throw new Invalid("The spare copy of " + id + " does not match the accession checksum either, so it is not used.");
            }
            // A running copy has already read the earlier decisions and could put the damaged file back.
            synchronized (gates.get(s.code()).copying()) {
                fresh.decide(s.code(), new NewStore.Decided(id, decision, reason.strip()));
                fresh.load(Loader.load(row, s, fresh.rules(s.code()), decision));
            }
            fresh.log(s.code(), id + ": " + (decision == Decision.USE_SPARE ? "spare copy loaded" : "moved with its damage and a public note") + ". Reason: " + reason.strip());
            return null;
        });
    }

    // Staff edits

    /** Goes to whichever system answers. The caller never has to know which one that is. */
    void edit(String code, String id, int rev, Change change) {
        if (change == null || (change.title() == null && change.date() == null && change.access() == null)) throw new Invalid("Nothing was changed.");
        if (change.title() != null && (change.title().isBlank() || change.title().length() > 400)) throw new Invalid("A title needs 1 to 400 characters.");
        if (change.title() != null && change.title().chars().anyMatch(Character::isISOControl)) throw new Invalid("A title cannot contain control characters.");
        sharing(code, () -> {
            var s = series(code);
            var was = inSeries(s, id);
            boolean saved;
            String by;
            if (fresh.answering(s.code()).equals("OLD")) {
                by = "old";
                if (!old.takesEdits()) throw new Conflict(NO_EDITS);
                var stored = OldSystem.answer(was, s, thisYear);
                String access = change.access() == null ? was.code() : change.access();
                if (!OldSystem.CODES.containsKey(access)) throw new Invalid("The old system has no access code \"" + access + "\".");
                saved = old.write(id, rev, change.title() == null ? was.title() : OldSystem.encodeTitle(change.title().strip()),
                    OldSystem.encodeDate(change.date() == null ? stored.date() : change.date(), s), access, rev + 1);
            } else {
                by = "new";
                var now = fresh.row(id).orElseThrow();
                String access = change.access() == null ? now.access() : change.access();
                if (!NewSystem.ACCESS.containsKey(access)) throw new Invalid("The new system has no access level \"" + access + "\".");
                saved = fresh.edit(new NewRow(id, s.code(), change.title() == null ? now.title() : change.title().strip(),
                    change.date() == null ? now.date() : Dates.parse(change.date()).text(), access, now.fileName(), now.file(), now.note(), rev + 1), rev);
            }
            if (!saved) throw new Conflict(id + " was changed after you opened it. Look it up again, then repeat your edit.");
            fresh.log(s.code(), id + " edited by staff in the " + by + " system.");
            deliver(s);
            return null;
        });
    }

    void oldSystemTakesEdits(boolean on) {
        old.takesEdits(on);
        for (var s : series.values()) {
            sharing(s.code(), () -> {
                if (fresh.answering(s.code()).equals("NEW")) {
                    fresh.log(s.code(), on ? "The old system takes edits again." : "The old system stopped taking edits.");
                    deliver(s);
                }
                return null;
            });
        }
    }

    /**
     * Brings the old system up to date with edits made in the new one. It sends the record as it is now, not each edit,
     * so running it twice changes nothing and a later edit replaces one that could not be stored.
     */
    private void deliver(Series s) {
        synchronized (gates.get(s.code()).delivering()) {
            for (var pending : fresh.pending(s.code())) {
                var now = fresh.row(pending.id()).orElseThrow();
                var was = old.row(pending.id()).orElseThrow();
                if (!old.takesEdits()) {
                    fresh.held(pending.id(), pending.upTo(), NO_EDITS);
                    continue;
                }
                try {
                    boolean sameAccess = fresh.rules(s.code()).accessFor(was.code()).equals(now.access());
                    old.write(was.id(), was.rev(), OldSystem.encodeTitle(now.title()), OldSystem.encodeDate(now.date(), s),
                        sameAccess ? was.code() : codeFor(now.access()), now.rev());
                    fresh.delivered(pending.id(), pending.upTo());
                } catch (CannotStore e) {
                    fresh.held(pending.id(), pending.upTo(), e.getMessage());
                }
            }
        }
    }

    private static String codeFor(String access) {
        return switch (access) {
            case "OPEN" -> "O";
            case "PART" -> "P";
            case "YEARS_75" -> "Y";
            default -> "C";
        };
    }

    // Switching

    MoveResult switchToNew(String code) {
        return alone(code, () -> {
            var s = series(code);
            if (fresh.answering(s.code()).equals("NEW")) throw new Conflict("The new system already answers for this series.");
            long start = System.nanoTime();
            var steps = new ArrayList<String>();
            steps.add("Staff edits paused");
            int carried = 0;
            var there = fresh.rows(s.code());
            var decisions = decided(s.code());
            var rules = fresh.rules(s.code());
            for (var was : old.rows(s.code())) {
                var now = there.get(was.id());
                if (now != null && now.rev() != was.rev() && fresh.load(Loader.load(was, s, rules, decisions.get(was.id())))) carried++;
            }
            steps.add(carried == 0 ? "No staff edit was waiting" : Words.count(carried, "staff edit") + " carried over");
            var check = compareAll(s);
            steps.add(check.oldCount() + " records compared, " + (check.different() + check.missing() + check.extra()) + " with an open difference");
            if (check.ready()) {
                fresh.answering(s.code(), "NEW");
                steps.add("The new system answers from now on");
            } else {
                steps.add("Nothing was switched, the old system goes on answering");
            }
            steps.add("Edits open again after " + (System.nanoTime() - start) / 1_000_000 + " ms");
            String headline = check.ready() ? "Switched. " + s.name() + " is now answered by the new system." : "Not switched. " + Words.worst(check);
            fresh.log(s.code(), headline + " " + String.join(". ", steps) + ".");
            return new MoveResult(check.ready(), headline, steps);
        });
    }

    MoveResult goBack(String code) {
        return alone(code, () -> {
            var s = series(code);
            if (fresh.answering(s.code()).equals("OLD")) throw new Conflict("The old system already answers for this series.");
            var steps = new ArrayList<String>();
            steps.add("Staff edits paused");
            deliver(s);
            var waiting = waiting(code);
            boolean done = false;
            String headline;
            if (!waiting.isEmpty()) {
                steps.add(Words.count(waiting.size(), "record") + " in the old system would lose an edit");
                headline = "Not switched back. " + waiting.getFirst().id() + " would lose an edit: " + waiting.getFirst().reason();
            } else if (!old.takesEdits()) {
                steps.add("The old system has every edit, but takes no new ones");
                headline = "Not switched back. Staff could not work: the old system is not taking edits right now.";
            } else {
                steps.add("The old system has every edit");
                var check = compareAll(s);
                steps.add(check.oldCount() + " records compared, " + (check.different() + check.missing() + check.extra()) + " with an open difference");
                done = check.ready();
                headline = done ? "Back on the old system. No edit was lost." : "Not switched back. " + Words.worst(check);
            }
            if (done) fresh.answering(s.code(), "OLD");
            steps.add(done ? "The old system answers again" : "The new system goes on answering");
            fresh.log(s.code(), headline + " " + String.join(". ", steps) + ".");
            return new MoveResult(done, headline, steps);
        });
    }
}
