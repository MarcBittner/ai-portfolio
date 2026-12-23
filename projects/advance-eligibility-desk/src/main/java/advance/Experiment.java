package advance;

import java.util.ArrayList;
import java.util.List;
import java.util.zip.CRC32;

/** Compares a candidate rule with the live one, both on every member (replay) and as a 50/50 split. */
public final class Experiment {
    public record Outcome(String memberId, boolean paidLate, Policy.Decision live, Policy.Decision candidate) {}

    public record Totals(int members, int approved, int late, long advancedCents, long lateCents) {
        public double approvalRate() { return members == 0 ? 0 : (double) approved / members; }
        public double lateRate() { return approved == 0 ? 0 : (double) late / approved; }
    }

    /** 95% interval for candidate minus live, as fractions. */
    public record Difference(double value, double low, double high) {
        public boolean clear() { return low > 0 || high < 0; }
    }

    public record Report(Totals replayLive, Totals replayCandidate, List<String> newlyApproved,
                         List<String> newlyDeclined, Totals armLive, Totals armCandidate,
                         Difference approval, Difference late, String verdict) {}

    static boolean inCandidateArm(String memberId) {
        CRC32 crc = new CRC32();
        crc.update(("split-1:" + memberId).getBytes());
        return (crc.getValue() & 1) == 1;
    }

    public static Report run(List<Outcome> outcomes) {
        List<Outcome> a = outcomes.stream().filter(o -> !inCandidateArm(o.memberId())).toList();
        List<Outcome> b = outcomes.stream().filter(o -> inCandidateArm(o.memberId())).toList();
        Totals armLive = totals(a, false), armCandidate = totals(b, true);
        Difference approval = difference(armLive.approvalRate(), armLive.members(),
                armCandidate.approvalRate(), armCandidate.members());
        Difference late = difference(armLive.lateRate(), armLive.approved(),
                armCandidate.lateRate(), armCandidate.approved());
        List<String> gained = new ArrayList<>(), lost = new ArrayList<>();
        for (Outcome o : outcomes) {
            if (o.candidate().approved() && !o.live().approved()) gained.add(o.memberId());
            if (!o.candidate().approved() && o.live().approved()) lost.add(o.memberId());
        }
        return new Report(totals(outcomes, false), totals(outcomes, true), gained, lost,
                armLive, armCandidate, approval, late, verdict(approval, late));
    }

    static String verdict(Difference approval, Difference late) {
        if (late.low() > 0) return "Do not ship: late repayment rose by more than chance explains.";
        if (approval.low() > 0 && late.high() < 0.05) return "Safe to ship: more members approved and lateness stayed within 5 points.";
        if (approval.low() > 0) return "Keep testing: approvals rose, but the split cannot yet rule out a 5 point rise in lateness.";
        if (approval.high() < 0) return "This rule approves fewer members. Ship only if lower lateness is the goal.";
        return "No clear difference yet.";
    }

    static Difference difference(double p1, int n1, double p2, int n2) {
        double d = p2 - p1;
        double se = n1 == 0 || n2 == 0 ? 1 : Math.sqrt(p1 * (1 - p1) / n1 + p2 * (1 - p2) / n2);
        return new Difference(d, d - 1.96 * se, d + 1.96 * se);
    }

    private static Totals totals(List<Outcome> rows, boolean candidate) {
        int approved = 0, late = 0;
        long advanced = 0, lateCents = 0;
        for (Outcome o : rows) {
            Policy.Decision d = candidate ? o.candidate() : o.live();
            if (!d.approved()) continue;
            approved++;
            advanced += d.amountCents();
            if (o.paidLate()) {
                late++;
                lateCents += d.amountCents();
            }
        }
        return new Totals(rows.size(), approved, late, advanced, lateCents);
    }

    private Experiment() {}
}
