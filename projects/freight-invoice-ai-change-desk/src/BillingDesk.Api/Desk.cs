namespace BillingDesk.Api;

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

    public void SendBack(string id)
    {
        lock (gate) if (!decisions.GetValueOrDefault(id, "").StartsWith("Approved", StringComparison.Ordinal)) decisions[id] = "Sent back";
    }

    public void Approve(WorkItem item, string version, Run run)
    {
        lock (gate)
        {
            var again = decisions.GetValueOrDefault(item.Id, "").StartsWith("Approved", StringComparison.Ordinal);
            decisions[item.Id] = $"Approved ({version} version)";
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
