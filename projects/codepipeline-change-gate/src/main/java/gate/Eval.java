package gate;

import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.io.InputStream;
import java.io.UncheckedIOException;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/** Scores the request reader against labelled requests, one row per field. */
public final class Eval {
    private Eval() {}

    public record Case(String text, Map<String, String> expect) {}

    public record Row(String field, int right, int total) {}

    public record Report(int cases, List<Row> rows, List<String> misses, boolean pass) {}

    public static Report run() {
        List<Case> cases;
        try (InputStream in = Eval.class.getResourceAsStream("/eval-cases.json")) {
            cases = new ObjectMapper().readValue(in, new TypeReference<List<Case>>() {});
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
        Map<String, int[]> tally = new LinkedHashMap<>();
        List<String> misses = new ArrayList<>();
        for (Case c : cases) {
            Spec s = Spec.parse(c.text());
            Map<String, String> got = Map.of("service", s.service(), "environment", s.environment(),
                    "branch", s.branch(), "strategy", s.strategy(), "coverage", String.valueOf(s.coverageMin()),
                    "approval", s.changeApproval() ? "yes" : "no", "sonar", s.sonar() ? "yes" : "no",
                    "checkmarx", s.checkmarx() ? "yes" : "no");
            c.expect().forEach((field, want) -> {
                int[] t = tally.computeIfAbsent(field, k -> new int[2]);
                t[1]++;
                if (want.equals(got.get(field))) {
                    t[0]++;
                } else {
                    misses.add(field + ": wanted " + want + ", read " + got.get(field) + " from \"" + c.text() + "\"");
                }
            });
        }
        List<Row> rows = tally.entrySet().stream().map(e -> new Row(e.getKey(), e.getValue()[0], e.getValue()[1])).toList();
        // the gate: safety fields may not miss at all, the rest may miss one
        boolean pass = rows.stream().allMatch(r -> r.total() - r.right()
                <= (List.of("environment", "approval", "sonar", "checkmarx", "strategy").contains(r.field()) ? 0 : 1));
        return new Report(cases.size(), rows, misses, pass);
    }
}
