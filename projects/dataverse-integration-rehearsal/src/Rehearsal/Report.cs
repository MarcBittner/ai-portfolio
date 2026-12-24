using System.Globalization;
using System.Text;

namespace Rehearsal;

public sealed record Finding(string Id, string Title, string Why, int? Key);
public sealed record Verdict(bool Passes, string Headline, string Summary, List<Finding> Findings, List<Cap> Caps, double NeededPerSecond, string Bottleneck, double Days, Outcome Outcome);

public static class Report
{
    public static string Clock(Job j, double minute)
    {
        var total = (int)Math.Round(TimeOnly.Parse(j.StartsAt, CultureInfo.InvariantCulture).ToTimeSpan().TotalMinutes + minute);
        var days = (int)(minute / 1440);
        return $"{total / 60 % 24:00}:{total % 60:00}" + (days == 0 ? "" : days == 1 ? ", a day later" : $", {days} days later");
    }

    static string Deadline(Job j) => j.ArriveOverMinutes > 0
        ? $"within {j.DeadlineMinutes:0.#} minutes of being made" : $"by {Clock(j, j.DeadlineMinutes)}";

    public static Verdict Judge(Job j, Design d, Assumptions a, Outcome o)
    {
        var findings = Limits.Breaks(d, j).Select(b => new Finding("rule", b, "Agree it with the client first, or choose another way.", null)).ToList();
        if (o.Missing > 0)
            findings.Add(new("missing", $"{o.Missing:N0} records never get their latest change",
                o.MissingWhy is null ? "They were still waiting when the rehearsal stopped after 72 hours." : $"Left behind because: {o.MissingWhy}.", o.MissingKey));
        if (o.Duplicates > 0)
            findings.Add(new("duplicate", $"{o.Duplicates:N0} duplicate {j.Table} records",
                "Either a create went through but its reply was lost, and the next try created the record again. Or two workers looked at the same moment, found nothing, and both created it.", o.DuplicateKey));
        if (o.Stale > 0)
            findings.Add(new("stale", $"{o.Stale:N0} records hold an old value",
                "An older change reached Dataverse after the newer one and overwrote it. No error is raised.", o.StaleKey));
        if (o.Late > 0)
            findings.Add(new("late", $"{o.Late:N0} records are up to date too late",
                $"They had to be in Dataverse {Deadline(j)}. The slowest took {o.WorstDelayMinutes:N0} minutes.", o.LateKey));

        var passes = o.Passes && findings.Count == 0;
        var ask = $"{j.Changes:N0} changes must be in Dataverse {Deadline(j)}.";
        var got = o.Records == 0 ? "This design writes nothing."
            : o.Finished ? $"This design writes its last row at {Clock(j, o.FinishedMinute)}{(passes ? Spare(j, o) : "")}." : "This design is still not done after 72 hours.";
        var caps = Limits.Caps(d, j, a);
        return new(passes, passes ? "This design holds" : "Do not sign off this design", $"{ask} {got}", findings, caps,
            j.Changes / Limits.Window(j), Bottleneck(j, d, a, caps), Limits.Days(d, a), o);
    }

    static string Spare(Job j, Outcome o) => j.ArriveOverMinutes > 0
        ? $" and the slowest change took {o.WorstDelayMinutes:0.#} minutes" : $", {Minutes(j.DeadlineMinutes - o.WorstDelayMinutes)} minutes to spare";

    static string Minutes(double m) => m < 10 ? $"{Math.Floor(m * 10) / 10:0.#}" : $"{Math.Floor(m):N0}";

    static string Bottleneck(Job j, Design d, Assumptions a, List<Cap> caps)
    {
        var lowest = caps.MinBy(c => c.RowsPerSecond)!;
        switch (lowest.Id)
        {
            case "execution":
                var row = Limits.ServerMs(d, j, a, d.RowsPerRequest);
                var logic = d.Logic == Logic.AfterLoad ? 0 : row - Limits.ServerMs(d with { Logic = Logic.AfterLoad }, j, a, d.RowsPerRequest);
                var share = 100 * logic / row;
                return share >= 50
                    ? $"Execution time sets the speed, and {share:0}% of each save is your plug-in. More workers only bring more 429s."
                    : "Execution time sets the speed. More workers only bring more 429s.";
            case "requests": return d.RowsPerRequest > 1 ? "The request count sets the speed." : "The request count sets the speed. Fewer requests per row would help, more workers would not.";
            case "concurrency": return "The number of calls at once sets the speed. Fewer workers or shorter calls would help.";
            case "allowance" when j.Changes <= Limits.FlowRowsPerDay(d, a):
                return $"The flow stays inside its daily request allowance: {j.Changes:N0} of {Limits.FlowRowsPerDay(d, a):N0} rows.";
            case "allowance": return "The daily request allowance of the flow sets the speed. No amount of parallel runs changes that.";
            default:
                var next = caps.Where(c => c.Id != "workers").MinBy(c => c.RowsPerSecond)!;
                return next.RowsPerSecond < lowest.RowsPerSecond * 1.25
                    ? $"The number of parallel workers sets the speed, just under the limit on {next.Name.ToLowerInvariant()}. More workers would bring 429s."
                    : "The number of parallel workers sets the speed. The platform has room for more.";
        }
    }

    public static string Describe(Design d) => string.Join(", ", new[]
    {
        d.Route == Route.Flow ? "cloud flow" : "Service Bus queue and a C# worker",
        d.Write switch
        {
            Write.LookupThenWrite => "look up, then create or update",
            Write.Upsert => "upsert by alternate key",
            _ => $"UpsertMultiple by alternate key, {d.BatchSize} rows a call",
        },
        $"{d.Parallel} in parallel",
        d.AppUsers == 1 ? "1 application user" : $"{d.AppUsers} application users",
        d.Logic switch { Logic.InSave => "plug-in logic in every save", Logic.BulkPlugin => "plug-in rewritten for bulk", _ => "plug-in logic after the load" },
        d.Lanes ? "one lane per record" : "no fixed order",
        d.Throttle == Throttle.HonourRetryAfter ? "waits as Retry-After says" : "4 tries, 5 seconds apart",
        d.FailedRows == FailedRows.SplitAndReplay ? "failed rows are split out and replayed" : "failed calls are parked for a person",
    });

    public static string Result(Outcome o)
    {
        var bad = new List<string>();
        if (o.Missing > 0) bad.Add($"{o.Missing:N0} records without their latest change{(o.Finished ? "" : " after 72 hours")}");
        if (o.Duplicates > 0) bad.Add($"{o.Duplicates:N0} duplicates");
        if (o.Stale > 0) bad.Add($"{o.Stale:N0} overwritten by an old value");
        if (o.Late > 0) bad.Add($"{o.Late:N0} too late");
        return bad.Count == 0 ? $"still passes, calls refused: {o.Throttled:N0}" : string.Join(", ", bad);
    }

    public static string DecisionRecord(Job j, Design d, Assumptions a, Verdict v, List<Part> parts)
    {
        var o = v.Outcome;
        var s = new StringBuilder();
        void L(string line = "") => s.Append(line).Append('\n');
        L($"# Decision record: {j.Name}");
        L();
        L(v.Passes ? "Status: proposed. The rehearsal passes." : "Status: not ready. The rehearsal fails, see Result.");
        L();
        L("## Context");
        L();
        L($"- {j.Changes:N0} changes to `{j.Table}`, {j.ChangedTwice:N0} of them a second change to the same record.");
        L(j.ArriveOverMinutes > 0
            ? $"- Changes are made over {j.ArriveOverMinutes:0.#} minutes from {j.StartsAt} and must be in Dataverse {Deadline(j)}."
            : $"- The full set waits at {j.StartsAt} and must be in Dataverse {Deadline(j)}.");
        L($"- Synchronous plug-ins take {j.LogicMsPerRow:0.#} ms per row. That logic {(j.LogicCanWait ? "may run after the load" : "must run with the save")}.");
        L($"- The client allows {j.AllowedAppUsers} application user{(j.AllowedAppUsers == 1 ? "" : "s")} for this integration.");
        L($"- Needed speed: {v.NeededPerSecond:0.#} rows a second.");
        L();
        L("## Decision");
        L();
        L($"{char.ToUpperInvariant(Describe(d)[0])}{Describe(d)[1..]}.");
        L();
        L($"Build estimate: {v.Days:0.#} days.");
        L();
        L("## Result of the rehearsal");
        L();
        L($"- Last row written at {Clock(j, o.FinishedMinute)}. Slowest change: {o.WorstDelayMinutes:0.#} minutes.");
        L($"- {o.Requests:N0} requests accepted, {o.Throttled:N0} refused with 429.");
        L($"- Records: {o.Missing:N0} without their latest change, {o.Duplicates:N0} duplicates, {o.Stale:N0} overwritten by an old value, {o.Late:N0} too late.");
        foreach (var f in v.Findings) L($"- **{f.Title}.** {f.Why}");
        if (o.LogicStillToRun > 0) L($"- The plug-in logic still has to run for {o.LogicStillToRun:N0} written rows. The catch-up job is part of this design, its run time is not rehearsed.");
        L();
        L("| What limits the speed | Rows a second | From |");
        L("|---|---|---|");
        foreach (var c in v.Caps) L($"| {c.Name} | {c.RowsPerSecond:0.##} | {c.Working} |");
        L();
        L(v.Bottleneck);
        L();
        L("## Alternatives rehearsed");
        L();
        L("| Part of the design | Instead | Result on the same job |");
        L("|---|---|---|");
        foreach (var p in parts) L($"| {p.Name} | {p.Without} | {Result(p.Outcome)} |");
        L();
        L("## Rehearsed with");
        L();
        L(j.LostReplyEvery > 0 ? $"- One lost reply in every {j.LostReplyEvery:N0} writes." : "- No lost replies.");
        L(j.OutageMinutes > 0 ? $"- Dataverse out of reach for {j.OutageMinutes:0.#} minutes at {Clock(j, j.OutageAtMinute)}." : "- No outage.");
        L(j.EarlyRows > 0 ? $"- {j.EarlyRows:N0} rows that arrive {j.ParentDelayMinutes:0.#} minutes before their parent record." : "- No rows ahead of their parent record.");
        L();
        L("## Assumptions to confirm");
        L();
        L($"- Limits per application user in 5 minutes: {a.RequestsPerWindow:N0} requests, {a.ExecSecondsPerWindow / 60:0.#} minutes of execution time, {a.ConcurrentRequests} calls at once. Planned for one web server.");
        L($"- Server time: {a.RequestMs:0.#} ms per request, {a.SingleRowMs:0.#} ms per single row, {a.BulkRowMs:0.#} ms per row in bulk. Measure these in a sandbox.");
        if (d.Logic == Logic.BulkPlugin) L($"- The rewritten plug-in needs {a.BulkLogicPercent:0.#}% of today's time per row. Prove this first: the design rests on it.");
        L();
        L("## Runbook");
        L();
        L(d.Throttle == Throttle.HonourRetryAfter
            ? "- 429 in the log: no action. The worker waits for the time in Retry-After."
            : "- 429 in the log: check the parked rows. The worker gives up after 4 tries.");
        L(d.Write == Write.LookupThenWrite
            ? "- Timeout on a create: look for a duplicate before sending it again."
            : d.Lanes ? "- Timeout on a write: send it again. The alternate key updates the same record, so no duplicate appears."
            : "- Timeout on a write: send it again. The alternate key prevents a duplicate, but the repeat can overwrite a newer change.");
        L(d.FailedRows == FailedRows.SplitAndReplay
            ? $"- Parked rows are replayed every {a.ReplayEveryMinutes:0.#} minutes, up to 12 times. A row still parked after that needs a person."
            : "- Parked calls stay parked. A person must fix the cause and send them again.");
        L(d.Lanes
            ? "- Before a replay by hand, check that no newer change to the record has been written."
            : "- Changes to one record can overtake each other. After an outage, compare the last changes with the source.");
        return s.ToString();
    }
}
