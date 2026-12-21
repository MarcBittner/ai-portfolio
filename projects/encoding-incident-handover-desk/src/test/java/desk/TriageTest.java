package desk;

import java.util.List;

public final class TriageTest {
    static int failed;

    static void check(boolean ok, String name) {
        if (!ok) {
            failed++;
            System.err.println("FAIL " + name);
        }
    }

    static Triage.Decision d(String id) {
        List<Incident> all = Samples.SHIFT;
        return Triage.decide(all.stream().filter(i -> i.id().equals(id)).findFirst().orElseThrow(), all);
    }

    public static void main(String[] args) {
        check(d("INC-2043").action().equals("RESOLVE"), "customer bucket policy is resolved on the US side");
        check(d("INC-2041").action().equals("ESCALATE") && d("INC-2041").severity().equals("P1"), "encoder crash with viewers hit is a P1 escalation");
        check(d("INC-2042").pattern() && d("INC-2042").action().equals("ESCALATE"), "same pixel-format failure on two accounts is a product defect");
        check(d("INC-2044").action().equals("RESOLVE") && !d("INC-2044").pattern(), "truncated upload is a one-off customer fix");
        check(d("INC-2045").action().equals("RESOLVE") && d("INC-2045").severity().equals("P1"), "short live timestamp issue is fixed on this side but stays P1");
        check(d("INC-2046").action().equals("RESOLVE"), "queue stall at the concurrency limit is a plan question");
        check(d("INC-2049").action().equals("WATCH"), "unknown cause on a growth account gathers evidence first");

        Incident unknownEnt = new Incident("X", "A", "enterprise", "vod", "H.264", "NEW_CODE", "", 5, false, "open");
        check(Triage.decide(unknownEnt, List.of(unknownEnt)).action().equals("ESCALATE"), "unknown cause on enterprise escalates");
        Incident longLive = new Incident("Y", "A", "growth", "live", "H.264", "LIVE_TS_DISCONTINUITY", "", 45, true, "open");
        check(Triage.decide(longLive, List.of(longLive)).action().equals("ESCALATE"), "customer-side cause with 45 minutes of viewer impact escalates");

        String note = Report.handover(Samples.SHIFT);
        check(note.contains("INC-2041") && note.contains("Closed this shift (1)"), "handover lists escalations and closed work");
        List<Report.Learning> l = Report.learnings(Samples.SHIFT);
        check(l.get(0).code().equals("AV1_PIXFMT_UNSUPPORTED") && l.get(0).accounts() == 2 && l.get(0).incidents() == 3, "most costly repeat cause tops the sprint list");
        check(Json.of(Map1()).equals("{\"a\":\"x\\\"y\"}"), "json escapes quotes");

        if (failed > 0) System.exit(1);
        System.out.println("all checks passed");
    }

    static java.util.Map<String, String> Map1() {
        return java.util.Map.of("a", "x\"y");
    }
}
