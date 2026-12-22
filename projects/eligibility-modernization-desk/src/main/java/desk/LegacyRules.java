package desk;

/** Stands in for the rules buried in the old monolith. Its behaviour is the baseline and is not edited. */
final class LegacyRules {
    private LegacyRules() {
    }

    static Decision decide(Facts f) {
        if (f.dishonorable()) return new Decision(0, "Discharge does not qualify");
        if (f.rating() >= 50) return new Decision(1, "Rating " + f.rating() + "%");
        if (f.rating() >= 30) return new Decision(2, "Rating " + f.rating() + "%");
        if (f.formerPow() || f.purpleHeart() || f.rating() >= 10) return new Decision(3, "POW, Purple Heart or rating 10-20%");
        if (f.income() <= EligibilityRules.BASE_INCOME_LIMIT) return new Decision(5, "Income within limit");
        if (f.combat() && f.yearsSinceCombat() <= 10) return new Decision(6, "Combat veteran");
        return new Decision(8, "Default");
    }
}
