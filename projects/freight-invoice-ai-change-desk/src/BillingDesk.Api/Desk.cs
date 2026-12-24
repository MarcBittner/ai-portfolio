namespace BillingDesk.Api;

public sealed class Desks
{
    const string Cookie = "desk";
    const int Cap = 1000;
    readonly object gate = new();
    readonly Dictionary<string, (Desk Desk, long Used)> all = [];
    long clock;

    public Desk For(HttpContext context)
    {
        var id = context.Request.Cookies[Cookie];
        if (!Guid.TryParseExact(id, "N", out _))
        {
            id = Guid.NewGuid().ToString("N");
            context.Response.Cookies.Append(Cookie, id, new CookieOptions { HttpOnly = true, SameSite = SameSiteMode.Lax, IsEssential = true });
        }
        lock (gate)
        {
            if (!all.TryGetValue(id, out var entry))
            {
                if (all.Count >= Cap) all.Remove(all.MinBy(pair => pair.Value.Used).Key);
                entry = (new Desk(), 0);
            }
            all[id] = (entry.Desk, ++clock);
            return entry.Desk;
        }
    }
}

public sealed class Desk
{
    readonly object gate = new();
    readonly Dictionary<string, string> decisions = [];
    readonly List<Rule> fixes = [];

    public IReadOnlyList<KnowledgeFile> Files()
    {
        lock (gate) return fixes.Count == 0 ? Knowledge.Files : [.. Knowledge.Files, new KnowledgeFile(Knowledge.FixesFile, [.. fixes])];
    }

    public string Status(string id)
    {
        lock (gate) return decisions.GetValueOrDefault(id, "Waiting for review");
    }

    public bool SendBack(string id)
    {
        lock (gate)
        {
            if (decisions.GetValueOrDefault(id, "").StartsWith("Approved", StringComparison.Ordinal)) return false;
            decisions[id] = "Sent back";
            return true;
        }
    }

    public void Approve(WorkItem item, string version, Run run)
    {
        lock (gate)
        {
            var again = decisions.GetValueOrDefault(item.Id, "").StartsWith("Approved", StringComparison.Ordinal);
            decisions[item.Id] = $"Approved ({Work.Label(version)})";
            if (again) return;
            var rules = string.Join(", ", run.Checks.Select(c => c.RuleId).Distinct());
            fixes.Add(new($"FIX-{fixes.Count + 1:00}", $"{item.Title}: verified against {rules}. Reuse this version, not the first draft."));
        }
    }

    public void Reset()
    {
        lock (gate) { decisions.Clear(); fixes.Clear(); }
    }
}
