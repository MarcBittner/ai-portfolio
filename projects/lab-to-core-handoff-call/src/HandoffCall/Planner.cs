using System.Numerics;

namespace HandoffCall;

/// <summary>Finds the cheapest set of fixes, checks and carried risks. It goes through each combination, so the answer is exact within the size limits.</summary>
public static class Planner
{
    public const int MaxChecks = 12, MaxFixes = 6, MaxCells = 64;

    /// <summary>LateHours and LateLabDays belong to the checks that must wait for the fixes; LabDays counts each lab's checks, early and late.</summary>
    public sealed record Option(int Fixes, int Checks, int Carried, double FixHours, double CheckHours, double SupportHours, int LabDays, double LateHours, int LateLabDays)
    {
        public double Cost => FixHours + CheckHours + SupportHours;
        double FirstHours => FixHours + CheckHours - LateHours;
        /// <summary>The team first does the fixes and the hours of the early checks. A lab that began early goes on beside that.</summary>
        public int Days(double perDay) => Math.Max(LabDays, Whole(FirstHours / perDay) + LateDays(perDay));
        int LateDays(double perDay) => Math.Max(Whole(LateHours / perDay), LateLabDays);
        public int TailDays(double perDay) => Fixes == 0 ? Days(perDay) : LateDays(perDay);
        static int Whole(double x) => (int)Math.Ceiling(Math.Round(x, 6));
        public bool NoWorseThan(Option o) => FirstHours <= o.FirstHours && LateHours <= o.LateHours && SupportHours <= o.SupportHours && LabDays <= o.LabDays && LateLabDays <= o.LateLabDays;
    }

    public static (PlanView? Plan, List<string> Blocked) Best(Capability c, double hoursPerDay, int workingDays)
    {
        var (options, blocked) = Options(c);
        return (Pick(options, hoursPerDay, workingDays) is { } o ? View(c, o, hoursPerDay) : null, blocked);
    }

    /// <summary>Cheapest that meets the date; when none does, the fastest.</summary>
    public static Option? Pick(List<Option> options, double perDay, int workingDays) =>
        options.Where(o => o.Days(perDay) <= workingDays).OrderBy(o => o.Cost).ThenBy(o => o.Days(perDay)).ThenBy(o => BitOperations.PopCount((uint)o.Checks)).FirstOrDefault()
        ?? options.OrderBy(o => o.Days(perDay)).ThenBy(o => o.Cost).FirstOrDefault();

    /// <summary>A run made before a fix is worth nothing afterwards when the fix mends what it tests or changes a file it depends on.</summary>
    static bool Waits(Capability c, IReadOnlyCollection<Fix> fixes, Check q) =>
        c.Criteria.Where(k => q.Criteria.Contains(k.Id)).Any(k => fixes.Any(f => f.Criteria.Contains(k.Id)
            || k.Platforms.Any(p => q.Platforms.Contains(p) && Evidence.FirstWatched(k, f.Touches, p) is not null)));

    public static PlanView View(Capability c, Option o, double perDay)
    {
        var fixes = c.Fixes.Where((_, i) => (o.Fixes >> i & 1) == 1).ToList();
        var checks = c.Checks.Where((_, i) => (o.Checks >> i & 1) == 1).ToList();
        var labs = checks.Where(k => k.Lab is not null).GroupBy(k => k.Lab).Select(g => (g.Key, Days: g.Sum(k => k.LabDays))).ToList();
        var busiest = labs.Count == 0 ? (null, 0) : labs.MaxBy(l => l.Days);
        return new([.. fixes.Select(f => f.Id)], [.. checks.Select(k => k.Id)], [.. checks.Where(k => fixes.Count > 0 && !Waits(c, fixes, k)).Select(k => k.Id)],
            [.. c.Criteria.Where((_, i) => (o.Carried >> i & 1) == 1).Select(k => k.Id)], o.FixHours, o.CheckHours, o.SupportHours,
            o.Days(perDay), o.TailDays(perDay), busiest.Item1, busiest.Item2);
    }

    public static (List<Option> Options, List<string> Blocked) Options(Capability c)
    {
        var judged = Evidence.Judge(c);
        var cells = c.Criteria.SelectMany(k => k.Platforms.Select(p => (k, p))).ToList();
        ulong Mask(Func<(Criterion k, string p), bool> pick) => cells.Select((x, i) => pick(x) ? 1UL << i : 0).Aggregate(0UL, (a, b) => a | b);
        var states = judged.SelectMany(k => k.Cells).ToList();
        ulong In(params CellState[] s) => states.Select((x, i) => s.Contains(x.State) ? 1UL << i : 0).Aggregate(0UL, (a, b) => a | b);
        var unproved = ~In(CellState.Holds);
        var broken = In(CellState.Failed, CellState.Unstable);
        var ownWork = In(CellState.OwnWork);
        var own = c.Criteria.Select(k => Mask(x => x.k == k)).ToArray();
        ulong Covers(Check q) => Mask(x => q.Criteria.Contains(x.k.Id) && q.Platforms.Contains(x.p) && (q.Kind == "review" || q.Sessions >= x.k.Sessions));

        var sets = 1 << c.Checks.Count;
        var run = new ulong[sets];
        var review = new ulong[sets];
        var hours = new double[sets];
        var labDays = new int[sets];
        var labs = c.Checks.Where(q => q.Lab is not null).Select(q => q.Lab!).Distinct().ToList();
        var perLab = labs.Select(_ => new int[sets]).ToArray();
        for (var s = 1; s < sets; s++)
        {
            var low = BitOperations.TrailingZeroCount(s);
            var rest = s & (s - 1);
            var q = c.Checks[low];
            var single = rest == 0;
            run[s] = single ? (q.Kind == "review" ? 0 : Covers(q)) : run[rest] | run[1 << low];
            review[s] = single ? (q.Kind == "review" ? Covers(q) : 0) : review[rest] | review[1 << low];
            hours[s] = hours[rest] + q.Hours;
            for (var l = 0; l < labs.Count; l++)
            {
                perLab[l][s] = perLab[l][rest] + (q.Lab == labs[l] ? q.LabDays : 0);
                labDays[s] = Math.Max(labDays[s], perLab[l][s]);
            }
        }

        var front = new List<Option>();
        for (var f = 0; f < 1 << c.Fixes.Count; f++)
        {
            var fixes = c.Fixes.Where((_, i) => (f >> i & 1) == 1).ToList();
            var fixHours = fixes.Sum(x => x.Hours);
            var touched = Mask(x => fixes.Any(y => Evidence.FirstWatched(x.k, y.Touches, x.p) is not null));
            var mended = Mask(x => fixes.Any(y => y.Criteria.Contains(x.k.Id)));
            var late = c.Checks.Select((q, i) => Waits(c, fixes, q) ? 1 << i : 0).Sum();
            var open = unproved | touched;
            var hopeless = broken & ~mended;
            for (var s = 0; s < sets; s++)
            {
                var covered = run[s] | (review[s] & ownWork & ~touched);
                var carried = 0;
                var support = 0.0;
                var fits = true;
                for (var k = 0; k < own.Length && fits; k++)
                {
                    var gap = own[k] & open;
                    if (gap == 0) continue;
                    var shown = (gap & hopeless) == 0 && (gap & ~covered) == 0;
                    var need = c.Criteria[k];
                    if (need.Must || need.Choice == "prove") fits = shown;
                    else if (!shown || need.Choice == "carry") { carried |= 1 << k; support += need.SupportHours; }
                }
                if (!fits) continue;
                var option = new Option(f, s, carried, fixHours, hours[s], support, labDays[s], hours[s & late], labDays[s & late]);
                if (front.Any(o => o.NoWorseThan(option))) continue;
                front.RemoveAll(o => option.NoWorseThan(o));
                front.Add(option);
            }
        }
        return (front, front.Count > 0 ? [] : Blocked(c, judged));
    }

    static List<string> Blocked(Capability c, List<CriterionView> judged)
    {
        var why = new List<string>();
        foreach (var (k, v) in c.Criteria.Zip(judged).Where(x => x.First.Must || x.First.Choice == "prove"))
        {
            var bad = v.Cells.FirstOrDefault(x => x.State is CellState.Failed or CellState.Unstable);
            if (bad is not null && !c.Fixes.Any(f => f.Criteria.Contains(k.Id))) { why.Add($"{k.Id}: it fails on {bad.Platform} and no fix is planned."); continue; }
            var gap = v.Cells.FirstOrDefault(x => x.State != CellState.Holds && !c.Checks.Any(q => q.Criteria.Contains(k.Id) && q.Platforms.Contains(x.Platform)
                && (q.Kind == "review" ? x.State == CellState.OwnWork : q.Sessions >= k.Sessions)));
            if (gap is not null) why.Add(k.Sessions > 0 ? $"{k.Id}: no check can show it on {gap.Platform} with {k.Sessions} sessions." : $"{k.Id}: no check can show it on {gap.Platform}.");
        }
        return why.Count > 0 ? why : ["The planned fixes reopen a proof that no listed check can renew."];
    }
}
