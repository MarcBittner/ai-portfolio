package outagereview;

import java.util.ArrayList;
import java.util.Collection;
import java.util.Comparator;
import java.util.EnumSet;
import java.util.List;
import java.util.Optional;
import java.util.Set;

/** Finds the cheapest set of fixes that passes every drill, by trying sets in order of cost. */
public final class Planner {
    public enum Status { ALREADY_READY, FOUND, NONE, OUT_OF_TIME }

    public record Step(Fix fix, String change, String without) {}

    /** The longest outage the team can still promise when the asked one cannot be met. */
    public record Promise(int unreachableMin, List<Fix> fixes, double firstYear) {}

    public record Plan(Status status, List<Step> steps, double days, double monthly, double firstYear, int tried,
                       String stillFails, Promise promise, boolean promiseCutShort) {}

    public record Applied(Files3 files, List<Fix> done) {}

    private record Found(Set<Fix> fixes, int tried, boolean outOfTime) {}

    private final long deadline;

    private Planner(long budgetMs) { deadline = System.nanoTime() + budgetMs * 1_000_000; }

    public static Plan plan(Files3 files, Facts f, Costs costs, long budgetMs) {
        return new Planner(budgetMs).plan(files, f, costs);
    }

    /** Applies fixes in their fixed order. Those with nothing to change are left out of {@code done}. */
    public static Applied apply(Files3 files, Facts f, Collection<Fix> fixes) {
        List<Fix> done = new ArrayList<>();
        Files3 now = files;
        for (Fix fix : Fix.values()) {
            if (!fixes.contains(fix)) continue;
            Optional<Fix.Change> change = fix.apply(now, f);
            if (change.isEmpty()) continue;
            now = change.get().files();
            done.add(fix);
        }
        return new Applied(now, done);
    }

    private Plan plan(Files3 files, Facts f, Costs costs) {
        if (failure(files, f, Set.of()).isEmpty()) return new Plan(Status.ALREADY_READY, List.of(), 0, 0, 0, 1, null, null, false);
        Found found = search(files, f, costs);
        if (found.fixes != null) {
            List<Step> steps = new ArrayList<>();
            Files3 now = files;
            for (Fix fix : found.fixes) {
                Fix.Change change = fix.apply(now, f).orElseThrow();
                now = change.files();
                Set<Fix> others = EnumSet.copyOf(found.fixes);
                others.remove(fix);
                steps.add(new Step(fix, change.summary(), failure(files, f, others).orElse("Every drill still passes without it")));
            }
            return new Plan(Status.FOUND, steps, costs.days(found.fixes), costs.monthly(found.fixes), costs.firstYear(found.fixes), found.tried, null, null, false);
        }
        if (found.outOfTime) return new Plan(Status.OUT_OF_TIME, List.of(), 0, 0, 0, found.tried, null, null, false);

        Promise promise = null;
        int tried = found.tried;
        boolean fixedBuffer = !allowed(f).contains(Fix.BUFFER);
        long keptS = keptSeconds(files);
        boolean cutShort = false;
        // When one minute cannot be promised either, no longer outage can, and one search settles it.
        Found shortest = search(files, f.withUnreachable(1), costs);
        tried += shortest.tried;
        if (shortest.outOfTime) cutShort = true;
        for (int minutes = f.unreachableMin() - 1; shortest.fixes != null && minutes >= 1; minutes--) {
            if (fixedBuffer && keptS < minutes * 60L) continue;
            Found shorter = search(files, f.withUnreachable(minutes), costs);
            tried += shorter.tried;
            if (shorter.fixes != null) {
                promise = new Promise(minutes, List.copyOf(shorter.fixes), costs.firstYear(shorter.fixes));
                break;
            }
            if (shorter.outOfTime) {
                cutShort = true;
                break;
            }
        }
        String reason = failure(files, f, allowed(f)).orElse("The full set passes, but the search did not reach it");
        return new Plan(Status.NONE, List.of(), 0, 0, 0, tried, reason, promise, cutShort);
    }

    private static long keptSeconds(Files3 files) {
        Design d = DesignReader.read(files).design();
        return (long) d.buffer() * d.intervalS();
    }

    private static Set<Fix> allowed(Facts f) {
        EnumSet<Fix> all = EnumSet.allOf(Fix.class);
        if (f.firmwareFrozen()) all.removeIf(x -> x.team == Fix.Team.FIRMWARE);
        return all;
    }

    private Found search(Files3 files, Facts f, Costs costs) {
        List<Fix> usable = allowed(f).stream().filter(x -> x.apply(files, f).isPresent()).toList();
        List<Set<Fix>> candidates = new ArrayList<>();
        for (int mask = 0; mask < 1 << usable.size(); mask++) {
            Set<Fix> set = EnumSet.noneOf(Fix.class);
            for (int i = 0; i < usable.size(); i++) if ((mask >> i & 1) == 1) set.add(usable.get(i));
            candidates.add(set);
        }
        candidates.sort(Comparator.<Set<Fix>>comparingDouble(costs::firstYear).thenComparingInt(Set::size));
        int tried = 0;
        for (Set<Fix> set : candidates) {
            if (System.nanoTime() > deadline) return new Found(null, tried, true);
            Applied applied = apply(files, f, set);
            // A fix that changes nothing in this set would be paid for nothing. The smaller set is tried anyway.
            if (applied.done.size() < set.size()) continue;
            tried++;
            if (Review.firstFailure(DesignReader.read(applied.files), f).isEmpty()) return new Found(set, tried, false);
        }
        return new Found(null, tried, false);
    }

    private static Optional<String> failure(Files3 files, Facts f, Set<Fix> fixes) {
        return Review.firstFailure(DesignReader.read(apply(files, f, fixes).files), f);
    }
}
