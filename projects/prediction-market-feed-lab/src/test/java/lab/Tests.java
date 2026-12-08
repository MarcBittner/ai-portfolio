package lab;

import java.util.*;

import lab.Model.*;

/** Dependency-free test runner: exits non-zero on the first failure so `docker build` fails. */
public final class Tests {
    static int passed;

    static void check(boolean c, String name) {
        if (!c) { System.err.println("FAIL " + name); System.exit(1); }
        passed++;
    }

    static Normalizer.Result n(String line) { return Normalizer.normalize(line, 0, new HashMap<>()); }

    public static void main(String[] a) {
        Book k = n("{\"v\":\"kx\",\"mkt\":\"M\",\"bid\":54,\"ask\":57,\"sz\":100,\"ts\":1,\"seq\":1}").book();
        check(k.bidBp() == 5400 && k.askBp() == 5700, "kx cents to bp");
        Book p = n("{\"v\":\"pm\",\"market\":\"M\",\"yes\":{\"bid\":\"0.5500\",\"ask\":\"0.5800\",\"qty\":80},\"time\":\"2026-01-01T00:00:00Z\",\"n\":1}").book();
        check(p.bidBp() == 5500 && p.askBp() == 5800 && p.ts() == 1767225600000L, "pm decimal strings and ISO time");
        Book b = n("{\"v\":\"bk\",\"event\":\"LAL @ BOS\",\"home\":-110,\"away\":-110,\"t\":5,\"id\":1}").book();
        check(b.midBp() == 5000 && !b.tradable(), "bk devig even odds, not tradable");
        Book b2 = n("{\"v\":\"bk\",\"event\":\"LAL @ BOS\",\"home\":-200,\"away\":170,\"t\":5,\"id\":1}").book();
        check(b2.midBp() > 6000 && b2.midBp() < 6500, "bk devig favourite");

        check("CROSSED".equals(n("{\"v\":\"kx\",\"mkt\":\"M\",\"bid\":60,\"ask\":57,\"sz\":1,\"ts\":1,\"seq\":1}").reject().kind()), "crossed");
        check("UNIT_MISMATCH".equals(n("{\"v\":\"kx\",\"mkt\":\"M\",\"bid\":0.54,\"ask\":0.57,\"sz\":1,\"ts\":1,\"seq\":1}").reject().kind()), "unit mismatch");
        check("PRICE_RANGE".equals(n("{\"v\":\"kx\",\"mkt\":\"M\",\"bid\":54,\"ask\":104,\"sz\":1,\"ts\":1,\"seq\":1}").reject().kind()), "range");
        check("MALFORMED".equals(n("{not json").reject().kind()), "malformed json");
        check("MALFORMED".equals(n("{\"v\":\"zz\"}").reject().kind()), "unknown venue");
        check("UNKNOWN_MARKET".equals(n("{\"v\":\"bk\",\"event\":\"X @ Y\",\"home\":-110,\"away\":-110,\"t\":5,\"id\":1}").reject().kind()), "unknown market");
        Map<String, Long> seq = new HashMap<>();
        String line = "{\"v\":\"kx\",\"mkt\":\"M\",\"bid\":54,\"ask\":57,\"sz\":1,\"ts\":1,\"seq\":5}";
        check(Normalizer.normalize(line, 0, seq).book() != null, "first seq ok");
        check("DUP_SEQ".equals(Normalizer.normalize(line, 1, seq).reject().kind()), "dup seq");

        FeedGen.Feed f1 = FeedGen.generate(7, 240), f2 = FeedGen.generate(7, 240);
        check(f1.lines().equals(f2.lines()), "feed deterministic per seed");
        check(!f1.lines().equals(FeedGen.generate(8, 240).lines()), "different seed differs");
        for (long seed : new long[]{7, 8, 21, 99}) {
            FeedGen.Feed f = FeedGen.generate(seed, 240);
            Monitor.Run run = Monitor.run(f.lines());
            for (Eval.Row r : Eval.detector(f.labels(), run.alerts()))
                check(r.labelled() == 0 || r.recall() == 1.0, "recall " + r.kind() + " seed " + seed);
            for (Eval.Row r : Eval.detector(f.labels(), run.alerts()))
                check(r.precision() == 1.0, "precision " + r.kind() + " seed " + seed);
            Backtest.Result naive = Backtest.run(run.books(), run.suspect(), true, false);
            Backtest.Result fast = Backtest.run(run.books(), run.suspect(), false, true);
            check(naive.trades().equals(fast.trades()) && naive.totalBp() == fast.totalBp(), "naive == indexed+parallel seed " + seed);
            Backtest.Result un = Backtest.run(run.books(), Set.of(), false, false);
            check(un.totalBp() > fast.totalBp(), "ghost quote inflates unguarded pnl seed " + seed);
            check(fast.trades().stream().allMatch(t -> t.grossBp() - Backtest.FEE_BP >= Backtest.MIN_NET_BP), "every trade clears fees");
            for (String m : FeedGen.MARKETS)
                check(fast.trades().stream().filter(t -> t.market().equals(m)).mapToInt(Backtest.Trade::size).sum() <= Backtest.POSITION_LIMIT, "position limit " + m);
        }

        check(Triage.policy("GHOST_QUOTE").equals("HALT_MARKET"), "policy ghost");
        check(Triage.policy("CROSSED").equals("DROP_AND_LOG"), "policy crossed");
        check(Triage.parseReply("HALT_MARKET|both venues dark") != null, "parse ok");
        check(Triage.parseReply("Sure! I would halt") == null, "parse rejects prose");
        check(Triage.parseReply("HALT_MARKET")[0].equals("HALT_MARKET") && Triage.parseReply("HALT_MARKET")[1].isEmpty(), "bare action accepted");
        check(Triage.parseReply("DROP_AND_LOG or HALT_MARKET") == null, "two actions is ambiguous");
        check(Triage.parseReply("RESUBSCRIBE_FEED: pm went quiet")[1].equals("pm went quiet"), "colon separator");
        check(Triage.parseReply("NUKE_EVERYTHING|x") == null, "parse rejects unknown action");
        check(Triage.parseReply("halt market | reason").length == 2, "parse normalises case and space");
        check(Triage.combine("HALT_MARKET", "DROP_AND_LOG").equals("HALT_MARKET"), "model cannot downgrade");
        check(Triage.combine("DROP_AND_LOG", "HALT_MARKET").equals("HALT_MARKET"), "model can escalate");
        Triage.Llm bad = (s, u, m) -> new Triage.Llm.Reply("I think we should do something", "fallback", "small model");
        check(Triage.triage("GHOST_QUOTE", "M", "kx", "d", bad).finalAction().equals("HALT_MARKET"), "unusable reply keeps policy");
        Triage.Llm boom = (s, u, m) -> { throw new RuntimeException("down"); };
        check(Triage.triage("STALE_FEED", "M", "pm", "d", boom).finalAction().equals("RESUBSCRIBE_FEED"), "gateway error keeps policy");
        Triage.Llm esc = (s, u, m) -> new Triage.Llm.Reply("HALT_MARKET|both dark", "free", "free model");
        check(Triage.triage("STALE_FEED", "M", "pm", "d", esc).finalAction().equals("HALT_MARKET"), "model escalation accepted");

        Eval.PolicyScore ps = Eval.policyScore();
        check(ps.contextCorrect() < ps.contextTotal() && ps.correct() >= 6, "policy table fails some context cases by design");
        check(Json.obj("{\"a\":[1,2,{\"b\":null}],\"c\":\"x\\ny\"}").get("c").equals("x\ny"), "json roundtrip");
        System.out.println("OK " + passed + " checks");
    }
}
