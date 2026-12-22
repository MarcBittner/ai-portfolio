package dev.changereview;

import com.fasterxml.jackson.databind.node.ObjectNode;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;

public record Review(String id, String title, String author, String account, String region, int tier,
        String verdict, List<Finding> findings, double monthlyDelta, int resourceCount, String comment) {

    public record Finding(String standard, String area, String severity, String title, String resource,
            String postMortem, String fix, boolean autoFix) {}

    static Review of(Change change) {
        List<Finding> findings = new ArrayList<>();
        for (Standard s : Standards.ALL) {
            for (ObjectNode r : change.resources()) {
                if (s.broken().test(change, r)) {
                    findings.add(new Finding(s.id(), s.area(), s.severity().name(), s.title(),
                            r.path("address").asText(r.path("type").asText()), s.postMortem(), s.fixText(),
                            s.fix() != null));
                }
            }
        }
        findings.sort(Comparator.comparing(f -> Standard.Severity.valueOf(f.severity())));
        String verdict = findings.stream().anyMatch(f -> f.severity().equals("BLOCK")) ? "Blocked"
                : findings.stream().anyMatch(f -> f.severity().equals("CHANGE")) ? "Changes requested" : "Approve";
        double delta = Cost.monthlyDelta(change);
        return new Review(change.id(), change.title(), change.author(), change.account(), change.region(),
                change.tier(), verdict, findings, delta, change.resources().size(),
                comment(change, verdict, findings, delta));
    }

    /** The change with every automatic fix written into its planned state. */
    static Change withFixes(Change original) {
        Change fixed = original.copy();
        for (Standard s : Standards.ALL) {
            if (s.fix() == null) {
                continue;
            }
            for (ObjectNode r : fixed.resources()) {
                if (s.broken().test(fixed, r)) {
                    s.fix().accept((ObjectNode) Plan.after(r));
                }
            }
        }
        return fixed;
    }

    private static String comment(Change c, String verdict, List<Finding> findings, double delta) {
        StringBuilder out = new StringBuilder("## Architecture review: " + verdict + "\n\n")
                .append(c.account()).append(" / ").append(c.region()).append(", tier ").append(c.tier())
                .append(". Estimated cost change: ").append(delta >= 0 ? "+$" : "-$")
                .append(Math.abs(Math.round(delta))).append(" a month.\n");
        if (findings.isEmpty()) {
            return out.append("\nMeets every standard this review checks.\n").toString();
        }
        for (Finding f : findings) {
            out.append("\n**").append(f.severity()).append(' ').append(f.standard()).append(": ")
                    .append(f.title()).append("**\n`").append(f.resource()).append("`\n")
                    .append("Why we care: ").append(f.postMortem()).append('\n')
                    .append("What to do: ").append(f.fix()).append('\n');
        }
        return out.toString();
    }
}
