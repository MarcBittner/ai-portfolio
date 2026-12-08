package lab;

import java.util.*;

import lab.Model.*;

/** Event-time monitor over the normalized stream: rejects, stale feeds, ghost quotes. */
public final class Monitor {
    private Monitor() {}

    public static final long STALE_MS = 30_000;
    public static final int GHOST_BP = 1500;

    public record Run(int rawCount, List<Book> books, List<Alert> alerts, Set<Integer> suspect, Map<String, Integer> rejectsByKind) {}

    public static Run run(List<String> lines) {
        Map<String, Long> lastSeq = new HashMap<>();
        List<Book> books = new ArrayList<>();
        List<Alert> alerts = new ArrayList<>();
        Set<Integer> suspect = new HashSet<>();
        Map<String, Integer> rejects = new TreeMap<>();
        Map<String, Long> lastTs = new HashMap<>();
        Set<String> flagged = new HashSet<>();
        Map<String, Integer> bkFair = new HashMap<>();
        int id = 0;
        for (int i = 0; i < lines.size(); i++) {
            Normalizer.Result r = Normalizer.normalize(lines.get(i), i, lastSeq);
            if (r.reject() != null) {
                Reject x = r.reject();
                rejects.merge(x.kind(), 1, Integer::sum);
                alerts.add(new Alert(id++, x.kind(), x.market(), x.venue(), tsOf(lines.get(i)), i, x.detail()));
                suspect.add(i);
                continue;
            }
            Book b = r.book();
            books.add(b);
            String key = b.market() + "|" + b.venue();
            lastTs.put(key, b.ts());
            flagged.remove(key);
            if (b.venue().equals("bk")) bkFair.put(b.market(), b.midBp());
            else {
                Integer fair = bkFair.get(b.market());
                if (fair != null && Math.abs(b.midBp() - fair) > GHOST_BP) {
                    alerts.add(new Alert(id++, "GHOST_QUOTE", b.market(), b.venue(), b.ts(), i,
                            b.venue() + " mid " + b.midBp() / 100.0 + " pts is " + Math.abs(b.midBp() - fair) / 100.0
                                    + " pts from sportsbook consensus " + fair / 100.0));
                    suspect.add(i);
                }
            }
            for (String v : new String[]{"kx", "pm"}) {
                String k = b.market() + "|" + v;
                Long last = lastTs.get(k);
                if (last != null && !flagged.contains(k) && b.ts() - last > STALE_MS) {
                    flagged.add(k);
                    alerts.add(new Alert(id++, "STALE_FEED", b.market(), v, b.ts(), i,
                            v + " silent for " + (b.ts() - last) / 1000 + " s while other venues keep updating"));
                }
            }
        }
        return new Run(lines.size(), books, alerts, suspect, rejects);
    }

    private static long tsOf(String line) {
        try {
            Map<String, Object> m = Json.obj(line);
            Object t = m.containsKey("ts") ? m.get("ts") : m.get("t");
            if (t instanceof Double d) return d.longValue();
            if (m.get("time") instanceof String s) return java.time.Instant.parse(s).toEpochMilli();
        } catch (RuntimeException ignored) {
            // falls through
        }
        return 0;
    }
}
