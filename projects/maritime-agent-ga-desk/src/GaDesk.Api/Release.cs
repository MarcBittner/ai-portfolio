namespace GaDesk;

public sealed record Ticket(string Id, string Title, string Owner, int Days, string[] DependsOn, string Status, string Source);

public static class Release
{
    public static readonly DateOnly Start = new(2026, 12, 21);
    public static readonly DateOnly Target = new(2027, 1, 22);

    public static readonly Ticket[] Tickets =
    [
        new("T1", "Story and acceptance criteria: ask in plain words, act within my permissions", "Product", 2, [], "Done", "Product idea"),
        new("T2", "Approval card: show each proposed change and its source before anything is written", "UX", 3, ["T1"], "Done", "UX review"),
        new("T3", "Permission-checked tool framework", "Developer", 5, ["T1"], "Done", "Product idea"),
        new("T4", "Search and report tools over work orders and certificates", "Developer", 4, ["T3"], "Done", "Product idea"),
        new("T5", "Approval queue API with audit trail", "Developer", 4, ["T2", "T3"], "In progress", "UX review"),
        new("T6", "Vue approval panel", "Developer", 4, ["T2", "T5"], "To do", "UX review"),
        new("T7", "MCP server endpoint for the user's own AI assistant", "Developer", 3, ["T3"], "Done", "Product idea"),
        new("T8", "Run the agent on an offline model on the vessel server", "Developer", 15, ["T3"], "To do", "Beta customers"),
        new("T9", "Cut token cost: model routing, trimmed context, caching", "Developer", 3, ["T4"], "In progress", "Product idea"),
        new("T10", "Eval suite gates every change", "QA", 4, ["T4", "T5"], "In progress", "QA plan"),
        new("T11", "Turn beta-customer failures into eval cases", "Developer", 2, ["T10"], "To do", "Beta customers"),
        new("T12", "General-availability release sign-off", "Product", 2, ["T6", "T7", "T8", "T9", "T10", "T11"], "To do", "Plan"),
    ];

    public static DateOnly Finish(int businessDays)
    {
        var d = Start;
        var left = businessDays;
        while (true)
        {
            if (d.DayOfWeek is not (DayOfWeek.Saturday or DayOfWeek.Sunday))
            {
                left--;
                if (left <= 0) return d;
            }
            d = d.AddDays(1);
        }
    }

    public static (string Id, int Days)? ParseSlip(string? slip)
    {
        if (string.IsNullOrWhiteSpace(slip)) return null;
        var parts = slip.Split(':');
        if (parts.Length != 2 || !Tickets.Any(t => t.Id == parts[0]) || !int.TryParse(parts[1], out var days) || days < 0 || days > 60) return null;
        return (parts[0], days);
    }

    public static object Plan(string? slip, double evalPassRate, IReadOnlyCollection<string>? signoffs = null)
    {
        var sl = ParseSlip(slip);
        int Remaining(Ticket t) => t.Status == "Done" ? 0 : t.Days + (sl is { } x && x.Id == t.Id ? x.Days : 0);
        var finish = new Dictionary<string, int>();
        int Fin(string id)
        {
            if (finish.TryGetValue(id, out var f)) return f;
            var t = Tickets.First(k => k.Id == id);
            var after = t.DependsOn.Length == 0 ? 0 : t.DependsOn.Max(Fin);
            return finish[id] = after + Remaining(t);
        }
        foreach (var t in Tickets) Fin(t.Id);

        var last = Tickets.OrderByDescending(t => finish[t.Id]).First();
        var path = new List<string> { last.Id };
        var cur = last;
        while (cur.DependsOn.Length > 0)
        {
            var next = Tickets.Where(t => cur.DependsOn.Contains(t.Id)).OrderByDescending(t => finish[t.Id]).First();
            if (next.Status == "Done") break;
            path.Add(next.Id);
            cur = next;
        }
        path.Reverse();

        var total = finish.Values.Max();
        var ga = Finish(total);
        var slack = Target.DayNumber - ga.DayNumber;
        var reasons = new List<string>();
        if (evalPassRate < 0.9) reasons.Add($"eval pass rate {evalPassRate:P0} is below 90%");
        if (slack < 0) reasons.Add($"critical path ends {-slack} days after the target");
        var missing = signoffs is null ? Array.Empty<string>() : Store.SignoffRoles.Where(x => !signoffs.Contains(x)).ToArray();
        if (missing.Length > 0) reasons.Add($"waiting for sign-off: {string.Join(", ", missing)}");
        return new
        {
            start = Start.ToString("yyyy-MM-dd"),
            target = Target.ToString("yyyy-MM-dd"),
            gaDate = ga.ToString("yyyy-MM-dd"),
            slackDays = slack,
            businessDaysLeft = total,
            criticalPath = path,
            signoffs = signoffs is null ? null : Store.SignoffRoles.Select(x => new { role = x, signed = signoffs.Contains(x) }),
            slip = sl is { } s ? $"{s.Id}:{s.Days}" : null,
            gate = new { ready = reasons.Count == 0, evalPassRate, reasons },
            tickets = Tickets.Select(t => new { t.Id, t.Title, t.Owner, t.Days, t.DependsOn, t.Status, t.Source, doneBy = t.Status == "Done" ? "done" : Finish(finish[t.Id]).ToString("yyyy-MM-dd"), onCriticalPath = path.Contains(t.Id) }),
        };
    }
}
