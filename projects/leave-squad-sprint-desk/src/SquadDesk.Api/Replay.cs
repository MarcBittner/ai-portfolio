namespace SquadDesk.Api;

public record Rule(string Version, DateOnly From, int MinHours, int Weeks);

public record PastCase(string Id, DateOnly LeaveStart, int HoursWorked, int WeeksRequested);

public record ReplayRow(string Id, DateOnly LeaveStart, int HoursWorked, int WeeksRequested, string Recorded, string Replayed, string RuleUsed);

public record ReplayResult(string Design, int Changed, ReplayRow[] Rows);

/// Invented state paid-leave rule. It models no real statute.
public static class Replay
{
    public static readonly Rule[] Rules =
    [
        new("2025 rule", new DateOnly(2025, 1, 1), 1250, 10),
        new("2027 rule", new DateOnly(2027, 1, 1), 820, 12),
    ];

    public static readonly PastCase[] Cases =
    [
        new("C-4101", new DateOnly(2026, 2, 9), 1610, 8),
        new("C-4117", new DateOnly(2026, 3, 23), 960, 6),
        new("C-4150", new DateOnly(2026, 5, 4), 1400, 12),
        new("C-4188", new DateOnly(2026, 7, 13), 2010, 10),
        new("C-4203", new DateOnly(2026, 8, 31), 700, 4),
        new("C-4236", new DateOnly(2026, 10, 5), 1100, 12),
        new("C-4251", new DateOnly(2027, 1, 11), 900, 12),
    ];

    public static string Decide(Rule rule, PastCase c) =>
        c.HoursWorked < rule.MinHours ? "Denied"
        : c.WeeksRequested <= rule.Weeks ? $"Approved {c.WeeksRequested} wk"
        : $"Approved {rule.Weeks} wk";

    public static Rule InForce(DateOnly day) => Rules.Last(r => r.From <= day);

    public static ReplayResult Run(string design)
    {
        var rows = Cases.Select(c =>
        {
            var used = design == "overwrite" ? Rules[^1] : InForce(c.LeaveStart);
            return new ReplayRow(c.Id, c.LeaveStart, c.HoursWorked, c.WeeksRequested,
                Decide(InForce(c.LeaveStart), c), Decide(used, c), used.Version);
        }).ToArray();
        return new ReplayResult(design, rows.Count(r => r.Recorded != r.Replayed), rows);
    }
}
