using System.Text.RegularExpressions;

namespace VesselDesk;

public sealed record ToolDef(string Name, string Description, string Scope, bool Writes, string[] Required, string[] Optional);

public sealed record ToolResult(bool Ok, bool Denied, string Summary, object? Data = null, string? PendingId = null);

public static class Tools
{
    public static readonly ToolDef[] Defs =
    [
        new("find_records", "Search work orders and certificates by words in plain language.", "records.read", false, ["q"], []),
        new("run_report", "Run a report: overdue work orders, or certificates expiring within 60 days.", "report.run", false, ["kind"], []),
        new("propose_work_order_update", "Propose completing or deferring a work order. Queues it for a person to approve; never writes.", "workorder.write", true, ["id", "action"], ["due"]),
    ];

    static readonly HashSet<string> Stop = ["the", "find", "show", "for", "and", "what", "which", "are", "all", "work", "orders", "order", "please", "any", "with", "that", "how", "give", "list"];

    public static ToolDef? Def(string name) => Defs.FirstOrDefault(d => d.Name == name);

    public static ToolResult Call(Store s, User u, string name, Dictionary<string, string> args)
    {
        var def = Def(name);
        if (def is null) return new(false, false, $"unknown tool {name}");
        if (!u.Scopes.Contains(def.Scope))
            return new(false, true, $"{u.Name} ({u.Role}) lacks {def.Scope}; the tool was not run");
        return name switch
        {
            "find_records" => Find(s, args.GetValueOrDefault("q") ?? ""),
            "run_report" => Report(s, args.GetValueOrDefault("kind") ?? ""),
            _ => Propose(s, u, args),
        };
    }

    static ToolResult Find(Store s, string q)
    {
        var words = Regex.Matches(q.ToLowerInvariant(), "[a-z0-9-]+").Select(m => m.Value)
            .Where(w => w.Length >= 3 && !Stop.Contains(w)).Distinct().ToList();
        int Score(string hay) => words.Count(w => hay.Contains(w));
        var orders = s.Orders
            .Select(o => (o, n: Score($"{o.Id} {o.Vessel} {o.Equipment} {o.Title}".ToLowerInvariant())))
            .Where(x => x.n > 0).OrderByDescending(x => x.n).Take(5)
            .Select(x => new { x.o.Id, x.o.Vessel, x.o.Equipment, x.o.Title, due = x.o.Due.ToString("yyyy-MM-dd"), status = x.o.Status.ToString() }).ToList();
        var certs = s.Certs
            .Select(c => (c, n: Score($"{c.Vessel} {c.Name}".ToLowerInvariant())))
            .Where(x => x.n > 0).OrderByDescending(x => x.n).Take(3)
            .Select(x => new { x.c.Id, x.c.Vessel, x.c.Name, expires = x.c.Expires.ToString("yyyy-MM-dd") }).ToList();
        var summary = orders.Count + certs.Count == 0
            ? "No records matched."
            : string.Join("; ", orders.Select(o => $"{o.Id} {o.Equipment} on {o.Vessel}: {o.Title} (due {o.due}, {o.status})")
                .Concat(certs.Select(c => $"{c.Id} {c.Name} on {c.Vessel} (expires {c.expires})")));
        return new(true, false, summary, new { orders, certs });
    }

    static ToolResult Report(Store s, string kind)
    {
        if (kind == "overdue")
        {
            var rows = s.Orders.Where(o => o.Status == WoStatus.Open && o.Due < Store.Today)
                .OrderBy(o => o.Due).ToList();
            var text = rows.Count == 0 ? "No overdue work orders."
                : $"{rows.Count} overdue: " + string.Join("; ", rows.Select(o => $"{o.Id} {o.Equipment} on {o.Vessel}, {Store.Today.DayNumber - o.Due.DayNumber} days late"));
            return new(true, false, text, rows.Select(o => o.Id).ToList());
        }
        if (kind == "expiring")
        {
            var rows = s.Certs.Where(c => c.Expires >= Store.Today && c.Expires <= Store.Today.AddDays(60))
                .OrderBy(c => c.Expires).ToList();
            var text = rows.Count == 0 ? "No certificates expire within 60 days."
                : $"{rows.Count} expiring within 60 days: " + string.Join("; ", rows.Select(c => $"{c.Name} on {c.Vessel}, {c.Expires.DayNumber - Store.Today.DayNumber} days left"));
            return new(true, false, text, rows.Select(c => c.Id).ToList());
        }
        return new(false, false, "kind must be overdue or expiring");
    }

    static ToolResult Propose(Store s, User u, Dictionary<string, string> args)
    {
        var id = (args.GetValueOrDefault("id") ?? "").ToUpperInvariant();
        var action = (args.GetValueOrDefault("action") ?? "").ToLowerInvariant();
        var wo = s.Orders.FirstOrDefault(o => o.Id == id);
        if (wo is null) return new(false, false, $"no work order {id}");
        if (action is not ("complete" or "defer")) return new(false, false, "action must be complete or defer");
        if (wo.Status != WoStatus.Open) return new(false, false, $"{wo.Id} is already {wo.Status}");
        DateOnly? due = null;
        if (action == "defer")
            due = DateOnly.TryParse(args.GetValueOrDefault("due"), out var d) ? d : wo.Due.AddDays(7);
        var ap = s.Propose(u.Id, wo.Id, action, due);
        return new(true, false, $"Proposed to {action} {wo.Id}{(due is null ? "" : $" until {due:yyyy-MM-dd}")} as {ap.Id}. Waiting for a person to approve; nothing was written.", ap, ap.Id);
    }
}
