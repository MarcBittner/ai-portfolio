using FeeChange.Contracts;

namespace FeeChange.Desk;

public sealed record Step(string Id, string Title, string Who, int Days, string How, string[] After, bool Release = false)
{
    public DateOnly Start { get; init; }
    public DateOnly End { get; init; }
}

public sealed record PlanResult(List<Step> Steps, DateOnly Done)
{
    public int Effort => Steps.Sum(s => s.Days);
}

public static class Calendar
{
    private static bool Works(DateOnly d) => d.DayOfWeek is not (DayOfWeek.Saturday or DayOfWeek.Sunday);

    public static DateOnly Next(DateOnly d)
    {
        do d = d.AddDays(1);
        while (!Works(d));
        return d;
    }

    /// <summary>No release in the last three working days of a month or on the first of the next.</summary>
    public static bool Frozen(DateOnly day)
    {
        var first = new DateOnly(day.Year, day.Month, 1);
        while (!Works(first)) first = first.AddDays(1);
        if (day == first) return true;
        var left = 0;
        for (var d = day; d.Month == day.Month; d = d.AddDays(1))
            if (Works(d)) left++;
        return Works(day) && left <= 3;
    }

    /// <summary>Each role is one person. A step starts after what it needs and when that person is free.</summary>
    public static List<Step> Schedule(DateOnly today, List<Step> steps)
    {
        var done = new Dictionary<string, Step>();
        var free = new Dictionary<string, DateOnly>();
        var result = new List<Step>();
        foreach (var step in steps)
        {
            var start = Next(today);
            foreach (var need in step.After)
                if (Next(done[need].End) > start) start = Next(done[need].End);
            if (free.TryGetValue(step.Who, out var from) && from > start) start = from;
            while (step.Release && Frozen(start)) start = Next(start);
            var end = start;
            for (var i = 1; i < step.Days; i++) end = Next(end);
            var placed = step with { Start = start, End = end };
            done[step.Id] = placed;
            free[step.Who] = Next(end);
            result.Add(placed);
        }
        return result;
    }
}

public static class Planner
{
    private const string Dev = "Developer", Test = "Tester", Ops = "Operations", Business = "Business, for acceptance";

    public static PlanResult Build(Release next, Impact impact, RunResult run, DateOnly today)
    {
        var now = Release.Current;
        var newCode = next.Reasons.Labels.Count > now.Reasons.Labels.Count;
        var newLoader = !next.Loader.Codes.SequenceEqual(now.Loader.Codes)
            || !next.Loader.LineLengths.SequenceEqual(now.Loader.LineLengths);
        var columns = impact.ChangedColumns.Count + impact.AddedColumns.Count;
        var programs = impact.Touched.Count;
        var cases = run.Cases.Count;
        var steps = new List<Step>();
        var build = new List<string> { "spec" };

        steps.Add(new("spec", "Write the specification and agree the rule", Dev, newCode ? 2 : 1,
            newCode ? "1 day, and 1 more to agree the new code with the business" : "1 day; no new code to agree", []));
        if (columns > 0)
        {
            steps.Add(new("database", "Change the database", Dev, (columns + 1) / 2,
                $"{columns} {(columns == 1 ? "column" : "columns")} changed or added, half a day each, rounded up", ["spec"]));
            build.Add("database");
        }
        if (newLoader)
        {
            steps.Add(new("loader", "Teach the ledger loader the new form", Dev, 1, "1 day: one reader of the file", ["spec"]));
            steps.Add(new("loader-release", "Release the loader first", Ops, 1,
                run.ReaderFirst
                    ? "1 day; the interface check says today's loader refuses the new file"
                    : "1 day; the loader and the file must go out together", ["loader"], Release: true));
        }
        steps.Add(new("programs", "Change the programs the analysis marked", Dev, programs,
            $"1 day for each of the {programs} programs touched", [.. build]));
        steps.Add(new("data", "Prepare the test data", Test, (cases + 3) / 4,
            $"{cases} cases, a quarter day each, rounded up", ["spec"]));
        steps.Add(new("tests", "Run the test plan", Test, newLoader ? 2 : 1,
            newLoader ? "1 day, and 1 more to test old and new loader" : "1 day", ["programs", "data"]));
        steps.Add(new("acceptance", "User acceptance: the business checks it does what they asked", Business, newCode ? 2 : 1,
            newCode ? "1 day, and 1 more for the new words on statements and screens" : "1 day", ["tests"]));
        steps.Add(new("release", "Release, with the way back ready", Ops, 1, "1 day",
            newLoader ? ["acceptance", "loader-release"] : ["acceptance"], Release: true));
        steps.Add(new("proof", "Collect the proof for audit point A-14", Test, 1, "1 day on the released system", ["release"]));
        // A second column next to the old one is only the first step: the readers move, then the old one goes.
        if (impact.AddedColumns.Count > 0)
        {
            steps.Add(new("move", "Move every reader to the long number", Dev, impact.AccountNumberReaders,
                $"1 day for each of the {impact.AccountNumberReaders} programs that read or check the account number", ["release"]));
            steps.Add(new("remove", "Remove the ten-digit column and start issuing 12 digits", Ops, 1, "1 day",
                ["move"], Release: true));
        }
        return Finish(today, steps);
    }

    private static PlanResult Finish(DateOnly today, List<Step> steps)
    {
        var placed = Calendar.Schedule(today, steps);
        return new(placed, placed.Max(s => s.End));
    }
}
