package lab;

import java.time.Instant;
import java.util.*;

import lab.Model.Label;

/** Seeded synthetic feeds for three fictional markets with known, injected faults. */
public final class FeedGen {
    private FeedGen() {}

    public static final long T0 = 1_760_000_000_000L;
    public static final long STEP_MS = 2500;
    public static final String[] MARKETS = {"NBA-LAL-BOS", "NFL-KC-BUF", "MLB-NYY-HOU"};
    static final String[] EVENTS = {"LAL @ BOS", "KC @ BUF", "NYY @ HOU"};

    public record Feed(List<String> lines, List<Label> labels) {}

    private record Ev(long ts, int order, String line, String kind, String market, String venue) {}

    public static Feed generate(long seed, int ticks) {
        Random rnd = new Random(seed);
        List<Ev> evs = new ArrayList<>();
        int order = 0;
        for (int mi = 0; mi < MARKETS.length; mi++) {
            String mkt = MARKETS[mi];
            double p = 0.42 + 0.06 * mi;
            double[] hist = new double[ticks + 1];
            long kxSeq = 0, pmSeq = 0, bkSeq = 0;
            Map<Integer, String> inject = new HashMap<>();
            inject.put((int) (ticks * 0.20), "CROSSED");
            inject.put((int) (ticks * 0.33), "UNIT_MISMATCH");
            inject.put((int) (ticks * 0.50), "PRICE_RANGE");
            inject.put((int) (ticks * 0.66), "DUP_SEQ");
            inject.put((int) (ticks * 0.82), "GHOST_QUOTE");
            int staleFrom = mi == 1 ? (int) (ticks * 0.40) : -1;
            int staleTo = mi == 1 ? staleFrom + Math.max(14, ticks / 8) : -1;
            for (int t = 0; t < ticks; t++) {
                p += (rnd.nextDouble() - 0.5) * 0.01;
                if (rnd.nextInt(40) == 0) p += (rnd.nextBoolean() ? 1 : -1) * 0.05;
                p = Math.max(0.30, Math.min(0.70, p));
                hist[t] = p;
                long ts = T0 + t * STEP_MS + mi * 300L;
                String inj = inject.get(t);
                double kxMid = p + (rnd.nextDouble() - 0.5) * 0.01;
                int kxBid = (int) Math.round((kxMid - 0.015) * 100), kxAsk = kxBid + 3;
                String kxLine = kx(mkt, kxBid, kxAsk, ++kxSeq, ts);
                String kind = null;
                if ("CROSSED".equals(inj)) { kxLine = kx(mkt, kxAsk + 2, kxBid, kxSeq, ts); kind = inj; }
                else if ("UNIT_MISMATCH".equals(inj)) { kxLine = kxRaw(mkt, kxBid / 100.0, kxAsk / 100.0, kxSeq, ts); kind = inj; }
                else if ("PRICE_RANGE".equals(inj)) { kxLine = kx(mkt, kxBid, 104, kxSeq, ts); kind = inj; }
                else if ("GHOST_QUOTE".equals(inj)) {
                    int g = Math.max(5, kxBid - 25);
                    kxLine = kx(mkt, g, g + 3, kxSeq, ts);
                    kind = inj;
                }
                evs.add(new Ev(ts, order++, kxLine, kind, mkt, "kx"));

                double lagged = hist[Math.max(0, t - 2)];
                boolean pmSilent = t >= staleFrom && t < staleTo;
                if (!pmSilent) {
                    double pmMid = lagged + (rnd.nextDouble() - 0.5) * 0.01;
                    int pb = (int) Math.round((pmMid - 0.015) * 10000), pa = pb + 300;
                    String pmLine = pm(mkt, pb, pa, ++pmSeq, ts + 40);
                    evs.add(new Ev(ts + 40, order++, pmLine, null, mkt, "pm"));
                    if ("DUP_SEQ".equals(inj))
                        evs.add(new Ev(ts + 90, order++, pm(mkt, pb + 10, pa + 10, pmSeq, ts + 90), "DUP_SEQ", mkt, "pm"));
                }
                if (t % 4 == 0) {
                    double h = Math.min(0.97, (p + (rnd.nextDouble() - 0.5) * 0.01) * 1.045);
                    double a = Math.min(0.97, (1 - p) * 1.045);
                    evs.add(new Ev(ts + 10, order++, bk(EVENTS[mi], american(h), american(a), ++bkSeq, ts + 10), null, mkt, "bk"));
                }
            }
        }
        evs.sort(Comparator.comparingLong(Ev::ts).thenComparingInt(Ev::order));
        List<String> lines = new ArrayList<>();
        List<Label> labels = new ArrayList<>();
        for (int i = 0; i < evs.size(); i++) {
            Ev e = evs.get(i);
            lines.add(e.line);
            if (e.kind != null) labels.add(new Label(i, e.kind, e.market, e.venue));
        }
        labels.add(new Label(-1, "STALE_FEED", MARKETS[1], "pm"));
        return new Feed(lines, labels);
    }

    static int american(double p) {
        return (int) Math.round(p >= 0.5 ? -(p / (1 - p)) * 100 : (1 - p) / p * 100);
    }

    static String kx(String mkt, int bid, int ask, long seq, long ts) {
        return kxRaw(mkt, bid, ask, seq, ts);
    }

    static String kxRaw(String mkt, double bid, double ask, long seq, long ts) {
        return Json.write(Json.m("v", "kx", "mkt", mkt, "bid", bid, "ask", ask, "sz", 100 + (seq % 5) * 20, "ts", ts, "seq", seq));
    }

    static String pm(String mkt, int bidBp, int askBp, long seq, long ts) {
        return Json.write(Json.m("v", "pm", "market", mkt,
                "yes", Json.m("bid", String.format("%.4f", bidBp / 10000.0), "ask", String.format("%.4f", askBp / 10000.0), "qty", 80 + (seq % 4) * 25),
                "time", Instant.ofEpochMilli(ts).toString(), "n", seq));
    }

    static String bk(String event, int home, int away, long id, long ts) {
        return Json.write(Json.m("v", "bk", "event", event, "home", home, "away", away, "t", ts, "id", id));
    }
}
