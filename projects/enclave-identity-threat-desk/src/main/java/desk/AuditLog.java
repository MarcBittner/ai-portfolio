package desk;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.ArrayList;
import java.util.HexFormat;
import java.util.List;

/** Each entry hashes the one before it, so an edited or deleted line is detectable offline. */
public final class AuditLog {
    public record Entry(int number, String clock, String text, String hash) {
    }

    private final List<Entry> entries = new ArrayList<>();

    public void add(String clock, String text) {
        var previous = entries.isEmpty() ? "" : entries.getLast().hash();
        int number = entries.size() + 1;
        entries.add(new Entry(number, clock, text, hash(previous, number, clock, text)));
    }

    public List<Entry> entries() {
        return List.copyOf(entries);
    }

    /** Returns the number of the first entry that does not match its hash, or 0 when the chain holds. */
    public static int firstBroken(List<Entry> chain) {
        var previous = "";
        int expected = 1;
        for (var e : chain) {
            if (e.number() != expected || !hash(previous, e.number(), e.clock(), e.text()).equals(e.hash())) {
                return expected;
            }
            previous = e.hash();
            expected++;
        }
        return 0;
    }

    private static String hash(String previous, int number, String clock, String text) {
        try {
            var digest = MessageDigest.getInstance("SHA-256")
                    .digest((previous + "\n" + number + "\n" + clock + "\n" + text).getBytes(StandardCharsets.UTF_8));
            return HexFormat.of().formatHex(digest);
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }
}
