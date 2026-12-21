package intake;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.HexFormat;
import java.util.List;
import java.util.Map;
import org.springframework.stereotype.Component;

/** Hash-chained, append-only record of who did what to an order. Entries carry tokens, never PHI. */
@Component
public class Audit {
    public record Entry(int n, String actor, String action, String subject, String prev, String hash) {}

    private final List<Entry> chain = new ArrayList<>();
    private final List<String> log = new ArrayList<>();

    public synchronized Entry append(String actor, String action, String subject) {
        String prev = chain.isEmpty() ? "genesis" : chain.get(chain.size() - 1).hash();
        int n = chain.size() + 1;
        Entry e = new Entry(n, actor, action, subject, prev, digest(prev + "|" + n + "|" + actor + "|" + action + "|" + subject));
        chain.add(e);
        info("audit #" + n + " " + actor + " " + action + " " + subject);
        return e;
    }

    public synchronized List<Entry> entries() {
        return List.copyOf(chain);
    }

    public synchronized Map<String, Object> verify() {
        String prev = "genesis";
        for (Entry e : chain) {
            String want = digest(prev + "|" + e.n() + "|" + e.actor() + "|" + e.action() + "|" + e.subject());
            if (!e.prev().equals(prev) || !e.hash().equals(want)) return Map.of("ok", false, "brokenAt", e.n());
            prev = e.hash();
        }
        return Map.of("ok", true, "entries", chain.size());
    }

    /** Every application log line goes through here, so PHI is masked before it is stored. */
    public synchronized void info(String line) {
        log.add(Phi.mask(line));
        if (log.size() > 200) log.remove(0);
    }

    public synchronized List<String> logTail() {
        return List.copyOf(log);
    }

    static String digest(String s) {
        try {
            byte[] d = MessageDigest.getInstance("SHA-256").digest(s.getBytes(StandardCharsets.UTF_8));
            return HexFormat.of().formatHex(d).substring(0, 16);
        } catch (Exception e) {
            throw new IllegalStateException(e);
        }
    }
}
