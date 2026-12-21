package transfers;

import java.time.Instant;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import org.springframework.stereotype.Component;

/** Staged rollout of the next-generation platform: gates must pass before live traffic share moves. */
@Component
public class Rollout {
    public record StageDef(String id, String label, int liveSharePct, int mirroredSharePct, int liveRps,
                           double errorRatePct, long p95LagSec, int costDeltaPct) {}

    public record StageInfo(String id, String label, int liveSharePct, int mirroredSharePct, int liveRps,
                            double errorRatePct, long p95LagSec, int costDeltaPct, String status) {}

    public record Requirement(String scenario, boolean met) {}

    public record AuditEntry(int n, String time, String action, String detail) {}

    public record State(String currentStage, String nextStage, List<StageInfo> stages, List<Requirement> nextRequirements,
                        boolean latestPass, String latestScenario, String latestVerdict, List<String> latestFailedGates,
                        List<AuditEntry> log, String note) {}

    public record AdvanceResult(boolean ok, String error, State state) {}

    public static final List<StageDef> STAGES = List.of(
            new StageDef("SHADOW", "Shadow mirror", 0, 100, 0, 0.00, 28, 8),
            new StageDef("CANARY_1", "Canary 1%", 1, 100, 12, 0.02, 29, 9),
            new StageDef("CANARY_5", "Canary 5%", 5, 100, 60, 0.03, 30, 10),
            new StageDef("CANARY_25", "Canary 25%", 25, 75, 300, 0.04, 31, 12),
            new StageDef("CANARY_50", "Canary 50%", 50, 50, 600, 0.05, 33, 15),
            new StageDef("ALL_100", "Full traffic", 100, 0, 1200, 0.06, 35, 18));

    static final Map<String, List<String>> REQUIRED = new LinkedHashMap<>();
    static {
        REQUIRED.put("CANARY_1", List.of("clean"));
        REQUIRED.put("CANARY_5", List.of("clean", "late_and_duplicate"));
        REQUIRED.put("CANARY_25", List.of("clean", "late_and_duplicate"));
        REQUIRED.put("CANARY_50", List.of("clean", "late_and_duplicate"));
        REQUIRED.put("ALL_100", List.of("clean", "late_and_duplicate"));
    }

    private int index = 0;
    private Validator.Validation latest;
    private final Set<String> passedScenarios = new LinkedHashSet<>();
    private final List<AuditEntry> log = new ArrayList<>();

    public synchronized Validator.Validation recordValidation(Validator.Validation v) {
        latest = v;
        if (v.passed()) passedScenarios.add(v.scenario());
        else passedScenarios.remove(v.scenario());
        return v;
    }

    public synchronized void reset() {
        index = 0;
        latest = null;
        passedScenarios.clear();
        log.clear();
    }

    private static String nextStageId(int idx) {
        return idx + 1 < STAGES.size() ? STAGES.get(idx + 1).id() : null;
    }

    public synchronized State state() {
        List<StageInfo> stages = new ArrayList<>();
        for (int i = 0; i < STAGES.size(); i++) {
            StageDef s = STAGES.get(i);
            String st = i < index ? "done" : i == index ? "current" : "pending";
            stages.add(new StageInfo(s.id(), s.label(), s.liveSharePct(), s.mirroredSharePct(), s.liveRps(),
                    s.errorRatePct(), s.p95LagSec(), s.costDeltaPct(), st));
        }
        String next = nextStageId(index);
        List<Requirement> reqs = new ArrayList<>();
        if (next != null) {
            for (String sc : REQUIRED.getOrDefault(next, List.of())) {
                reqs.add(new Requirement(sc, passedScenarios.contains(sc)));
            }
        }
        List<String> failed = new ArrayList<>();
        if (latest != null) {
            for (Validator.Gate g : latest.gates()) if (!g.pass()) failed.add(g.name());
        }
        String note;
        if (index == STAGES.size() - 1) {
            note = "Next-generation platform serves 100% of live traffic. Further changes need a fresh validation cycle.";
        } else if (latest == null) {
            note = "Run shadow validation first: no live traffic moves without a passing validation report.";
        } else if (!latest.passed()) {
            note = "Latest validation (" + latest.scenario() + ") is BLOCKED on " + String.join(", ", failed)
                    + ". Fix the failed gate and rerun before any traffic moves.";
        } else if (!reqs.stream().allMatch(Requirement::met)) {
            List<String> missing = new ArrayList<>();
            for (Requirement r : reqs) if (!r.met()) missing.add(r.scenario());
            note = "To reach " + next + " a passing validation for " + String.join(" and ", missing) + " is still required.";
        } else {
            note = "All gates for " + next + " pass. Advancing moves live traffic share to "
                    + STAGES.get(index + 1).liveSharePct() + "% with rollback to " + STAGES.get(index).id() + " available.";
        }
        return new State(STAGES.get(index).id(), next, stages, reqs,
                latest != null && latest.passed(), latest == null ? null : latest.scenario(),
                latest == null ? null : latest.verdict(), failed, List.copyOf(log), note);
    }

    public synchronized AdvanceResult advance() {
        String next = nextStageId(index);
        if (next == null) {
            return new AdvanceResult(false, "Already at full rollout (ALL_100).", state());
        }
        if (latest == null) {
            return new AdvanceResult(false, "Run shadow validation in step 2 first: no live traffic moves without a validation report.", state());
        }
        if (!latest.passed()) {
            List<String> failed = new ArrayList<>();
            for (Validator.Gate g : latest.gates()) if (!g.pass()) failed.add(g.name());
            return new AdvanceResult(false, "Latest validation (" + latest.scenario() + ") is BLOCKED on "
                    + String.join(", ", failed) + ".", state());
        }
        List<String> missing = new ArrayList<>();
        for (String sc : REQUIRED.getOrDefault(next, List.of())) if (!passedScenarios.contains(sc)) missing.add(sc);
        if (!missing.isEmpty()) {
            return new AdvanceResult(false, "Before " + next + " run a passing validation for: " + String.join(", ", missing) + ".", state());
        }
        index++;
        log.add(new AuditEntry(log.size() + 1, Instant.now().toString(), "ADVANCE",
                STAGES.get(index - 1).id() + " -> " + STAGES.get(index).id() + " (validated: " + String.join(", ", passedScenarios) + ")"));
        return new AdvanceResult(true, null, state());
    }

    public synchronized AdvanceResult rollback() {
        if (index == 0) {
            return new AdvanceResult(false, "Already at SHADOW: no live traffic to pull back.", state());
        }
        int from = index;
        index--;
        log.add(new AuditEntry(log.size() + 1, Instant.now().toString(), "ROLLBACK",
                STAGES.get(from).id() + " -> " + STAGES.get(index).id() + " (traffic returned to the previous stage)"));
        return new AdvanceResult(true, null, state());
    }
}
