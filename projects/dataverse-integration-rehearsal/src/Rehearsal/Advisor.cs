namespace Rehearsal;

public sealed record Unlock(string Change, Job Job, Design Design, double Days);
public sealed record Part(string Id, string Name, string Without, bool StillPasses, Outcome Outcome);
public sealed record Advice(Design? Design, double Days, Outcome? Outcome, List<Part> Parts, List<Unlock> Unlocks, int Considered, int Rehearsed);

public static class Advisor
{
    static readonly int[] WorkerSteps = [4, 8, 16, 24, 32, 48, 96, 144, 192];
    static readonly int[] FlowSteps = [10, 25, 50];
    static readonly int[] Batches = [100, 50, 200, 25, 10];

    public static Advice Advise(Job j, Assumptions a, CancellationToken cancel = default)
    {
        var (design, considered, rehearsed) = Cheapest(j, a, cancel);
        var days = design is null ? 0 : Limits.Days(design, a);
        var outcome = design is null ? null : Simulator.Run(j, design, a, cancel: cancel);
        var parts = design is null ? [] : Parts(j, design, a, cancel);
        return new(design, days, outcome, parts, Unlocks(j, a, design is null ? double.PositiveInfinity : days, cancel), considered, rehearsed);
    }

    static (Design?, int, int) Cheapest(Job j, Assumptions a, CancellationToken cancel)
    {
        int considered = 0, rehearsed = 0;
        var shapes = Shapes(j).OrderBy(d => Limits.Days(d, a)).ThenBy(d => d.AppUsers).ToList();
        foreach (var shape in shapes)
        {
            considered++;
            foreach (var d in Sized(shape, j, a))
            {
                rehearsed++;
                if (Simulator.Run(j, d, a, stopAtFirstFailure: true, cancel: cancel).Passes) return (d, considered, rehearsed);
            }
        }
        return (null, considered, rehearsed);
    }

    // Waiting as Retry-After says costs nothing to build, so no shape here ignores it.
    static IEnumerable<Design> Shapes(Job j)
    {
        foreach (var route in Enum.GetValues<Route>())
        foreach (var write in Enum.GetValues<Write>())
        foreach (var logic in Enum.GetValues<Logic>())
        foreach (var lanes in new[] { false, true })
        foreach (var failed in Enum.GetValues<FailedRows>())
            for (var users = 1; users <= j.AllowedAppUsers; users++)
            {
                var d = new Design { Route = route, Write = write, Logic = logic, Lanes = lanes, FailedRows = failed, AppUsers = users };
                if (Limits.Impossible(d) is null && Limits.Breaks(d, j).Count == 0) yield return d;
            }
    }

    /// <summary>The smallest sizes that the limits say are fast enough. The run then has the last word.</summary>
    static IEnumerable<Design> Sized(Design shape, Job j, Assumptions a)
    {
        var batch = shape.Write == Write.UpsertMultiple
            ? Batches.FirstOrDefault(b => Limits.ServerMs(shape with { BatchSize = b }, j, a, b) < a.SaveTimeoutSeconds * 1000 * 0.8)
            : 1;
        if (batch == 0) yield break;
        var needed = j.Changes / (60 * (j.ArriveOverMinutes > 0 ? j.ArriveOverMinutes : j.DeadlineMinutes));
        var found = 0;
        foreach (var parallel in shape.Route == Route.Flow ? FlowSteps : WorkerSteps)
        {
            var d = shape with { BatchSize = batch, Parallel = parallel };
            if (parallel > a.ConcurrentRequests * d.AppUsers) yield break;
            var caps = Limits.Caps(d, j, a);
            if (caps.Any(c => c.Id is "requests" or "execution" && c.RowsPerSecond < needed)) yield break;
            if (caps.Any(c => c.Id == "allowance") && j.Changes > a.FlowRequestsPerDay / a.FlowActionsPerRow) yield break;
            if (caps.Single(c => c.Id == "workers").RowsPerSecond < needed * 1.15) continue;
            yield return d;
            if (++found == 2) yield break;
        }
    }

    public static List<Part> Parts(Job j, Design d, Assumptions a, CancellationToken cancel)
    {
        var list = new List<Part>();
        void Try(string id, string name, string without, Design other)
        {
            var o = Simulator.Run(j, other, a, cancel: cancel);
            list.Add(new(id, name, without, o.Passes, o));
        }
        if (d.Route == Route.Worker)
            Try("route", "Queue and worker", "a cloud flow, one row per action",
                new Design { Route = Route.Flow, Write = Write.Upsert, Parallel = 50, FailedRows = d.FailedRows });
        if (d.Write != Write.LookupThenWrite)
            Try("key", "Upsert by alternate key", d.Write == Write.UpsertMultiple ? "look up, then create or update, row by row" : "look the record up, then create or update",
                d with { Write = Write.LookupThenWrite, BatchSize = 1, Logic = d.Logic == Logic.BulkPlugin ? Logic.InSave : d.Logic });
        if (d.Write == Write.UpsertMultiple)
            Try("bulk", $"UpsertMultiple, {d.BatchSize} rows a call", d.Logic == Logic.BulkPlugin ? "one row per call, plug-in as it is" : "one row per call",
                d with { Write = Write.Upsert, BatchSize = 1, Logic = d.Logic == Logic.BulkPlugin ? Logic.InSave : d.Logic });
        if (d.Logic == Logic.BulkPlugin) Try("logic", "Plug-in rewritten for bulk", "the plug-in as it is, row by row", d with { Logic = Logic.InSave });
        if (d.Logic == Logic.AfterLoad) Try("logic", "Plug-in logic after the load", "the plug-in inside every save", d with { Logic = Logic.InSave });
        if (d.AppUsers > 1) Try("users", $"{d.AppUsers} application users", $"{d.AppUsers - 1}", d with { AppUsers = d.AppUsers - 1 });
        if (d.Lanes) Try("lanes", "One lane per record", "any worker takes any change", d with { Lanes = false });
        if (d.FailedRows == FailedRows.SplitAndReplay)
            Try("split", "Split, park and replay", "park the whole failed call for a person", d with { FailedRows = FailedRows.Park });
        Try("throttle", "Wait as Retry-After says (free to build)", "4 tries, 5 seconds apart", d with { Throttle = Throttle.FixedRetries });
        return list;
    }

    static List<Unlock> Unlocks(Job j, Assumptions a, double days, CancellationToken cancel)
    {
        var list = new List<Unlock>();
        bool Try(string change, Job other)
        {
            var (d, _, _) = Cheapest(other, a, cancel);
            if (d is null || Limits.Days(d, a) >= days) return false;
            list.Add(new(change, other, d, Limits.Days(d, a)));
            return true;
        }
        if (!j.LogicCanWait && j.LogicMsPerRow > 0) Try("The plug-in logic may run after the load", j with { LogicCanWait = true });
        for (var users = j.AllowedAppUsers + 1; users <= Math.Min(4, j.AllowedAppUsers + 3); users++)
            if (Try($"{users} application users are allowed", j with { AllowedAppUsers = users })) break;
        foreach (var more in new[] { 1.5, 2, 4 })
            if (Try($"The time allowed grows from {j.DeadlineMinutes:0} to {j.DeadlineMinutes * more:0} minutes", j with { DeadlineMinutes = j.DeadlineMinutes * more })) break;
        if (j.LogicMsPerRow > 0)
            foreach (var part in new[] { 2, 4, 10 })
                if (Try($"The plug-in is cut from {j.LogicMsPerRow:0} to {j.LogicMsPerRow / part:0} ms per row", j with { LogicMsPerRow = j.LogicMsPerRow / part })) break;
        return list;
    }
}
