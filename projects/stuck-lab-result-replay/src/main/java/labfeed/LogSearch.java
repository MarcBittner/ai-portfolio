package labfeed;

import java.util.Arrays;
import java.util.List;
import java.util.Map;

/** The subset of a log tool's search the page uses: every field=value term must match. */
final class LogSearch {
    static List<Map<String, Object>> run(String query, List<Map<String, Object>> lines) {
        List<String[]> terms = Arrays.stream(query.trim().split("\\s+")).map(t -> t.split("=", 2)).toList();
        return lines.stream()
                .filter(l -> terms.stream().allMatch(t -> l.containsKey(t[0]) && String.valueOf(l.get(t[0])).equals(t[1])))
                .toList();
    }
}
