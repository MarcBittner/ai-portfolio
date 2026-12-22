using System.Globalization;
using System.Text;

namespace Planner.Domain;

public static class StatusReport
{
    public static string Day(int? sprint) => sprint is null
        ? "no date in sight"
        : Forecaster.SprintEnd(sprint.Value).ToString("MMM d, yyyy", CultureInfo.InvariantCulture);

    public static string Write(Inputs inputs, Plan plan, IReadOnlyDictionary<int, string>? previous)
    {
        var now = Forecaster.Run(inputs, plan);
        var text = new StringBuilder();
        var colour = now.PromisedLate > 0 ? "RED" : now.Misses + now.AtRisk > 0 ? "AMBER" : "GREEN";
        text.AppendLine($"Roadmap status: {colour}. {now.OnTrack} on track, {now.AtRisk} at risk, {now.Misses} will miss, {plan.Deferred.Count} deferred.");

        if (previous is not null)
        {
            var moved = now.Items.Where(f => previous.TryGetValue(f.ItemId, out var was) && was != f.Status)
                .Select(f => $"- {Name(inputs, f.ItemId)}: {previous[f.ItemId].ToLowerInvariant()} -> {f.Status.ToLowerInvariant()}").ToList();
            text.AppendLine().AppendLine("Changed since the last report:");
            text.AppendLine(moved.Count == 0 ? "- nothing" : string.Join(Environment.NewLine, moved));
        }

        text.AppendLine().AppendLine("Risks:");
        var risks = plan.Order.Select(id => now.Items.Single(f => f.ItemId == id)).Where(f => f.Status != "On track").ToList();
        if (risks.Count == 0) text.AppendLine("- none");
        foreach (var f in risks)
        {
            var item = inputs.Items.Single(i => i.Id == f.ItemId);
            var promise = item.Promised ? $" (promised to {item.Customer})" : "";
            text.AppendLine(f.Status == "Deferred"
                ? $"- {item.Name}{promise}: deferred, was due {Day(item.TargetSprint)}."
                : $"- {item.Name}{promise}: due {Day(item.TargetSprint)}, forecast {Day(f.TypicalSprint)} at normal pace and {Day(f.SlowSprint)} in a slow run. Held up by {f.HeldUpBy}.");
        }

        var (about, options) = Planning.Options(inputs, plan);
        if (options.Count > 0)
        {
            text.AppendLine().AppendLine($"Decision needed on {about}:");
            foreach (var o in options.Take(2))
                text.AppendLine($"- {o.Label}" + (o.Worse.Count > 0 ? $" (cost: {string.Join("; ", o.Worse)})" : ""));
        }
        if (plan.Hires.Count > 0)
            text.AppendLine().AppendLine("Open hires: " + string.Join(", ", plan.Hires.Select(h => $"{h.Stream} (starts sprint {h.StartSprint})")) + ".");
        return text.ToString().Replace("\r", "").TrimEnd();
    }

    static string Name(Inputs inputs, int id) => inputs.Items.Single(i => i.Id == id).Name;
}
