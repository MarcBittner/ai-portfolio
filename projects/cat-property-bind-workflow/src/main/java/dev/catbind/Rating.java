package dev.catbind;

import java.util.ArrayList;
import java.util.List;

/** Illustrative homeowners rating; factors are made up. */
public final class Rating {
    private Rating() {}

    public static Model.Quote quote(String id, Model.QuoteRequest r) {
        if (r.county() == null || !CatBook.LIMITS.containsKey(r.county())) throw new IllegalArgumentException("county is not written");
        if (r.dwellingLimit() < 100_000 || r.dwellingLimit() > 1_500_000) throw new IllegalArgumentException("dwelling limit must be 100,000 to 1,500,000");
        if (r.yearBuilt() < 1900 || r.yearBuilt() > 2026) throw new IllegalArgumentException("year built must be 1900 to 2026");
        if (r.milesToCoast() < 0 || r.milesToCoast() > 500) throw new IllegalArgumentException("miles to coast must be 0 to 500");
        List<String> why = new ArrayList<>();
        double premium = r.dwellingLimit() / 1000.0 * 4.0;
        why.add("base 4.00 per 1,000 of dwelling limit: $" + Math.round(premium));
        double coast = r.milesToCoast() <= 1 ? 1.9 : r.milesToCoast() <= 5 ? 1.5 : r.milesToCoast() <= 25 ? 1.2 : 1.0;
        why.add("distance to coast x" + coast);
        double age = r.yearBuilt() < 2002 ? 1.25 : 0.95;
        why.add((r.yearBuilt() < 2002 ? "built before 2002 wind code x" : "built to 2002 wind code x") + age);
        double roof = "hip".equalsIgnoreCase(r.roof()) ? 0.9 : 1.0;
        why.add("roof shape x" + roof);
        int pct = r.milesToCoast() <= 5 ? 5 : 2;
        why.add("hurricane deductible " + pct + "% of dwelling limit");
        return new Model.Quote(id, r.county(), r.dwellingLimit(), (int) Math.round(premium * coast * age * roof),
                (int) (r.dwellingLimit() * pct / 100), why);
    }
}
