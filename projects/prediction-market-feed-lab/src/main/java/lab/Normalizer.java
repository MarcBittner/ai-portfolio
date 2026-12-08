package lab;

import java.time.Instant;
import java.util.Map;

import lab.Model.Book;
import lab.Model.Reject;

/** Three venue wire formats in, one canonical Book out; anything unsafe is rejected with a class. */
public final class Normalizer {
    private Normalizer() {}

    public record Result(Book book, Reject reject) {}

    static final Map<String, String> SPORTSBOOK_ALIASES = Map.of(
            "LAL @ BOS", "NBA-LAL-BOS",
            "KC @ BUF", "NFL-KC-BUF",
            "NYY @ HOU", "MLB-NYY-HOU");

    public static Result normalize(String line, int raw, Map<String, Long> lastSeq) {
        Map<String, Object> m;
        try {
            m = Json.obj(line);
        } catch (RuntimeException e) {
            return rej(raw, "MALFORMED", "?", "?", e.getMessage());
        }
        String v = String.valueOf(m.get("v"));
        try {
            return switch (v) {
                case "kx" -> kx(m, raw, lastSeq);
                case "pm" -> pm(m, raw, lastSeq);
                case "bk" -> bk(m, raw, lastSeq);
                default -> rej(raw, "MALFORMED", v, "?", "unknown venue");
            };
        } catch (RuntimeException e) {
            return rej(raw, "MALFORMED", v, String.valueOf(m.get("mkt")), String.valueOf(e.getMessage()));
        }
    }

    private static Result kx(Map<String, Object> m, int raw, Map<String, Long> lastSeq) {
        String mkt = (String) m.get("mkt");
        double bid = num(m, "bid"), ask = num(m, "ask");
        if (bid != Math.rint(bid) || ask != Math.rint(ask))
            return rej(raw, "UNIT_MISMATCH", "kx", mkt, "kx quotes whole cents; got " + bid + "/" + ask + " (looks like dollars)");
        if (bid < 0 || ask > 100 || bid > 100 || ask < 0)
            return rej(raw, "PRICE_RANGE", "kx", mkt, "price outside 0..100 cents: " + bid + "/" + ask);
        if (bid > ask) return rej(raw, "CROSSED", "kx", mkt, "bid " + (int) bid + " above ask " + (int) ask);
        long seq = (long) num(m, "seq");
        Reject dup = dupCheck(lastSeq, "kx", mkt, seq, raw);
        if (dup != null) return new Result(null, dup);
        return ok(new Book("kx", mkt, (int) bid * 100, (int) ask * 100, (int) num(m, "sz"), (long) num(m, "ts"), seq, raw));
    }

    private static Result pm(Map<String, Object> m, int raw, Map<String, Long> lastSeq) {
        String mkt = (String) m.get("market");
        @SuppressWarnings("unchecked")
        Map<String, Object> yes = (Map<String, Object>) m.get("yes");
        int bid = (int) Math.round(Double.parseDouble((String) yes.get("bid")) * 10000);
        int ask = (int) Math.round(Double.parseDouble((String) yes.get("ask")) * 10000);
        if (bid < 0 || ask > 10000 || bid > 10000 || ask < 0)
            return rej(raw, "PRICE_RANGE", "pm", mkt, "price outside 0..1: " + bid + "/" + ask + " bp");
        if (bid > ask) return rej(raw, "CROSSED", "pm", mkt, "bid " + bid + " bp above ask " + ask + " bp");
        long seq = (long) num(m, "n");
        Reject dup = dupCheck(lastSeq, "pm", mkt, seq, raw);
        if (dup != null) return new Result(null, dup);
        long ts = Instant.parse((String) m.get("time")).toEpochMilli();
        return ok(new Book("pm", mkt, bid, ask, (int) num(yes, "qty"), ts, seq, raw));
    }

    private static Result bk(Map<String, Object> m, int raw, Map<String, Long> lastSeq) {
        String ev = (String) m.get("event");
        String mkt = SPORTSBOOK_ALIASES.get(ev);
        if (mkt == null) return rej(raw, "UNKNOWN_MARKET", "bk", ev, "no market mapping for event");
        double home = implied(num(m, "home")), away = implied(num(m, "away"));
        int fair = (int) Math.round(10000 * home / (home + away));
        long seq = (long) num(m, "id");
        Reject dup = dupCheck(lastSeq, "bk", mkt, seq, raw);
        if (dup != null) return new Result(null, dup);
        return ok(new Book("bk", mkt, fair, fair, 0, (long) num(m, "t"), seq, raw));
    }

    static double implied(double american) {
        return american < 0 ? -american / (-american + 100) : 100 / (american + 100);
    }

    private static Reject dupCheck(Map<String, Long> lastSeq, String venue, String mkt, long seq, int raw) {
        String key = venue + "|" + mkt;
        Long last = lastSeq.get(key);
        if (last != null && seq <= last)
            return new Reject(raw, "DUP_SEQ", venue, mkt, "seq " + seq + " not above last " + last);
        lastSeq.put(key, seq);
        return null;
    }

    private static double num(Map<String, Object> m, String k) {
        Object o = m.get(k);
        if (!(o instanceof Double d)) throw new IllegalArgumentException("missing numeric field " + k);
        return d;
    }

    private static Result ok(Book b) { return new Result(b, null); }

    private static Result rej(int raw, String kind, String venue, String mkt, String detail) {
        return new Result(null, new Reject(raw, kind, venue, mkt, detail));
    }
}
