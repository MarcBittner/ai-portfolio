namespace ClassBooking.Api;

public record Team(string Id, string Name, string Manager, int Reports,
    double DeploysPerWeek, double LeadTimeHours, double ChangeFailurePct, double RestoreMinutes,
    double ReviewWaitHours, double SprintDonePct);

public record Standard(string Key, string Label, double Limit, bool HigherIsBetter, string Unit, string Action);

public record Miss(string Key, string Label, double Value, double Limit, string Unit, double Severity, string Action);

public record Review(Team Team, IReadOnlyList<Miss> Misses, string Headline);

public static class Delivery
{
    public static readonly IReadOnlyList<Standard> Standards =
    [
        new("deploys", "Deploys per week", 5, true, "per week", "Split releases behind feature flags so each change ships alone."),
        new("lead_time", "Lead time for a change", 48, false, "hours", "Trace the last five changes from commit to production and remove the longest wait."),
        new("failure_rate", "Change failure rate", 15, false, "%", "Add a contract test and a canary step for the paths behind the last three failures."),
        new("restore", "Time to restore", 60, false, "minutes", "Rehearse rollback and make it one command the on-call engineer owns."),
        new("review_wait", "Wait for code review", 24, false, "hours", "Agree a same-day first review and name a daily reviewer."),
        new("sprint", "Sprint commitments met", 80, true, "%", "Plan to measured capacity and hold a fixed share for unplanned work."),
        new("span", "Direct reports per manager", 8, false, "people", "Grow a tech lead into a manager before the next hire."),
    ];

    public static readonly IReadOnlyList<Team> Teams =
    [
        new("reservations", "Class reservations", "Manager A", 7, 9, 30, 24, 95, 11, 84),
        new("payments", "Payments and memberships", "Manager B", 8, 2, 130, 9, 45, 52, 71),
        new("scheduling", "Studio scheduling", "Manager C", 12, 6, 40, 12, 50, 27, 76),
        new("partners", "Partner and global APIs", "Manager D", 6, 11, 20, 7, 25, 6, 91),
    ];

    private static double Value(Team t, string key) => key switch
    {
        "deploys" => t.DeploysPerWeek,
        "lead_time" => t.LeadTimeHours,
        "failure_rate" => t.ChangeFailurePct,
        "restore" => t.RestoreMinutes,
        "review_wait" => t.ReviewWaitHours,
        "sprint" => t.SprintDonePct,
        "span" => t.Reports,
        _ => throw new ArgumentOutOfRangeException(nameof(key), key, "unknown metric"),
    };

    /// Misses are ordered by how far past the standard they are, as a ratio of the limit.
    public static Review Evaluate(Team t)
    {
        var misses = new List<Miss>();
        foreach (var s in Standards)
        {
            var v = Value(t, s.Key);
            var severity = s.HigherIsBetter ? (s.Limit - v) / s.Limit : (v - s.Limit) / s.Limit;
            if (severity > 0) misses.Add(new Miss(s.Key, s.Label, v, s.Limit, s.Unit, Math.Round(severity, 2), s.Action));
        }
        misses = [.. misses.OrderByDescending(m => m.Severity)];
        var headline = misses.Count == 0
            ? "Meets every standard. Keep the routine; ask this manager to mentor another team."
            : $"Fix first: {misses[0].Label.ToLowerInvariant()}.";
        return new Review(t, misses, headline);
    }
}
