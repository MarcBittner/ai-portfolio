using System.Text.RegularExpressions;

namespace VesselDesk;

public sealed record Step(string Tool, Dictionary<string, string> Args, string Outcome, string Summary);

public sealed record AgentReply(string Answer, List<Step> Trace, string Model, int TokensIn, int TokensOut, int TokensIfAllTools,
    double CostUsd, bool CacheHit, string? PendingApprovalId);

public sealed class Agent(Store store)
{
    const int SystemChars = 700;
    static readonly Dictionary<string, (double In, double Out)> PricePer1k = new()
    {
        ["small"] = (0.0008, 0.004),
        ["large"] = (0.003, 0.015),
        ["vessel-local"] = (0, 0),
    };

    public static string Norm(string m) => Regex.Replace(m.ToLowerInvariant().Trim(), @"\s+", " ");

    public static List<(string Tool, Dictionary<string, string> Args)> Plan(string msg)
    {
        var m = msg.ToLowerInvariant();
        var plan = new List<(string, Dictionary<string, string>)>();
        var id = Regex.Match(msg, @"WO-\d{4}", RegexOptions.IgnoreCase);
        if (id.Success && Regex.IsMatch(m, "complete|close|finish|done"))
            plan.Add(("propose_work_order_update", new() { ["id"] = id.Value.ToUpperInvariant(), ["action"] = "complete" }));
        else if (id.Success && Regex.IsMatch(m, "defer|postpone|push"))
        {
            var args = new Dictionary<string, string> { ["id"] = id.Value.ToUpperInvariant(), ["action"] = "defer" };
            var due = Regex.Match(m, @"\d{4}-\d{2}-\d{2}");
            if (due.Success) args["due"] = due.Value;
            plan.Add(("propose_work_order_update", args));
        }
        else
        {
            if (m.Contains("overdue")) plan.Add(("run_report", new() { ["kind"] = "overdue" }));
            if (m.Contains("expir") || m.Contains("certificate")) plan.Add(("run_report", new() { ["kind"] = "expiring" }));
            if (plan.Count == 0) plan.Add(("find_records", new() { ["q"] = msg }));
        }
        return plan;
    }

    static int Tokens(int chars) => (chars + 3) / 4;

    public AgentReply Run(User u, string msg, bool offline)
    {
        var key = $"{u.Id}|{offline}|{Norm(msg)}|{store.Version}";
        if (store.Cache.TryGetValue(key, out var hit))
            return hit with { CacheHit = true, Model = "cache", TokensIn = 0, TokensOut = 0, CostUsd = 0 };

        var plan = Plan(msg);
        var trace = new List<Step>();
        string? pending = null;
        foreach (var (tool, args) in plan)
        {
            var r = Tools.Call(store, u, tool, args);
            var outcome = r.Denied ? "denied" : !r.Ok ? "failed" : r.PendingId is not null ? "pending" : "ok";
            if (r.PendingId is not null) pending = r.PendingId;
            trace.Add(new Step(tool, args, outcome, r.Summary));
        }

        var writes = plan.Any(p => Tools.Def(p.Tool)?.Writes == true);
        var model = offline ? "vessel-local" : plan.Count <= 1 && !writes ? "small" : "large";
        var answer = string.Join("\n", trace.Select(t => t.Summary));
        var usedDefs = plan.Select(p => p.Tool).Distinct().Select(t => Tools.Def(t)!.Description.Length + 120).Sum();
        var allDefs = Tools.Defs.Sum(d => d.Description.Length + 120);
        var tin = Tokens(msg.Length + SystemChars + usedDefs);
        var tout = Tokens(answer.Length);
        var price = PricePer1k[model];
        var cost = Math.Round(tin / 1000.0 * price.In + tout / 1000.0 * price.Out, 6);
        var reply = new AgentReply(answer, trace, model, tin, tout, Tokens(msg.Length + SystemChars + allDefs), cost, false, pending);
        if (!writes) store.Cache[key] = reply;
        return reply;
    }
}
