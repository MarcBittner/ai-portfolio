package transfers;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import org.springframework.stereotype.Component;

/** Turns platform goals and a fixed team into an executable, dependency-ordered roadmap with named deferrals. */
@Component
public class Roadmap {
    public record Item(String id, String title, String category, int effortWeeks, List<String> dependsOn, String outcome) {}

    public record PlanItem(String id, String title, String category, int effortWeeks, List<String> dependsOn, String outcome,
                           String status, Integer startWeek, Integer endWeek, String reason) {}

    public record CategoryTotal(String category, int scheduledEffortWeeks, double sharePct, int itemsScheduled, String note) {}

    public record Check(String name, boolean pass, String detail) {}

    public record PlanReq(Integer engineers, Integer weeks, String goal, Integer promiseWeek) {}

    public record Plan(String goal, int engineers, double effectiveEngineers, int weeks, double capacityEngineerWeeks,
                       double scheduledEngineerWeeks, double loadPct, List<PlanItem> items,
                       List<CategoryTotal> categories, List<Check> checks, List<String> deferred, String summary) {}

    public static final String NEW = "new-capability";
    public static final String REL = "reliability";
    public static final String OPS = "operational-health";
    public static final String SUS = "sustainability";
    static final List<String> CATEGORIES = List.of(NEW, REL, OPS, SUS);
    static final double ON_CALL_RESERVE = 0.15;

    public static final List<Item> BACKLOG = List.of(
            new Item("R1", "Parity harness: dual-run legacy and next generation on replayed traffic", REL, 2, List.of(),
                    "Every aggregate and count compared against the oracle before any live traffic moves"),
            new Item("R2", "Exactly-once ingestion and late-event watermarks", REL, 3, List.of("R1"),
                    "Fixes the completeness breach: late deliveries applied, duplicate deliveries dropped"),
            new Item("R3", "Staged rollout and cutover of the next-generation platform", NEW, 3, List.of("R1", "R2"),
                    "Shadow, canary and full cutover with gates and one-step rollback"),
            new Item("R4", "Onboard the Arbitrum network: ingest, enrich and serve", NEW, 4, List.of("R2"),
                    "Closes the coverage gap for a network the legacy pipeline does not serve"),
            new Item("R5", "Freshness and completeness alerting with on-call runbooks", OPS, 2, List.of("R2"),
                    "Lag and completeness alerts with a runbook per signal"),
            new Item("R6", "Consumer contract tests and sign-off board", REL, 2, List.of("R1"),
                    "Four downstream products sign off schema compatibility before each stage"),
            new Item("R7", "Retire legacy hourly partitions and archive cold data", SUS, 4, List.of("R3"),
                    "Removes the legacy store's storage growth and batch backfill cost"),
            new Item("R8", "Cluster-aware address search index", NEW, 3, List.of("R4"),
                    "Investigators search addresses by cluster without scanning the serving store"),
            new Item("R9", "Review-gated AI-assisted change workflow for pipeline configs", SUS, 2, List.of(),
                    "Agent drafts config and mapping changes; a reviewer and the gates approve every change"),
            new Item("R10", "Per-network serving budget alarms and cost review", OPS, 2, List.of("R2"),
                    "Cost per network stays inside the serving budget with a monthly review"));

    static final Map<String, List<String>> ORDERS = new LinkedHashMap<>();
    static final Map<String, String> GOAL_TEXT = new LinkedHashMap<>();
    static {
        ORDERS.put("balanced", List.of("R1", "R2", "R3", "R4", "R5", "R6", "R10", "R9", "R7", "R8"));
        ORDERS.put("network_promise", List.of("R1", "R2", "R4", "R8", "R3", "R5", "R6", "R10", "R9", "R7"));
        ORDERS.put("reliability_freeze", List.of("R1", "R2", "R5", "R6", "R10", "R3", "R9", "R7", "R4", "R8"));
        GOAL_TEXT.put("balanced", "Balance new capability with reliability, operational health and technical sustainability.");
        GOAL_TEXT.put("network_promise", "Prioritise the Arbitrum network promise; defer sustainability work that the dependency chain pushes past the window.");
        GOAL_TEXT.put("reliability_freeze", "Freeze new customer capabilities until reliability, operational health and sustainability work lands.");
    }

    public Plan plan(PlanReq req) {
        int engineers = req == null || req.engineers() == null ? 4 : req.engineers();
        int weeks = req == null || req.weeks() == null ? 10 : req.weeks();
        String goal = req == null || req.goal() == null ? "balanced" : req.goal();
        int promiseWeek = req == null || req.promiseWeek() == null ? 8 : req.promiseWeek();
        if (engineers < 1 || engineers > 40) throw new IllegalArgumentException("engineers must be between 1 and 40");
        if (weeks < 1 || weeks > 52) throw new IllegalArgumentException("weeks must be between 1 and 52");
        if (!ORDERS.containsKey(goal)) throw new IllegalArgumentException("goal must be balanced, network_promise or reliability_freeze");
        if (promiseWeek < 1 || promiseWeek > weeks) throw new IllegalArgumentException("promiseWeek must be between 1 and weeks");

        double effective = Math.round(engineers * (1 - ON_CALL_RESERVE) * 10.0) / 10.0;
        double capacity = effective * weeks;
        double[] load = new double[weeks];
        Map<String, Item> byId = new LinkedHashMap<>();
        for (Item it : BACKLOG) byId.put(it.id(), it);
        Map<String, Integer> endWeek = new LinkedHashMap<>();
        Map<String, Integer> startWeek = new LinkedHashMap<>();
        List<PlanItem> items = new ArrayList<>();
        Set<String> excluded = goal.equals("reliability_freeze") ? Set.of("R4", "R8") : Set.of();
        int scheduledEffort = 0;
        List<String> deferred = new ArrayList<>();

        for (String id : ORDERS.get(goal)) {
            Item it = byId.get(id);
            if (excluded.contains(id)) {
                String reason = "deprioritised under " + goal + ": new customer capability waits until reliability and operational health work lands";
                deferred.add(id);
                items.add(new PlanItem(it.id(), it.title(), it.category(), it.effortWeeks(), it.dependsOn(), it.outcome(),
                        "deferred", null, null, reason));
                continue;
            }
            String blockedDep = null;
            int earliest = 0;
            for (String dep : it.dependsOn()) {
                if (!endWeek.containsKey(dep)) {
                    blockedDep = dep;
                    break;
                }
                earliest = Math.max(earliest, endWeek.get(dep));
            }
            if (blockedDep != null) {
                String reason = "blocked by deferred dependency " + blockedDep;
                deferred.add(id);
                items.add(new PlanItem(it.id(), it.title(), it.category(), it.effortWeeks(), it.dependsOn(), it.outcome(),
                        "deferred", null, null, reason));
                continue;
            }
            int start = -1;
            for (int s = earliest; s + it.effortWeeks() <= weeks; s++) {
                boolean fits = true;
                for (int w = s; w < s + it.effortWeeks(); w++) {
                    if (load[w] + 1 > effective + 1e-9) {
                        fits = false;
                        break;
                    }
                }
                if (fits) {
                    start = s;
                    break;
                }
            }
            if (start < 0) {
                String reason = earliest + it.effortWeeks() > weeks
                        ? "dependency chain finishes at week " + (earliest + it.effortWeeks()) + ", past the " + weeks + "-week window"
                        : "no engineer slot for " + it.effortWeeks() + " consecutive weeks inside the " + weeks + "-week window";
                deferred.add(id);
                items.add(new PlanItem(it.id(), it.title(), it.category(), it.effortWeeks(), it.dependsOn(), it.outcome(),
                        "deferred", null, null, reason));
                continue;
            }
            for (int w = start; w < start + it.effortWeeks(); w++) load[w] += 1;
            startWeek.put(id, start);
            endWeek.put(id, start + it.effortWeeks());
            scheduledEffort += it.effortWeeks();
            items.add(new PlanItem(it.id(), it.title(), it.category(), it.effortWeeks(), it.dependsOn(), it.outcome(),
                    "scheduled", start, start + it.effortWeeks(), "starts after " + (it.dependsOn().isEmpty() ? "the team is available" : "its dependencies " + it.dependsOn())));
        }

        // Stable display order: scheduled by start week, then deferred in priority order.
        List<PlanItem> ordered = new ArrayList<>(items);
        ordered.sort(Comparator.comparing((PlanItem p) -> p.status().equals("scheduled") ? 0 : 1)
                .thenComparing(p -> p.startWeek() == null ? Integer.MAX_VALUE : p.startWeek())
                .thenComparing(PlanItem::id));

        List<CategoryTotal> cats = new ArrayList<>();
        double maxShare = 0;
        for (String c : CATEGORIES) {
            int effort = 0, count = 0;
            List<String> notes = new ArrayList<>();
            for (PlanItem p : ordered) {
                if (!p.category().equals(c)) continue;
                if (p.status().equals("scheduled")) {
                    effort += p.effortWeeks();
                    count++;
                } else {
                    notes.add(p.id() + " deferred: " + p.reason());
                }
            }
            double share = scheduledEffort == 0 ? 0 : 100.0 * effort / scheduledEffort;
            maxShare = Math.max(maxShare, share);
            String note = notes.isEmpty() ? (count == 0 ? "nothing planned this quarter" : "all items scheduled")
                    : String.join("; ", notes);
            cats.add(new CategoryTotal(c, effort, Math.round(share * 10.0) / 10.0, count, note));
        }

        List<Check> checks = new ArrayList<>();
        boolean capOk = scheduledEffort <= capacity + 1e-9;
        checks.add(new Check("capacity_respected", capOk,
                String.format("scheduled %.0f of %.1f engineer-weeks (%.0f%% of capacity, on-call reserve %.0f%% off the top)",
                        (double) scheduledEffort, capacity, capacity == 0 ? 0 : 100 * scheduledEffort / capacity, ON_CALL_RESERVE * 100)));
        boolean depsOk = true;
        List<String> depProblems = new ArrayList<>();
        for (PlanItem p : ordered) {
            if (!p.status().equals("scheduled")) continue;
            for (String dep : p.dependsOn()) {
                Integer dEnd = endWeek.get(dep);
                if (dEnd == null || dEnd > p.startWeek()) {
                    depsOk = false;
                    depProblems.add(p.id() + " starts before " + dep + " ends");
                }
            }
        }
        checks.add(new Check("dependencies_ordered", depsOk,
                depsOk ? "every scheduled item starts at or after its dependencies finish" : String.join("; ", depProblems)));
        double maxWeekLoad = 0;
        for (double l : load) maxWeekLoad = Math.max(maxWeekLoad, l);
        checks.add(new Check("weekly_load_within_staffing", maxWeekLoad <= effective + 1e-9,
                String.format("peak week load %.0f against %.1f effective engineers", maxWeekLoad, effective)));
        boolean balanceOk = maxShare <= 60.0;
        checks.add(new Check("balanced_portfolio", balanceOk,
                String.format("largest category share is %.1f%% (limit 60%%)", maxShare)));
        if (goal.equals("network_promise")) {
            Integer r4End = endWeek.get("R4");
            boolean promiseOk = r4End != null && r4End <= promiseWeek;
            String detail = r4End == null ? "Arbitrum onboarding is not scheduled inside the window"
                    : r4End <= promiseWeek ? "Arbitrum onboarding finishes at week " + r4End + ", on the week " + promiseWeek + " promise"
                    : "promise at week " + promiseWeek + " at risk: earliest finish is week " + r4End
                    + " because R1 then R2 then R4 is a 9-week dependency chain; more engineers do not shorten it — re-scope (for example a read-only ingest stub) or renegotiate the date";
            checks.add(new Check("network_promise", promiseOk, detail));
        }

        String summary = GOAL_TEXT.get(goal) + " Scheduled " + (BACKLOG.size() - deferred.size()) + " of " + BACKLOG.size()
                + " backlog items using " + scheduledEffort + " engineer-weeks of " + String.format("%.1f", capacity)
                + " available (" + effective + " effective engineers after the on-call reserve). "
                + (deferred.isEmpty() ? "Nothing is deferred." : "Deferred: " + String.join(", ", deferred) + ", each with a named reason.");
        return new Plan(goal, engineers, effective, weeks, capacity, scheduledEffort,
                capacity == 0 ? 0 : Math.round(1000 * scheduledEffort / capacity) / 10.0, ordered, cats, checks, deferred, summary);
    }
}
