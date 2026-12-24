package switchdesk;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

/** Tries every single rule change on every record and counts what it repairs and what it breaks. Nothing is written. */
final class Advisor {
    /** @param fixes differences of the cause it is listed under that disappear
     *  @param breaks differences of any kind that appear
     *  @param allFixes differences of any kind that disappear */
    public record Option(String rule, String value, String label, int fixes, int of, int breaks, int allFixes, Rules rules) {}

    private record Spot(String id, String field) {}

    private final Series series;
    private final List<OldRow> rows;
    private final Map<String, Decision> decisions;
    private final int thisYear;
    private final Hash.Memo hash = new Hash.Memo();

    Advisor(Series series, List<OldRow> rows, Map<String, Decision> decisions, int thisYear) {
        this.series = series;
        this.rows = rows;
        this.decisions = decisions;
        this.thisYear = thisYear;
    }

    private Map<Spot, Cause> rehearse(Rules rules) {
        var found = new HashMap<Spot, Cause>();
        for (var row : rows) {
            var decision = decisions.get(row.id());
            for (var d : RecordCheck.differences(row, Loader.load(row, series, rules, decision), series, decision, thisYear, hash)) {
                found.put(new Spot(d.id(), d.cause().field), d.cause());
            }
        }
        return found;
    }

    Map<Cause, List<Option>> options(Rules current) {
        var before = rehearse(current);
        var byCause = new EnumMap<Cause, Set<Spot>>(Cause.class);
        before.forEach((spot, cause) -> byCause.computeIfAbsent(cause, c -> new HashSet<>()).add(spot));
        var out = new EnumMap<Cause, List<Option>>(Cause.class);
        if (before.isEmpty()) return out;

        var codes = rows.stream().map(OldRow::code).distinct().toList();
        for (var alternative : current.alternatives(codes)) {
            var after = rehearse(alternative.rules());
            int breaks = (int) after.entrySet().stream().filter(e -> before.get(e.getKey()) != e.getValue()).count();
            int all = (int) before.keySet().stream().filter(spot -> !after.containsKey(spot)).count();
            byCause.forEach((cause, spots) -> {
                int fixes = (int) spots.stream().filter(spot -> !after.containsKey(spot)).count();
                if (fixes == 0) return;
                out.computeIfAbsent(cause, c -> new ArrayList<>()).add(new Option(alternative.rule(), alternative.value(),
                    alternative.label(), fixes, spots.size(), breaks, all, alternative.rules()));
            });
        }
        out.values().forEach(list -> list.sort(Comparator.comparingInt((Option o) -> o.breaks() == 0 ? 0 : 1)
            .thenComparing(Option::fixes, Comparator.reverseOrder())
            .thenComparing(Option::breaks)
            .thenComparing(Option::allFixes, Comparator.reverseOrder())));
        return out;
    }

    /** Takes the most useful harmless change, again and again, until none is left. */
    List<Option> helpful(Rules current) {
        var chosen = new ArrayList<Option>();
        var rules = current;
        while (true) {
            var best = options(rules).values().stream().flatMap(List::stream).filter(o -> o.breaks() == 0)
                .max(Comparator.comparingInt(Option::allFixes));
            if (best.isEmpty()) return chosen;
            chosen.add(best.get());
            rules = best.get().rules();
        }
    }
}
