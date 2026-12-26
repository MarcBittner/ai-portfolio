using System.Globalization;

namespace HandoffCall;

/// <summary>Which capability takes the opening, and why the others do not.</summary>
public static class Decision
{
    public static double Chance(Basis b) => b switch { Basis.Signed => 0.60, Basis.Asked => 0.25, _ => 0.05 };

    public static List<DateOnly> WorkingDays(DateOnly from, DateOnly until, ICollection<DateOnly> closed)
    {
        var days = new List<DateOnly>();
        for (var d = from; d < until; d = d.AddDays(1))
            if (d.DayOfWeek is not (DayOfWeek.Saturday or DayOfWeek.Sunday) && !closed.Contains(d)) days.Add(d);
        return days;
    }

    static string Money(double x) => "$" + Math.Round(x).ToString("N0", CultureInfo.InvariantCulture);
    static string Num(double x) => x.ToString("0.#", CultureInfo.InvariantCulture);
    static string Count(double n, string one) => $"{Num(n)} {one}{(n == 1 ? "" : "s")}";
    public static string LongDate(DateOnly d) => d.ToString("ddd MMM d", CultureInfo.InvariantCulture);

    sealed record Work(Capability C, List<CriterionView> Judged, List<Planner.Option> Options, List<string> Blocked, Planner.Option? Pick, double Expected, double Cost, bool Stop, bool Fits);

    public static Review Make(Workspace w)
    {
        var days = WorkingDays(w.Today, w.Opening, w.ClosedDays);
        var untilNext = WorkingDays(w.Today, w.NextOpening, w.ClosedDays);
        var calendar = WorkingDays(w.Today, w.Today.AddDays(1500), w.ClosedDays);
        var gap = w.NextOpening.DayNumber - w.Opening.DayNumber;

        var all = w.Capabilities.Select(c =>
        {
            var (options, blocked) = Planner.Options(c);
            var pick = Planner.Pick(options, w.HoursPerDay, days.Count);
            var cost = (pick?.Cost ?? 0) * w.HourlyCost;
            var expected = c.Demand.Yearly * Chance(c.Demand.Basis);
            return new Work(c, Evidence.Judge(c), options, blocked, pick, expected, cost, pick is not null && cost > expected, pick is not null && pick.Days(w.HoursPerDay) <= days.Count);
        }).ToList();

        var byWorth = all.OrderByDescending(x => x.Expected).ThenBy(x => x.Cost).ToList();
        var chosen = byWorth.FirstOrDefault(x => x.Fits && !x.Stop);
        // One team does the work, so the next one starts when the first is finished.
        var left = untilNext.Count - (chosen?.Pick!.Days(w.HoursPerDay) ?? 0);
        bool FitsNext(Work x) => Planner.Pick(x.Options, w.HoursPerDay, left) is { } o && o.Days(w.HoursPerDay) <= left;
        var next = byWorth.FirstOrDefault(x => x != chosen && !x.Stop && x.Pick is not null && FitsNext(x));

        Call CallFor(Work x) => x == chosen ? Call.Take : x.Pick is null ? Call.Fix : x.Stop ? Call.Stop : x == next ? Call.Next : FitsNext(x) ? Call.Later : Call.Late;

        CapabilityView View(Work x)
        {
            var plan = x.Pick is null ? null : Planner.View(x.C, x.Pick, w.HoursPerDay);
            var need = plan?.Days ?? 0;
            DateOnly? ready = plan is null ? null : need == 0 ? w.Today : need <= calendar.Count ? calendar[need - 1] : null;
            var lastIndex = days.Count - (plan?.TailDays ?? 0) - 1;
            DateOnly? lastMerge = x.Fits && lastIndex >= 0 ? days[lastIndex] : null;
            var lever = plan is null || x.Fits ? null : Lever(x, w, days.Count);
            var lost = x.Judged.Where(k => k.Ticked && k.State == CellState.Stale)
                .Select(k => x.C.Commits.First(m => m.Id == k.Cells.First(y => y.State == CellState.Stale).BrokenBy).ByAgent).ToList();
            var call = CallFor(x);
            return new(x.C.Id, call, Reason(call, x, w, chosen, days.Count), x.Judged.Count(k => k.Ticked), x.Judged.Count(k => k.State == CellState.Holds), x.Judged.Count,
                x.Judged, plan, x.Blocked, ready, lastMerge, x.Fits || plan is null ? 0 : need - days.Count, lever, x.Expected, x.Expected * gap / 365.0, x.Cost,
                lost.Count(a => a), lost.Count(a => !a), [.. x.C.Waiting.Select(m => Waiting(x, m, w, days.Count))]);
        }

        var views = all.Select(View).ToList();
        var headline = chosen is null
            ? $"Leave the {LongDate(w.Opening)} opening empty."
            : $"Hand over {chosen.C.Name} on {LongDate(w.Opening)}.";
        return new(chosen?.C.Id, headline, Because(w, chosen, byWorth, views, days.Count), days.Count, views);
    }

    static List<string> Because(Workspace w, Work? chosen, List<Work> byWorth, List<CapabilityView> views, int days)
    {
        CapabilityView V(Work x) => views.Single(v => v.Id == x.C.Id);
        var said = new List<string>();
        if (chosen is not null)
        {
            var v = V(chosen);
            var spare = days - v.Plan!.Days;
            said.Add(v.Plan.Days == 0
                ? $"{chosen.C.Name}: all {v.Total} criteria are proved on today's build{(v.Plan.Carried.Count > 0 ? $", apart from {Count(v.Plan.Carried.Count, "named risk")}" : "")}."
                : $"{chosen.C.Name}: {v.Ticked} of {v.Total} ticked, {v.Proved} still proved. {Count(v.Plan.Hours, "hour")} of work close the gap by {LongDate(v.Ready!.Value)}, {(spare == 0 ? "with no day to spare" : $"{Count(spare, "working day")} to spare")}."
                    + (v.Plan.Carried.Count > 0 ? $" {(v.Plan.Carried.Count == 1 ? $"{v.Plan.Carried[0]} ({chosen.C.Criteria.First(k => k.Id == v.Plan.Carried[0]).Text})" : string.Join(", ", v.Plan.Carried))} {(v.Plan.Carried.Count == 1 ? "goes" : "go")} along as a named risk, with {Count(v.Plan.SupportHours, "hour")} of help owed." : ""));
        }
        foreach (var x in byWorth.Where(x => x != chosen))
        {
            var v = V(x);
            said.Add($"{x.C.Name}: {v.Reason}{(v.Call is not Call.Stop and not Call.Fix && v.Lever is not null ? " " + v.Lever : "")}");
        }
        return said;
    }

    static string Reason(Call call, Work x, Workspace w, Work? chosen, int days)
    {
        var need = x.Pick?.Days(w.HoursPerDay) ?? 0;
        var shortBy = x.Fits ? "" : $"{Count(need - days, "working day")} short for {LongDate(w.Opening)}. ";
        var outranked = x.Fits && chosen is not null ? $"ready in time, but {chosen.C.Name} is worth more. " : "";
        return call switch
        {
            Call.Take => $"proved in {Count(need, "working day")} of the {days} left.",
            Call.Next => $"{outranked}{shortBy}Plan it for {LongDate(w.NextOpening)}.",
            Call.Later => $"{outranked}{shortBy}Another one comes first on {LongDate(w.NextOpening)} too.",
            Call.Late => $"{outranked}{shortBy}Not ready for {LongDate(w.NextOpening)} either, after the work on the first.".Replace(", after the work on the first", chosen is null ? "" : ", after the work on the first"),
            Call.Stop => $"stop. Making it ready costs {Money(x.Cost)}, and a year of it is worth {Money(x.Expected)} on the demand shown so far.",
            _ => $"no way to ready yet. {x.Blocked[0]}",
        };
    }

    static string Lever(Work x, Workspace w, int days)
    {
        var from = (int)Math.Floor(w.HoursPerDay) + 1;
        for (var n = from; n <= Math.Max(200, from); n++)
            if (x.Options.Any(o => o.Days(n) <= days)) return $"It would make the date with {n} hours a day instead of {Num(w.HoursPerDay)}.";
        var fastest = Planner.View(x.C, Planner.Pick(x.Options, 1e6, days)!, 1e6);
        if (fastest.Days <= days) return $"It would take more than {Math.Max(200, from)} hours a day to make the date.";
        var lab = w.Labs.FirstOrDefault(l => l.Id == fastest.BusiestLab)?.Name;
        return lab is null ? "More people would not help."
            : $"More people would not help: {lab} alone is busy for {Count(fastest.BusiestLabDays, "day")}{(fastest.Days > fastest.BusiestLabDays ? ", part of the runs must wait for the fixes" : "")}, and {days} are left.";
    }

    static WaitingView Waiting(Work x, Commit m, Workspace w, int days)
    {
        var merged = x.C with { Commits = [.. x.C.Commits, m], Waiting = [] };
        var before = x.Judged.SelectMany(k => k.Cells).Where(k => k.State == CellState.Holds).Select(k => (k.Criterion, k.Platform)).ToHashSet();
        List<string> reopens = [.. Evidence.Judge(merged).Where(k => k.Cells.Any(y => y.State != CellState.Holds && before.Contains((y.Criterion, y.Platform)))).Select(k => k.Id)];
        var pick = Planner.Pick(Planner.Options(merged).Options, w.HoursPerDay, days);
        if (pick is null || x.Pick is null)
            return new(m.Id, x.Pick is null ? "No plan yet" : "Hold", x.Pick is null ? "There is no plan to hand this over, so the change makes no difference to the date." : "It reopens a proof that no listed check can renew.", reopens, 0, 0);
        var hours = pick.Cost - x.Pick.Cost;
        var more = pick.Days(w.HoursPerDay) - x.Pick.Days(w.HoursPerDay);
        var late = pick.Days(w.HoursPerDay) - days;
        var watched = x.C.Criteria.Where(k => Evidence.FirstWatched(k, m.Files) is not null).Select(k => k.Id).ToList();
        var (verdict, why) =
            x.Fits && late > 0 ? ("Hold", $"It reopens {string.Join(", ", reopens)}: {Count(hours, "hour")} of work and later help, and {Count(more, "working day")} more. The opening is missed by {Count(late, "working day")}.")
            : watched.Count == 0 ? ("Merge now", "No proof depends on its files.")
            : reopens.Count == 0 && pick.Cost == x.Pick.Cost ? ("Merge before the runs", $"The plan already shows {string.Join(", ", watched)} again. Merged before those runs start, it adds no work.")
            : (x.Fits ? "Merge before the runs" : "Adds work", $"It {(reopens.Count > 0 ? $"reopens {string.Join(", ", reopens)}" : "changes the plan")}: {Count(Math.Max(0, hours), "hour")} of work and later help, and {Count(Math.Max(0, more), "working day")} more.");
        return new(m.Id, verdict, why, reopens, hours, more);
    }
}
