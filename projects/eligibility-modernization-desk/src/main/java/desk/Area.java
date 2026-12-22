package desk;

/** A rule where the new service and the legacy engine can disagree. */
public enum Area {
    RATING_50("Disability rating of exactly 50%",
            "Policy: a rating of 50% or more is group 1.",
            "New service tests for more than 50, so exactly 50 falls to group 2.", true),
    COMBAT_WINDOW("Combat veteran enrollment window",
            "Policy: combat veterans qualify for 10 years after discharge.",
            "New service was written from an old requirement and stops at 5 years.", true),
    DEPENDENTS("Income limit and dependents",
            "Policy: the income limit rises for each dependent.",
            "Legacy engine uses the single-veteran limit for everyone. The new service follows the policy.", false);

    public final String title;
    public final String policy;
    public final String finding;
    public final boolean newServiceWrong;

    Area(String title, String policy, String finding, boolean newServiceWrong) {
        this.title = title;
        this.policy = policy;
        this.finding = finding;
        this.newServiceWrong = newServiceWrong;
    }
}
