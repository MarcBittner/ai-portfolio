package desk;

import java.util.Set;

/** The new service's rules. {@code fixed} lists the defects already corrected. */
public final class EligibilityRules {
    static final int BASE_INCOME_LIMIT = 38_000;
    static final int PER_DEPENDENT = 7_000;

    private EligibilityRules() {
    }

    public static Decision decide(Facts f, Set<Area> fixed) {
        boolean meets50 = fixed.contains(Area.RATING_50) ? f.rating() >= 50 : f.rating() > 50;
        int combatYears = fixed.contains(Area.COMBAT_WINDOW) ? 10 : 5;
        int limit = BASE_INCOME_LIMIT + PER_DEPENDENT * f.dependents();
        return switch (f) {
            case Facts x when x.dishonorable() -> new Decision(0, "Discharge does not qualify");
            case Facts x when meets50 -> new Decision(1, "Service-connected rating " + x.rating() + "%");
            case Facts x when x.rating() >= 30 -> new Decision(2, "Service-connected rating " + x.rating() + "%");
            case Facts x when x.formerPow() -> new Decision(3, "Former prisoner of war");
            case Facts x when x.purpleHeart() -> new Decision(3, "Purple Heart");
            case Facts x when x.rating() >= 10 -> new Decision(3, "Service-connected rating " + x.rating() + "%");
            case Facts x when x.income() <= limit -> new Decision(5, "Income within the limit of $" + limit);
            case Facts x when x.combat() && x.yearsSinceCombat() <= combatYears ->
                    new Decision(6, "Combat veteran within " + combatYears + " years");
            default -> new Decision(8, "No higher group applies");
        };
    }
}
