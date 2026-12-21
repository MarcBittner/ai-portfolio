using System.Text.RegularExpressions;

namespace SiteDesk;

public sealed record ToolCall(string Tool, string Input, string Output);
public sealed record AgentResult(string Request, string Planner, ToolCall[] Trace, string[] Plan, string[] Refused, string Answer);

// Tool-calling loop with a deterministic planner. No language model is called; the trace shows
// the same tool boundary a model-driven agent would use.
public sealed class Agent(IReadOnlyList<WorkOrder> orders, IReadOnlyList<Asset> assets, DateTime siteNow)
{
    static readonly string[] Trades = { "mechanical", "electrical", "controls", "inspection" };

    public AgentResult Run(string request)
    {
        var trace = new List<ToolCall>();
        var text = request.ToLowerInvariant();
        var zone = Regex.Match(text, @"zone\s+([a-c])\b") is { Success: true } m ? m.Groups[1].Value.ToUpperInvariant() : null;
        var trade = Trades.FirstOrDefault(text.Contains);

        var open = Tool(trace, "list_open_orders", $"zone={zone ?? "*"} trade={trade ?? "*"}", () =>
        {
            var r = orders.Where(o => o.Status != Status.Done
                && (zone is null || o.Zone == zone) && (trade is null || o.Trade == trade)).ToList();
            return (r, $"{r.Count} orders: {string.Join(", ", r.Select(o => o.Id))}");
        });

        var allowed = new List<WorkOrder>();
        var refused = new List<string>();
        var blocked = new HashSet<string>();
        var checked_ = new Dictionary<string, Asset>();
        foreach (var o in open)
        {
            if (!checked_.TryGetValue(o.AssetId, out var asset))
                checked_[o.AssetId] = asset = Tool(trace, "check_lockout", o.AssetId, () =>
                {
                    var a = assets.First(x => x.Id == o.AssetId);
                    return (a, a.LockedOut ? $"LOCKED OUT by {a.LockedBy}" : "clear");
                });
            var blocker = o.DependsOn.FirstOrDefault(d => blocked.Contains(d));
            if (blocker is not null && !asset.LockedOut)
            {
                blocked.Add(o.Id);
                refused.Add($"{o.Id}: waits on {blocker}, which is held for lockout. Not scheduled.");
            }
            else if (asset.LockedOut)
            {
                blocked.Add(o.Id);
                refused.Add($"{o.Id} ({asset.Name}): locked out by {asset.LockedBy}. Not scheduled.");
            }
            else allowed.Add(o);
        }

        var ordered = Tool(trace, "schedule_crew", string.Join(",", allowed.Select(o => o.Id)), () =>
        {
            try
            {
                var s = Scheduler.Order(allowed);
                return (s, string.Join(" > ", s.Select(o => o.Id)));
            }
            catch (CycleException e) { return (new List<WorkOrder>(), e.Message); }
        });

        var late = Tool(trace, "flag_overdue", siteNow.ToString("yyyy-MM-dd HH:mm"), () =>
        {
            var r = ordered.Where(o => Overdue.Fixed(o, siteNow)).ToList();
            return (r, r.Count == 0 ? "none overdue" : string.Join(", ", r.Select(o => o.Id)));
        });

        var plan = ordered.Select(o =>
            $"{o.Id} {o.Summary} [{o.Trade}, P{o.Priority}]" + (late.Contains(o) ? " OVERDUE" : "")).ToArray();
        var answer = ordered.Count == 0
            ? "Nothing can be scheduled for that request."
            : $"Start with {ordered[0].Id} ({ordered[0].Summary}). {ordered.Count} orders scheduled, {refused.Count} held for lockout, {late.Count} overdue.";
        return new AgentResult(request, "deterministic rule planner (no model call)", trace.ToArray(), plan, refused.ToArray(), answer);
    }

    static T Tool<T>(List<ToolCall> trace, string name, string input, Func<(T value, string summary)> f)
    {
        var (v, s) = f();
        trace.Add(new ToolCall(name, input, s));
        return v;
    }
}
