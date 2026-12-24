using System.Globalization;
using System.Text.RegularExpressions;

namespace Rehearsal;

public static partial class Check
{
    public const int MostChanges = 300_000;

    [GeneratedRegex("^[a-z][a-z0-9_]{0,60}$")]
    private static partial Regex Table();

    public static bool TableName(string? name) => name is not null && Table().IsMatch(name);

    public static List<string> All(Job j, Design d, Assumptions a)
    {
        var errors = new List<string>();
        void Range(string name, double value, double low, double high)
        {
            if (!(value >= low && value <= high)) errors.Add($"{name} must be between {low:#,0.##} and {high:#,0.##}.");
        }
        if (string.IsNullOrWhiteSpace(j.Name) || j.Name.Length > 100 || j.Name.Any(char.IsControl)) errors.Add("Name needs 1 to 100 characters on one line.");
        if (!TableName(j.Table)) errors.Add("Table must be a logical name such as salesorder.");
        if (!TimeOnly.TryParseExact(j.StartsAt, "HH:mm", CultureInfo.InvariantCulture, DateTimeStyles.None, out _)) errors.Add("Starts at must be a time such as 22:00.");
        Range("Row changes", j.Changes, 1, MostChanges);
        // The next two limits follow from the row changes, so they only make sense once those are right.
        var countable = j.Changes is >= 1 and <= MostChanges;
        if (countable) Range("Second changes to a record", j.ChangedTwice, 0, j.Changes / 2);
        Range("Changes arrive over (minutes)", j.ArriveOverMinutes, 0, 1440);
        Range("Time allowed (minutes)", j.DeadlineMinutes, 1, 2880);
        Range("Plug-in time (ms per row)", j.LogicMsPerRow, 0, 60000);
        Range("Application users allowed", j.AllowedAppUsers, 1, 8);
        if (j.LostReplyEvery != 0) Range("One reply lost in every (writes)", j.LostReplyEvery, 10, 1_000_000);
        Range("Outage starts after (minutes)", j.OutageAtMinute, 0, 2880);
        Range("Outage lasts (minutes)", j.OutageMinutes, 0, 480);
        if (countable) Range("Rows ahead of their parent record", j.EarlyRows, 0, Math.Max(0, (j.Changes - Math.Max(0, j.ChangedTwice)) / 2));
        Range("Parent arrives after (minutes)", j.ParentDelayMinutes, 0, 1440);

        if (d.Write == Write.UpsertMultiple) Range("Rows per call", d.BatchSize, 1, 1000);
        Range("Parallel workers", d.Parallel, 1, 400);
        Range("Application users", d.AppUsers, 1, 8);
        if (Limits.Impossible(d) is { } why) errors.Add(why);

        Range("Requests per 5 minutes", a.RequestsPerWindow, 100, 1_000_000);
        Range("Execution time per 5 minutes (s)", a.ExecSecondsPerWindow, 10, 100_000);
        Range("Calls at once", a.ConcurrentRequests, 1, 1000);
        Range("Longest save (s)", a.SaveTimeoutSeconds, 1, 600);
        Range("Flow requests a day", a.FlowRequestsPerDay, 100, 100_000_000);
        Range("Flow actions per row", a.FlowActionsPerRow, 1, 50);
        Range("Each request (ms)", a.RequestMs, 1, 10000);
        Range("Row written alone (ms)", a.SingleRowMs, 0, 10000);
        Range("Row written in bulk (ms)", a.BulkRowMs, 0, 10000);
        Range("Lookup (ms)", a.LookupMs, 0, 10000);
        Range("Network (ms)", a.NetworkMs, 1, 10000);
        Range("Flow overhead per row (ms)", a.FlowOverheadMs, 0, 60000);
        Range("Bulk plug-in time (%)", a.BulkLogicPercent, 0, 100);
        Range("Reply timeout (s)", a.ReplyTimeoutSeconds, 1, 600);
        Range("Replay every (minutes)", a.ReplayEveryMinutes, 1, 240);
        foreach (var days in new[] { a.DaysFlow, a.DaysWorker, a.DaysAlternateKey, a.DaysBulkWrite, a.DaysLanes, a.DaysSplitReplay, a.DaysBulkPlugin, a.DaysCatchUp, a.DaysPerExtraUser })
            if (!(days >= 0 && days <= 200)) { errors.Add("Build days must be between 0 and 200."); break; }
        return errors;
    }
}
