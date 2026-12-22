namespace Planner.Domain;

public record Option(string Label, Change Change, int OnTrack, int AtRisk, int Misses, List<string> Better, List<string> Worse);

public static class Planning
{
    public static Plan Apply(Inputs inputs, Plan plan, Change c)
    {
        var next = new Plan([.. plan.Order], [.. plan.Deferred], [.. plan.Hires], [.. plan.Transfers]);
        switch (c.Type)
        {
            case "up" or "down" or "top":
                var at = next.Order.IndexOf(Item(inputs, c).Id);
                var to = c.Type == "top" ? 0 : Math.Clamp(at + (c.Type == "up" ? -1 : 1), 0, next.Order.Count - 1);
                next.Order.RemoveAt(at);
                next.Order.Insert(to, c.ItemId!.Value);
                break;
            case "defer":
                if (!next.Deferred.Contains(Item(inputs, c).Id)) next.Deferred.Add(c.ItemId!.Value);
                break;
            case "restore":
                next.Deferred.Remove(Item(inputs, c).Id);
                break;
            case "hire":
                var sprint = c.Sprint ?? Forecaster.EarliestHireSprint;
                if (sprint < Forecaster.EarliestHireSprint || sprint > Forecaster.Horizon)
                    throw new ArgumentException($"A new hire can start in sprint {Forecaster.EarliestHireSprint} to {Forecaster.Horizon}.");
                if (next.Hires.Count >= 6) throw new ArgumentException("The plan already has six open hires.");
                next.Hires.Add(new(next.Hires.Select(h => h.Id).DefaultIfEmpty(0).Max() + 1, Stream(c), sprint));
                break;
            case "cancel-hire":
                next.Hires.RemoveAll(h => h.Id == c.HireId);
                break;
            case "move":
                var engineer = inputs.Engineers.FirstOrDefault(e => e.Id == c.EngineerId)
                    ?? throw new ArgumentException("No such engineer.");
                next.Transfers.RemoveAll(t => t.EngineerId == engineer.Id);
                if (Stream(c) != engineer.Stream) next.Transfers.Add(new(engineer.Id, c.Stream!));
                break;
            default:
                throw new ArgumentException($"Unknown change '{c.Type}'.");
        }
        return next;
    }

    static RoadmapItem Item(Inputs inputs, Change c) =>
        inputs.Items.FirstOrDefault(i => i.Id == c.ItemId) ?? throw new ArgumentException("No such roadmap item.");

    static string Stream(Change c) =>
        Forecaster.Streams.Contains(c.Stream) ? c.Stream! : throw new ArgumentException("No such stream.");

    /// <summary>Single changes that help the first late or risky item, best first, each with what it costs.</summary>
    public static (string? About, List<Option> Options) Options(Inputs inputs, Plan plan)
    {
        var now = Forecaster.Run(inputs, plan);
        var ordered = plan.Order.Select(id => now.Items.Single(f => f.ItemId == id)).ToList();
        var problem = ordered.FirstOrDefault(f => f.Status == "Will miss" && inputs.Items.Single(i => i.Id == f.ItemId).Promised)
            ?? ordered.FirstOrDefault(f => f.Status == "Will miss")
            ?? ordered.FirstOrDefault(f => f.Status == "At risk");
        if (problem is null) return (null, []);

        var item = inputs.Items.Single(i => i.Id == problem.ItemId);
        var stream = problem.HeldUpBy!;
        var candidates = new List<(string, Change)> { ($"Hire one {stream} engineer to start in sprint {Forecaster.EarliestHireSprint}", new("hire", Stream: stream)) };
        foreach (var donor in Forecaster.Streams.Where(s => s != stream))
        {
            var engineer = inputs.Engineers.FirstOrDefault(e => e.Stream == donor && plan.Transfers.All(t => t.EngineerId != e.Id));
            if (engineer is not null)
                candidates.Add(($"Move {engineer.Name} from {donor} to {stream}", new("move", Stream: stream, EngineerId: engineer.Id)));
        }
        if (plan.Order.IndexOf(item.Id) > 0) candidates.Add(($"Put \"{item.Name}\" first", new("top", ItemId: item.Id)));
        foreach (var other in inputs.Items.Where(i => !i.Promised && !plan.Deferred.Contains(i.Id) && i.Points.GetValueOrDefault(stream) > 0))
            candidates.Add(($"Defer \"{other.Name}\"", new("defer", ItemId: other.Id)));

        var options = new List<(double Score, Option Option)>();
        foreach (var (label, change) in candidates)
        {
            var after = Forecaster.Run(inputs, Apply(inputs, plan, change));
            var better = new List<string>();
            var worse = new List<string>();
            double score = 0;
            var helps = false;
            foreach (var was in now.Items)
            {
                var isNow = after.Items.Single(f => f.ItemId == was.ItemId);
                var other = inputs.Items.Single(i => i.Id == was.ItemId);
                var delta = Rank(was.Status) - Rank(isNow.Status);
                score += delta * (other.Promised ? 2 : 1);
                if (was.ItemId == item.Id) helps = delta > 0 && isNow.Status != "Deferred" || delta == 0 && isNow.TypicalSprint < was.TypicalSprint;
                if (delta != 0) (delta > 0 ? better : worse).Add($"{other.Name}: {isNow.Status.ToLowerInvariant()}");
                else if (was.ItemId == item.Id && isNow.TypicalSprint < was.TypicalSprint)
                {
                    score += 0.5;
                    better.Add($"{other.Name}: {was.TypicalSprint - isNow.TypicalSprint} sprint(s) sooner, still {isNow.Status.ToLowerInvariant()}");
                }
            }
            if (helps)
                options.Add((score, new(label, change, after.OnTrack, after.AtRisk, after.Misses, better, worse)));
        }
        return (item.Name, options.OrderByDescending(o => o.Score).ThenBy(o => o.Option.Worse.Count).Take(4).Select(o => o.Option).ToList());
    }

    static int Rank(string status) => status switch { "On track" => 0, "At risk" => 1, "Will miss" => 2, _ => 3 };
}
