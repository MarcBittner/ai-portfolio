package outagereview;

import java.util.Collection;
import java.util.EnumMap;
import java.util.Map;

/** What the team charges and what each fix takes. The visitor can change every number. */
public record Costs(double dayRate, Map<Fix, Cost> fixes) {
    public record Cost(double days, double monthly) {}

    public static Costs defaults() {
        Map<Fix, Cost> all = new EnumMap<>(Fix.class);
        for (Fix fix : Fix.values()) all.put(fix, new Cost(fix.days, fix.monthly));
        return new Costs(1400, all);
    }

    public void check() {
        if (!(dayRate >= 0 && dayRate <= 100_000)) throw new IllegalArgumentException("Day rate must be from 0 to 100,000.");
        if (fixes == null) throw new IllegalArgumentException("The cost of each fix is missing.");
        for (Fix fix : Fix.values()) {
            Cost c = fixes.get(fix);
            if (c == null || !(c.days >= 0 && c.days <= 400) || !(c.monthly >= 0 && c.monthly <= 1_000_000)) {
                throw new IllegalArgumentException("\"" + fix.title + "\": days must be from 0 to 400 and monthly cost from 0 to 1,000,000.");
            }
        }
    }

    public double days(Collection<Fix> chosen) { return chosen.stream().mapToDouble(x -> fixes.get(x).days).sum(); }

    public double monthly(Collection<Fix> chosen) { return chosen.stream().mapToDouble(x -> fixes.get(x).monthly).sum(); }

    public double firstYear(Collection<Fix> chosen) { return days(chosen) * dayRate + 12 * monthly(chosen); }
}
