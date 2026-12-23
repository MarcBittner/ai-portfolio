package legacy;

import java.util.List;

public final class RulesCheck {
    public static void main(String[] args) {
        var edge = Rules.AS_OF.minusYears(5);
        var on = Rules.evaluate("68w20", List.of(new Rules.Course("a", 70, edge), new Rules.Course("b", 50, edge)));
        check(on.status().equals("Eligible"), "boundary day counts, code case ignored, level 20 waiver");
        check(on.creditHours() == 4 + 3, "credit hours truncate per course");
        var old = Rules.evaluate("68W10", List.of(new Rules.Course("a", 200, edge.minusDays(1))));
        check(old.countedHours() == 0 && old.status().equals("Not yet"), "older than five years ignored");
        check(Rules.evaluate("11B10", List.of()).status().equals("No pathway"), "unknown code");
        System.out.println("legacy rules ok");
    }

    private static void check(boolean ok, String what) {
        if (!ok) throw new AssertionError(what);
    }
}
