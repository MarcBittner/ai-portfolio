namespace Planner.Domain;

public static class Forecaster
{
    public static readonly string[] Streams = ["Mobile", "Web", "Server", "Integrations", "Desktop"];
    public const int Horizon = 12;
    public const int EarliestHireSprint = 4;
    const int LookAhead = 40;
    static readonly DateOnly FirstMonday = new(2027, 1, 4);

    public static DateOnly SprintEnd(int sprint) => FirstMonday.AddDays(14 * sprint - 3);

    /// <summary>Points per engineer per sprint over the last six sprints: median, and the second worst as the slow case.</summary>
    public static (double Typical, double Slow) Velocity(IEnumerable<VelocitySample> samples, string stream)
    {
        var v = samples.Where(s => s.Stream == stream).OrderByDescending(s => s.Sprint).Take(6)
            .Select(s => s.Points / s.Engineers).Order().ToList();
        if (v.Count == 0) return (0, 0);
        var median = (v[(v.Count - 1) / 2] + v[v.Count / 2]) / 2;
        return (median, v[Math.Min(1, v.Count - 1)]);
    }

    /// <summary>Full-time engineers a stream has in a sprint. A new hire ramps over three sprints; a moved engineer works at half speed for three.</summary>
    public static double Strength(Inputs inputs, Plan plan, string stream, int sprint)
    {
        double total = 0;
        foreach (var e in inputs.Engineers)
        {
            var move = plan.Transfers.FirstOrDefault(t => t.EngineerId == e.Id);
            if (move is null) total += e.Stream == stream ? 1 : 0;
            else if (move.ToStream == stream) total += sprint <= 3 ? 0.5 : 1;
        }
        foreach (var h in plan.Hires.Where(h => h.Stream == stream && sprint >= h.StartSprint))
            total += Math.Min(1.0, 0.25 * (sprint - h.StartSprint + 1));
        return total;
    }

    public static Forecast Run(Inputs inputs, Plan plan)
    {
        var active = plan.Order.Where(id => !plan.Deferred.Contains(id))
            .Select(id => inputs.Items.Single(i => i.Id == id)).ToList();
        var finish = active.ToDictionary(i => i.Id, _ => (Typical: (int?)0, Slow: (int?)0, Held: (string?)null));
        var loads = new List<StreamLoad>();

        foreach (var stream in Streams)
        {
            var (typical, slow) = Velocity(inputs.Velocity, stream);
            var cumulative = new double[LookAhead + 1];
            var cumulativeSlow = new double[LookAhead + 1];
            for (var s = 1; s <= LookAhead; s++)
            {
                var strength = Strength(inputs, plan, stream, s);
                cumulative[s] = cumulative[s - 1] + strength * typical;
                cumulativeSlow[s] = cumulativeSlow[s - 1] + strength * slow;
            }

            int demand = 0, shortBy = 0;
            int? shortAt = null;
            foreach (var item in active)
            {
                var points = item.Points.GetValueOrDefault(stream);
                if (points == 0) continue;
                demand += points;
                var t = FirstReaching(cumulative, demand);
                var w = FirstReaching(cumulativeSlow, demand);
                var f = finish[item.Id];
                var held = f.Held is null || Later(t, f.Typical) ? stream : f.Held;
                finish[item.Id] = (Latest(f.Typical, t), Latest(f.Slow, w), held);

                var gap = (int)Math.Ceiling(demand - cumulative[item.TargetSprint] - 1e-9);
                if (gap > shortBy) (shortBy, shortAt) = (gap, item.TargetSprint);
            }
            loads.Add(new(stream, Math.Round(typical, 1), Math.Round(slow, 1), demand,
                Math.Round(cumulative[Horizon]), shortBy, shortAt));
        }

        var items = inputs.Items.Select(i =>
        {
            if (!finish.TryGetValue(i.Id, out var f)) return new ItemForecast(i.Id, "Deferred", null, null, null);
            var status = Later(f.Typical, i.TargetSprint) ? "Will miss" : Later(f.Slow, i.TargetSprint) ? "At risk" : "On track";
            return new ItemForecast(i.Id, status, f.Typical, f.Slow, f.Held);
        }).ToList();

        var promisedLate = items.Count(f => f.Status is "Will miss" or "Deferred" && inputs.Items.Single(i => i.Id == f.ItemId).Promised);
        return new(items, loads, items.Count(i => i.Status == "On track"), items.Count(i => i.Status == "At risk"),
            items.Count(i => i.Status == "Will miss"), promisedLate);
    }

    static int? FirstReaching(double[] cumulative, double demand)
    {
        for (var s = 1; s < cumulative.Length; s++)
            if (cumulative[s] + 1e-9 >= demand) return s;
        return null;
    }

    // null means the work does not finish inside the look-ahead, so it sorts last.
    static bool Later(int? a, int? b) => (a ?? int.MaxValue) > (b ?? int.MaxValue);
    static int? Latest(int? a, int? b) => Later(a, b) ? a : b;
}
