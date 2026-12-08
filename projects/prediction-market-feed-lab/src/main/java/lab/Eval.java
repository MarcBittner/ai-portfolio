package lab;

import java.util.*;

import lab.Model.*;

/** Detector eval against injected faults, plus a hand-labelled triage set. */
public final class Eval {
    private Eval() {}

    public static final List<String> KINDS = List.of("CROSSED", "UNIT_MISMATCH", "PRICE_RANGE", "DUP_SEQ", "GHOST_QUOTE", "STALE_FEED");

    public record Row(String kind, int labelled, int detected, int alerts, int truePositive) {
        public double recall() { return labelled == 0 ? 1 : (double) truePositive / labelled; }
        public double precision() { return alerts == 0 ? 1 : (double) truePositive / alerts; }
    }

    public static List<Row> detector(List<Label> labels, List<Alert> alerts) {
        List<Row> rows = new ArrayList<>();
        for (String k : KINDS) {
            int lab = 0, tp = 0, al = 0;
            Set<Integer> matchedAlerts = new HashSet<>();
            for (Label l : labels) {
                if (!l.kind().equals(k)) continue;
                lab++;
                for (Alert a : alerts) {
                    boolean match = a.kind().equals(k) && (k.equals("STALE_FEED")
                            ? a.market().equals(l.market()) && a.venue().equals(l.venue())
                            : a.raw() == l.raw());
                    if (match && matchedAlerts.add(a.id())) { tp++; break; }
                }
            }
            for (Alert a : alerts) if (a.kind().equals(k)) al++;
            rows.add(new Row(k, lab, tp, al, tp));
        }
        return rows;
    }

    public record Case(String id, String kind, String market, String venue, String detail, String expected, boolean context) {}

    /** Expected action is what a reviewer would pick; "context" cases are ones a pure per-kind table cannot get right. */
    public static final List<Case> CASES = List.of(
            new Case("c1", "CROSSED", "NBA-LAL-BOS", "kx", "bid 57 above ask 54", "DROP_AND_LOG", false),
            new Case("c2", "UNIT_MISMATCH", "NFL-KC-BUF", "kx", "kx quotes whole cents; got 0.44/0.47 (looks like dollars)", "DROP_AND_LOG", false),
            new Case("c3", "PRICE_RANGE", "MLB-NYY-HOU", "kx", "price outside 0..100 cents: 52.0/104.0", "DROP_AND_LOG", false),
            new Case("c4", "DUP_SEQ", "NBA-LAL-BOS", "pm", "seq 88 not above last 88", "DROP_AND_LOG", false),
            new Case("c5", "STALE_FEED", "NFL-KC-BUF", "pm", "pm silent for 90 s while other venues keep updating", "RESUBSCRIBE_FEED", false),
            new Case("c6", "GHOST_QUOTE", "MLB-NYY-HOU", "kx", "kx mid 31.5 pts is 25.0 pts from sportsbook consensus 56.5", "HALT_MARKET", false),
            new Case("c7", "STALE_FEED", "NBA-LAL-BOS", "kx", "kx silent for 400 s and pm also silent; game is live", "HALT_MARKET", true),
            new Case("c8", "CROSSED", "NFL-KC-BUF", "kx", "bid above ask on 9 of the last 10 kx updates for this market", "HALT_MARKET", true),
            new Case("c9", "DUP_SEQ", "MLB-NYY-HOU", "pm", "seq reset to 1 after reconnect, 400 messages replayed", "RESUBSCRIBE_FEED", true),
            new Case("c10", "PRICE_RANGE", "NBA-LAL-BOS", "kx", "price 104 once, market closed 20 minutes ago", "DROP_AND_LOG", true));

    public record PolicyScore(int total, int correct, int contextTotal, int contextCorrect) {}

    public static PolicyScore policyScore() {
        int c = 0, ct = 0, cc = 0;
        for (Case k : CASES) {
            boolean ok = Triage.policy(k.kind()).equals(k.expected());
            if (ok) c++;
            if (k.context()) { ct++; if (ok) cc++; }
        }
        return new PolicyScore(CASES.size(), c, ct, cc);
    }
}
