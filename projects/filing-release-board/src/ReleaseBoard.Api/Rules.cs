namespace ReleaseBoard;

public record PlanRow(string ItemId, bool Committed, string? DeveloperId, string Reason);

public record Load(string DeveloperId, int Days, int Planned);

public record Readiness(IReadOnlyList<string> Blockers, IReadOnlyList<string> Risks);

public static class Planner
{
    /// <summary>
    /// Takes items in priority order. An item that cannot be committed is skipped with a reason,
    /// and lower items still get a chance at the capacity that is left.
    /// </summary>
    public static IReadOnlyList<PlanRow> Plan(Board board)
    {
        var free = board.Developers.ToDictionary(d => d.Id, d => d.Days);
        var qaFree = board.QaDays;
        var committed = new HashSet<string>();
        var rows = new List<PlanRow>();

        foreach (var item in board.Items)
        {
            var developer = board.Developers
                .Where(d => d.Skills.Contains(item.Skill) && free[d.Id] >= item.DevDays)
                .OrderByDescending(d => free[d.Id])
                .FirstOrDefault();

            var reason =
                !item.CriteriaAgreed ? "Acceptance criteria are not agreed"
                : item.Vendor is not null && !item.VendorReady ? $"Waiting on {item.Vendor}"
                : item.DependsOn is not null && !committed.Contains(item.DependsOn) ? $"Needs {item.DependsOn}, which is not in this release"
                : item.QaDays > qaFree ? $"QA is full: needs {Days(item.QaDays)}, {qaFree} left"
                : developer is null ? $"No {item.Skill} developer has {Days(item.DevDays)} free"
                : "";

            if (reason.Length > 0)
            {
                rows.Add(new PlanRow(item.Id, false, null, reason));
                continue;
            }

            free[developer!.Id] -= item.DevDays;
            qaFree -= item.QaDays;
            committed.Add(item.Id);
            rows.Add(new PlanRow(item.Id, true, developer.Id, ""));
        }

        return rows;
    }

    static string Days(int n) => n == 1 ? "1 day" : $"{n} days";

    public static IReadOnlyList<Load> Loads(Board board, IReadOnlyList<PlanRow> plan) =>
        board.Developers.Select(d => new Load(
            d.Id, d.Days,
            plan.Where(r => r.DeveloperId == d.Id).Sum(r => board.Items.First(i => i.Id == r.ItemId).DevDays))).ToList();

    public static Readiness Check(Board board, IReadOnlyList<PlanRow> plan)
    {
        var committed = plan.Where(r => r.Committed).Select(r => board.Items.First(i => i.Id == r.ItemId)).ToList();
        var ids = committed.Select(i => i.Id).ToHashSet();
        var blockers = new List<string>();

        foreach (var item in committed)
        {
            if (!item.Reviewed) blockers.Add($"{item.Id} has no code review");
            if (!item.Tested) blockers.Add($"{item.Id} has not passed QA");
        }
        blockers.AddRange(board.Defects
            .Where(d => d.Blocking && ids.Contains(d.ItemId))
            .Select(d => $"{d.Id} is an open {d.Severity} defect on {d.ItemId}"));
        if (string.IsNullOrWhiteSpace(board.RollbackPlan)) blockers.Add("No rollback plan is written");

        var risks = board.Areas
            .Where(a => a.KnownBy.Length == 1 && committed.Any(i => i.Area == a.Name))
            .Select(a => $"Only {a.KnownBy[0]} knows {a.Name}, and this release changes it")
            .ToList();

        return new Readiness(blockers, risks);
    }
}
