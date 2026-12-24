using System.Globalization;

namespace Rehearsal.Api;

/// <summary>Turns what the rehearsal saw into a decision. Pure: no database, no clock.</summary>
public static class Judge
{
    const string Exclusive = "AccessExclusiveLock";

    public static void Decide(Result r, Options o, string oldVersion, string newVersion)
    {
        foreach (var s in r.Steps) s.EstimatedSeconds = s.Work.Sum(w => Seconds(w, o));
        r.TotalSeconds = r.Steps.Sum(s => s.EstimatedSeconds);
        r.FirstAfterStep = r.Steps.FirstOrDefault(s => s.AfterRollout)?.Index;
        r.NoWayBackAt = r.Steps.FirstOrDefault(s => s.HidesNewWrites || s.Old.Any(q => !q.Ok))?.Index;
        var rolling = o.Mode == Options.Rolling;

        foreach (var s in r.Steps.Where(s => s.Error is not null))
            r.Findings.Add(new("error", s.Index, null, $"Step {s.Index} fails and the script stops", s.Error!,
                "Fix the statement. Nothing after it was run."));

        if (rolling)
        {
            foreach (var unit in r.Steps.GroupBy(s => s.Unit)) Waiting(r, o, [.. unit]);
            OldVersion(r, oldVersion);
        }
        else if (r.TotalSeconds > o.WindowMinutes * 60)
        {
            r.Findings.Add(new("window", null, null, "The script does not fit in the maintenance window",
                $"It needs about {Time(r.TotalSeconds)} and the window is {Time(o.WindowMinutes * 60)}.",
                "Ask for a longer window, or change to a rolling release and use the safe plan."));
        }

        NewVersion(r, newVersion);
        Values(r, oldVersion, newVersion);
        if (r.NotCompared.Count > 0 && r.Compared == 0)
            r.Findings.Add(new("not_proven", null, null, $"The data of {oldVersion} and {newVersion} was not compared",
                "No read of the two versions could be matched, so lost data would not show.",
                $"Give a read of {newVersion} the same name and column aliases as in {oldVersion}, and let it return a row."));

        foreach (var s in r.Steps)
            foreach (var w in s.Work.Where(w => w.RehearsalRows == 0 && o.Rows.GetValueOrDefault(w.Table) > 0))
                r.Findings.Add(new("not_proven", s.Index, null, $"{w.Table} is empty in the rehearsal",
                    "Without rows, a full read or a rewrite of this table cannot be seen.",
                    $"Add an INSERT for {w.Table} to Current tables."));
    }

    static double Seconds(TableWork w, Options o)
    {
        if (w.RehearsalRows == 0) return 0;
        var scale = (double)o.Rows.GetValueOrDefault(w.Table, w.RehearsalRows) / w.RehearsalRows;
        return w.Written > 0 ? w.Written * scale / o.WriteRowsPerSecond : w.Read * scale / o.ScanRowsPerSecond;
    }

    static void Waiting(Result r, Options o, List<Step> unit)
    {
        // PostgreSQL keeps every lock until COMMIT, so a query waits from the step that first
        // blocked it to the end of the transaction, not just for that step.
        double worst = 0;
        Step? first = null;
        foreach (var query in unit.SelectMany(s => s.Blocked).Distinct())
        {
            var from = unit.First(s => s.Blocked.Contains(query));
            var wait = unit.Where(s => s.Index >= from.Index).Sum(s => s.EstimatedSeconds);
            if (first is null || wait > worst) (worst, first) = (wait, from);
        }
        // The sample queries may not touch the changed rows, but somebody's write will.
        var rowsOnly = false;
        foreach (var s in unit.Where(s => s.LocksRows))
        {
            var hold = unit.Where(x => x.Index >= s.Index).Sum(x => x.EstimatedSeconds);
            if (hold > worst) (worst, first, rowsOnly) = (hold, s, true);
        }
        foreach (var s in unit.Where(s => s.BatchRows > 0))
        {
            var hold = s.BatchRows / o.WriteRowsPerSecond;
            if (hold > worst) (worst, first) = (hold, s);
        }
        r.WorstBlockSeconds = Math.Max(r.WorstBlockSeconds, worst);

        if (first is not null && worst > o.MaxBlockSeconds)
        {
            var last = unit[^1];
            var range = first == last ? $"step {first.Index}" : $"steps {first.Index} to {last.Index}";
            var names = first.BatchRows > 0 ? "Writes to rows in the batch" : string.Join(", ", unit.SelectMany(s => s.Blocked).Distinct());
            var slowest = unit.Where(s => s.Index >= first.Index).MaxBy(s => s.EstimatedSeconds)!;
            var detail = first.BatchRows > 0
                ? $"One batch changes {first.BatchRows:N0} rows before it commits."
                : first == last
                    ? $"The lock is held while the statement works through the table."
                    : $"One transaction holds the lock from step {first.Index} until COMMIT. Step {slowest.Index} alone takes about {Time(slowest.EstimatedSeconds)}.";
            r.Findings.Add(new("blocked", first.Index, last.Index, $"People wait about {Time(worst)} during {range}",
                (rowsOnly ? "Writes to the changed rows wait: they stay locked until COMMIT." : $"{names}: blocked in the rehearsal. {detail}") + $" Your limit is {Time(o.MaxBlockSeconds)}.",
                "Build the index CONCURRENTLY, validate constraints separately, backfill in batches, and commit after each step."));
        }

        foreach (var s in unit.Where(s => s.Locks.Any(l => l.Mode == Exclusive)))
            r.WorstQueueSeconds = Math.Max(r.WorstQueueSeconds, QueueSeconds(s, o));
        var queue = unit.FirstOrDefault(s => s.Locks.Any(l => l.Mode == Exclusive) && QueueSeconds(s, o) > o.MaxBlockSeconds);
        if (queue is not null)
            r.Findings.Add(new("queue", queue.Index, null, $"A running report can turn step {queue.Index} into a {Time(QueueSeconds(queue, o))} stop",
                $"The step needs the table to itself. It waits for a report of up to {Time(o.LongestQuerySeconds)}, and every new query lines up behind it. "
                + (queue.LockTimeoutSeconds == 0 ? "No lock_timeout is set." : $"lock_timeout is {Time(queue.LockTimeoutSeconds)}."),
                $"SET lock_timeout to {Time(o.MaxBlockSeconds)} or less and run the step again if it gives up."));

        foreach (var s in unit.Where(s => s.Concurrent && s.LockTimeoutSeconds > 0 && s.LockTimeoutSeconds < o.LongestQuerySeconds))
            r.Findings.Add(new("index_timeout", s.Index, null, $"Step {s.Index} can leave an INVALID index behind",
                $"A concurrent step waits for older transactions to finish. With lock_timeout at {Time(s.LockTimeoutSeconds)} and a report of {Time(o.LongestQuerySeconds)}, it is cancelled halfway.",
                "SET lock_timeout = 0 for this step. It does not block anyone while it waits."));
    }

    static double QueueSeconds(Step s, Options o) =>
        s.LockTimeoutSeconds == 0 ? o.LongestQuerySeconds : Math.Min(o.LongestQuerySeconds, s.LockTimeoutSeconds);

    static void OldVersion(Result r, string version)
    {
        var known = new HashSet<string>();
        foreach (var s in r.Steps.Where(s => !s.AfterRollout && s.Error is null))
        {
            var broken = s.Old.Where(q => !q.Ok && known.Add(q.Query)).ToList();
            if (broken.Count == 0) continue;
            r.Findings.Add(new("old_breaks", s.Index, null,
                $"{version} breaks at step {s.Index} while people are still using it",
                string.Join("\n", broken.Select(q => $"{q.Query}: {q.Error}")),
                $"Keep the old shape until {version} is gone, and move the breaking part to a later phase. This also keeps the way back open."));
        }
    }

    static void NewVersion(Result r, string version)
    {
        if (r.Steps.Any(s => s.Error is not null)) return;
        var start = r.Steps.LastOrDefault(s => !s.AfterRollout);
        var known = new HashSet<string>();
        foreach (var s in r.Steps.Where(s => s == start || s.AfterRollout))
        {
            var broken = s.New.Where(q => !q.Ok && known.Add(q.Query)).ToList();
            if (broken.Count > 0)
                r.Findings.Add(new("new_breaks", s.Index, null, $"{version} does not work after step {s.Index}",
                    string.Join("\n", broken.Select(q => $"{q.Query}: {q.Error}")),
                    $"The script and the queries of {version} do not match. Change one of them."));
        }
    }

    static void Values(Result r, string oldVersion, string newVersion)
    {
        if (r.Mismatches.Count == 0) return;
        var at = r.Steps.LastOrDefault(s => !s.AfterRollout)?.Index;
        var lines = r.Mismatches.Take(4).Select(m =>
            (m.Write is null ? "Before anyone writes" : $"After \"{m.Write}\" by {m.WrittenBy}")
            + $", \"{m.Read}\" shows {m.Column} = {m.OldValue ?? "NULL"} in {oldVersion} and {m.NewValue ?? "NULL"} in {newVersion}.");
        r.Findings.Add(new("lost", at, null, $"No error, but {oldVersion} and {newVersion} show different data",
            string.Join("\n", lines),
            "Keep both columns in step with a trigger until the old version is gone, and backfill the rows that exist."));
    }

    public static string Time(double seconds)
    {
        var c = CultureInfo.InvariantCulture;
        return seconds switch
        {
            < 0.05 => "0 s",
            < 10 => seconds.ToString("0.#", c) + " s",
            < 120 => seconds.ToString("0", c) + " s",
            < 7200 => (seconds / 60).ToString("0.#", c) + " min",
            _ => (seconds / 3600).ToString("0.#", c) + " h",
        };
    }
}
