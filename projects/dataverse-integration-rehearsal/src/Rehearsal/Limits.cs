namespace Rehearsal;

public sealed record Cap(string Id, string Name, double RowsPerSecond, string Working);

public static class Limits
{
    public const double WindowSeconds = 300;

    /// <summary>Server time of one write request that carries this many rows.</summary>
    public static double ServerMs(Design d, Job j, Assumptions a, int rows)
    {
        var row = d.Write == Write.UpsertMultiple ? a.BulkRowMs : a.SingleRowMs;
        var logic = d.Logic switch
        {
            Logic.InSave => rows * j.LogicMsPerRow,
            // Set-based logic still has to run once, so a call with one row saves nothing.
            Logic.BulkPlugin => Math.Max(j.LogicMsPerRow, rows * j.LogicMsPerRow * a.BulkLogicPercent / 100),
            _ => 0,
        };
        return a.RequestMs + rows * row + logic;
    }

    /// <summary>Time one worker needs for one full call, a lookup before it included.</summary>
    public static double TripSeconds(Design d, Job j, Assumptions a) =>
        (ServerMs(d, j, a, d.RowsPerRequest) + a.NetworkMs
            + (d.Write == Write.LookupThenWrite ? a.RequestMs + a.LookupMs + a.NetworkMs : 0)
            + (d.Route == Route.Flow ? a.FlowOverheadMs : 0)) / 1000;

    public static List<Cap> Caps(Design d, Job j, Assumptions a)
    {
        var rows = d.RowsPerRequest;
        var lookup = d.Write == Write.LookupThenWrite;
        var server = ServerMs(d, j, a, rows) + (lookup ? a.RequestMs + a.LookupMs : 0);
        var requests = lookup ? 2 : 1;
        var trip = TripSeconds(d, j, a) * 1000;
        var perSecond = 1000.0 / trip * rows;
        List<Cap> caps =
        [
            new("requests", "Requests", d.AppUsers * a.RequestsPerWindow / WindowSeconds / requests * rows,
                $"{a.RequestsPerWindow:N0} requests per 5 min, {(lookup ? "2 per row" : rows == 1 ? "1 per row" : $"1 per {rows} rows")}{Users(d)}"),
            new("execution", "Execution time", d.AppUsers * a.ExecSecondsPerWindow / WindowSeconds / (server / 1000) * rows,
                $"{a.ExecSecondsPerWindow / 60:0.#} min of server time per 5 min, {server / rows:0} ms per row{Users(d)}"),
            new("concurrency", "Calls at once", d.AppUsers * a.ConcurrentRequests * perSecond,
                $"{a.ConcurrentRequests} calls at once{Users(d)}"),
            new("workers", d.Route == Route.Flow ? "Flow runs" : "Your workers", d.Parallel * perSecond,
                $"{d.Parallel} in parallel, {trip / rows:0} ms per row each"),
        ];
        if (d.Route == Route.Flow)
        {
            var daily = FlowRowsPerDay(d, a);
            caps.Add(new("allowance", "Daily allowance", daily / Math.Min(86400, Window(j)),
                $"{a.FlowRequestsPerDay:N0} Power Platform requests a day, {(lookup ? a.FlowActionsPerRow + 1 : a.FlowActionsPerRow)} per row: {daily:N0} rows, spread over this job"));
        }
        return caps;
    }

    /// <summary>Seconds in which the job's rows have to go through.</summary>
    public static double Window(Job j) => 60 * (j.ArriveOverMinutes > 0 ? j.ArriveOverMinutes : j.DeadlineMinutes);

    public static double FlowRowsPerDay(Design d, Assumptions a) =>
        Math.Floor(a.FlowRequestsPerDay / (double)(a.FlowActionsPerRow + (d.Write == Write.LookupThenWrite ? 1 : 0)));

    static string Users(Design d) => d.AppUsers > 1 ? $", x {d.AppUsers} users" : "";

    public static double Days(Design d, Assumptions a) =>
        (d.Route == Route.Flow ? a.DaysFlow : a.DaysWorker)
        + (d.Write == Write.LookupThenWrite ? 0 : a.DaysAlternateKey)
        + (d.Write == Write.UpsertMultiple ? a.DaysBulkWrite : 0)
        + (d.Lanes ? a.DaysLanes : 0)
        + (d.FailedRows == FailedRows.SplitAndReplay ? a.DaysSplitReplay : 0)
        + (d.Logic == Logic.BulkPlugin ? a.DaysBulkPlugin : d.Logic == Logic.AfterLoad ? a.DaysCatchUp : 0)
        + (d.AppUsers - 1) * a.DaysPerExtraUser;

    /// <summary>Client rules the design breaks, whatever the run shows.</summary>
    public static List<string> Breaks(Design d, Job j)
    {
        var list = new List<string>();
        if (d.AppUsers > j.AllowedAppUsers)
            list.Add($"Uses {d.AppUsers} application users. The client allows {j.AllowedAppUsers}.");
        if (d.Logic == Logic.AfterLoad && !j.LogicCanWait && j.LogicMsPerRow > 0)
            list.Add("Bypasses the plug-in logic during the load. The client says that logic cannot wait.");
        return list;
    }

    /// <summary>Combinations this model does not offer.</summary>
    public static string? Impossible(Design d)
    {
        if (d.Route == Route.Flow)
        {
            if (d.Write == Write.UpsertMultiple) return "The cloud flow here writes one row per action. Choose the worker for UpsertMultiple.";
            if (d.Lanes) return "Lanes need the queue worker. The cloud flow here runs without sessions.";
            if (d.Logic == Logic.AfterLoad) return "Bypassing plug-in logic needs the queue worker, which can send the bypass parameter.";
            if (d.AppUsers > 1) return "The cloud flow here runs on one connection. Choose the worker for more application users.";
            if (d.Parallel > 50) return "Apply to each runs at most 50 in parallel.";
        }
        if (d.Logic == Logic.BulkPlugin && d.Write != Write.UpsertMultiple)
            return "A plug-in rewritten for bulk only helps with UpsertMultiple.";
        return null;
    }
}
