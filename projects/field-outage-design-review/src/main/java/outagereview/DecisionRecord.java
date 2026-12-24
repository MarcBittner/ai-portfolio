package outagereview;

import java.util.List;

/** The review as a Markdown page for the client folder: what was decided, why, what it costs, what stays open. */
final class DecisionRecord {
    static String of(String program, Files3 before, Facts f, Costs costs, List<Fix> chosen) {
        Planner.Applied applied = Planner.apply(before, f, chosen);
        Design.Read read = DesignReader.read(applied.files());
        Review review = Review.of(read, f);
        StringBuilder out = new StringBuilder();
        out.append("# Launch design: ").append(oneLine(program)).append("\n\n");
        out.append("**").append(review.headline()).append(".** ").append(review.summary()).append("\n\n");
        out.append("## The promise\n\n")
                .append("- Launch fleet: ").append(Text.count(f.launchFleet())).append(" devices (pilot: ").append(Text.count(f.pilotFleet())).append(")\n")
                .append("- No reading is lost when the cloud is unreachable for ").append(Text.minutes(f.unreachableMin()))
                .append(" or the database is down for ").append(Text.minutes(f.databaseDownMin())).append("\n")
                .append("- Caught up within ").append(Text.minutes(f.catchUpMin())).append("\n\n");
        out.append("## Changes\n\n");
        if (applied.done().isEmpty()) {
            out.append("None. This records the design as it stands.\n\n");
        } else {
            out.append("| Change | Team | Days | $/month |\n|---|---|---|---|\n");
            Files3 now = before;
            for (Fix fix : applied.done()) {
                Fix.Change change = fix.apply(now, f).orElseThrow();
                now = change.files();
                Costs.Cost c = costs.fixes().get(fix);
                out.append("| ").append(fix.title).append(". ").append(change.summary()).append(" | ").append(team(fix)).append(" | ")
                        .append(Text.trim(c.days())).append(" | ").append(Text.trim(c.monthly())).append(" |\n");
            }
            out.append("\nTotal: ").append(Text.trim(costs.days(applied.done()))).append(costs.days(applied.done()) == 1 ? " day, $" : " days, $").append(Text.count(costs.firstYear(applied.done())))
                    .append(" in the first year at a day rate of $").append(Text.trim(costs.dayRate())).append(".\n\n");
        }
        out.append("## Drills at launch size\n\n| Drill | Result | What happens |\n|---|---|---|\n");
        for (Review.Outcome o : review.drills()) {
            out.append("| ").append(Review.name(o.result().drill())).append(" | ").append(o.passes() ? "Passes" : "Fails").append(" | ").append(o.text()).append(" |\n");
        }
        out.append("\n## Open points\n\n");
        if (review.findings().isEmpty()) out.append("- None found.\n");
        for (Review.Finding x : review.findings()) {
            out.append("- ").append(x.blocks() ? "**Blocks the launch.** " : "").append(x.title()).append(" (").append(x.where()).append("). ").append(x.detail()).append("\n");
        }
        out.append("\n## Taken as given\n\n- Load test on ").append(f.loadTestClass()).append(": ").append(f.batchFixedMs()).append(" ms per batch, ")
                .append(Text.count(f.rowsPerSec())).append(" rows a second one by one, ").append(Text.count(f.bulkRowsPerSec())).append(" in bulk\n");
        for (String x : read.defaults()) out.append("- ").append(x).append("\n");
        String diff = Diff.of(before, applied.files());
        if (!diff.isEmpty()) out.append("\n## Patch\n\n````diff\n").append(diff).append("````\n");
        return out.toString();
    }

    private static String team(Fix fix) { return fix.team.name().charAt(0) + fix.team.name().substring(1).toLowerCase(java.util.Locale.ROOT); }

    private static String oneLine(String program) {
        String name = program == null ? "" : program.replaceAll("[\\p{Cntrl}|#*`<>\\[\\]]", " ").strip();
        return name.isEmpty() ? "unnamed program" : name.substring(0, Math.min(80, name.length()));
    }

    private DecisionRecord() {}
}
