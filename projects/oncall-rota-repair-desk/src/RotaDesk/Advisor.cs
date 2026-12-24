using System.Globalization;

namespace RotaDesk;

public record Change(string Name, int Week, int Band, string Text);
public record RotaOption(string Goal, List<RotaWeek> Rota, CheckResult Check, List<Change> Changes, int SeatsChanged, string Heaviest, double HeaviestLoad, double LoadSpread, bool Proven);
public record WayOut(string Kind, string Label, string Why, double OneOffCost, int HolesLeft, int EmptyLeft, double OnCallCost, Plan Plan);
public record Repair(List<RotaOption> Options, List<WayOut> WaysOut);
public record Candidate(string Name, bool Ok, bool Current, List<string> Problems, string LocalHours);
public record Term(int ResponseMinutes, int Holes, int ExtraHoles, int EmptySeats, double Cost, double ExtraCost, List<string> Broken, List<WayOut> WaysOut, Plan Plan);
public record NewClientAnswer(int HolesToday, List<Term> Terms);
public record Loss(string Name, int Holes, int EmptySeats, List<string> Broken);
public record Training(string Name, string App, double Hours, int HolesBefore, int HolesAfter, Plan Plan);
public record WeakPoints(int HolesToday, List<Loss> Losses, Training? Best);

/// <summary>Questions a manager asks, each answered by solving the rota again under a changed plan.</summary>
public static class Advisor
{
    public const int ShadowHours = 16, FromScratchHours = 40;
    const long WhatIfCap = 300_000, QuestionCap = 30_000_000;

    static Solution Try(Plan p, Goal g = Goal.LeastChange, long cap = WhatIfCap) => Solver.Solve(p, g, cap);
    /// <summary>One question may need hundreds of solves. They share a fixed amount of search, so a large team cannot hold the machine.</summary>
    static long Share(int solves) => Math.Clamp(QuestionCap / Math.Max(1, solves), 10_000, WhatIfCap);
    static CheckResult CheckOf(Plan p, Solution s) => Checker.Check(p with { Rota = s.Rota });
    static string N(double v) => v.ToString("0.#", CultureInfo.InvariantCulture);
    static Plan With(Plan p, string name, Func<Engineer, Engineer> f) => p with { Team = [.. p.Team.Select(e => e.Name == name ? f(e) : e)] };

    public static Repair Repair(Plan p)
    {
        var options = Enum.GetValues<Goal>().Select(g =>
        {
            var s = Solver.Solve(p, g);
            var check = CheckOf(p, s);
            var heavy = check.People.MaxBy(x => x.LoadTotal)!;
            return new RotaOption(g.ToString(), s.Rota, check, Changes(p, s.Rota), SeatsChanged(p.Rota, s.Rota), heavy.Name, heavy.LoadTotal, heavy.LoadTotal - check.People.Min(x => x.LoadTotal), s.Proven);
        }).ToList();
        return new(options, options[0].Check is { Holes: 0, EmptySeats: 0 } ? [] : WaysOut(p, options[0].Check, 5));
    }

    static int SeatsChanged(List<RotaWeek> a, List<RotaWeek> b) =>
        (from w in Enumerable.Range(0, a.Count) from band in new[] { 0, 1 } from r in new[] { 0, 1 } where a[w][band][r] != b[w][band][r] select 1).Count();

    public static List<Change> Changes(Plan p, List<RotaWeek> to)
    {
        var list = new List<Change>();
        for (var w = 0; w < p.Weeks; w++)
            for (var b = 0; b < 2; b++)
            {
                var (old, now) = (p.Rota[w][b], to[w][b]);
                for (var r = 0; r < 2; r++)
                {
                    if (now[r] is { } name && old[r] != name)
                        list.Add(new(name, w, b, $"{(old[1 - r] == name ? "switches to" : "goes on call as")} {Checker.Roles[r]}, {Checker.Bands[b]} shift, {Checker.WeekOf(p, w)}. Local hours {Hours(p, name, w, b)}."));
                    if (old[r] is { } gone && now.Primary != gone && now.Secondary != gone)
                        list.Add(new(gone, w, b, $"comes off the {Checker.Bands[b]} shift, {Checker.WeekOf(p, w)}."));
                }
            }
        return list;
    }

    public static string Hours(Plan p, string name, int week, int band)
    {
        var e = p.Team.First(x => x.Name == name);
        var spans = Clock.Shifts(p, week, band).Select(s => $"{Clock.Text(Clock.Local(s.Start, e.Zone), "HH:mm")} to {Clock.Text(Clock.Local(s.End, e.Zone), "HH:mm")}")
            .GroupBy(x => x).OrderByDescending(g => g.Count()).Select(g => g.Key).ToList();
        return $"{spans[0]} {Clock.Place(e.Zone)}{(spans.Count > 1 ? ", shifting when clocks change" : "")}";
    }

    public static Plan Train(Plan p, string name, string app)
    {
        var learning = p.Team.First(e => e.Name == name).Learning.Contains(app);
        return With(p, name, e => e with
        {
            ReadyFromWeek = new(e.ReadyFromWeek) { [app] = p.LockedWeeks + (learning ? 2 : 3) },
            Learning = [.. e.Learning.Where(a => a != app)],
            SupportHours = e.SupportHours + (learning ? ShadowHours : FromScratchHours),
        });
    }

    static IEnumerable<(Engineer Who, string App, int Hours)> Trainable(Plan p) =>
        from e in p.Team
        from a in p.Apps
        where a.ResponseMinutes > 0 && !e.CanFix.Contains(a.Name) && !e.ReadyFromWeek.ContainsKey(a.Name) && e.MaxWeeks > 0
        select (e, a.Name, e.Learning.Contains(a.Name) ? ShadowHours : FromScratchHours);

    record Lever(string Kind, string Label, string Why, double OneOff, Func<Plan, Plan> Pull);

    static List<Lever> Levers(Plan p)
    {
        var list = new List<Lever>();
        var first = Clock.Shifts(p, 0, 0)[0].Start;
        // Two places whose clocks move together give the same shifts, so only the first is worth offering.
        string Starts(Plan q) => string.Join(' ', Enumerable.Range(0, q.Weeks).SelectMany(w => Clock.Shifts(q, w, 0)).Select(s => s.Start.ToUnixTimeSeconds()));
        var offered = new HashSet<string> { Starts(p) };
        foreach (var zone in p.Team.Select(e => e.Zone).Append(p.DeskZone).Distinct().Where(z => z != p.HandoverZone))
        {
            var time = Clock.Text(Clock.Local(first, zone), "HH:mm");
            // Only a handover that starts on the plan's first day keeps the weeks in place.
            if (DateOnly.FromDateTime(Clock.Local(first, zone).DateTime) != p.Start || !offered.Add(Starts(p with { HandoverTime = time, HandoverZone = zone }))) continue;
            list.Add(new("handover", $"Hold the handover at {time} {Clock.Place(zone)} time",
                $"Shifts then start at the same {Clock.Place(zone)} time all plan long. The {Clock.Place(p.HandoverZone)} start time moves instead.", 0, q => q with { HandoverTime = time, HandoverZone = zone }));
        }
        foreach (var e in p.Team.Where(e => e.ProjectHours > 0))
            list.Add(new("project", $"Bring {e.Name} back from project work", $"Frees {N(e.ProjectHours)} hours now lent to projects.", 0, q => With(q, e.Name, x => x with { ProjectHours = 0 })));
        foreach (var (e, app, hours) in Trainable(p))
            list.Add(new("training", $"Cross-train {e.Name} on {app}",
                $"{hours} hours, ready from week {p.LockedWeeks + (hours == ShadowHours ? 2 : 3)}{(hours == ShadowHours ? ", already shadowing" : ", starting from nothing")}. The hours count against {e.Name}'s limit.",
                hours * e.HourlyRate, q => Train(q, e.Name, app)));
        foreach (var e in p.Team.Where(e => e.Employment == "contractor"))
        {
            if (e.MaxWeeks < (p.Weeks + 1) / 2)
                list.Add(new("contract", $"Amend {e.Name}'s contract to {e.MaxWeeks + 1} weeks on call", "Needs a signed change before it can be used.", 0, q => With(q, e.Name, x => x with { MaxWeeks = x.MaxWeeks + 1 })));
            if (e.HoursLimit - e.SupportHours - e.ProjectHours < 20)
                list.Add(new("contract", $"Buy 20 more hours from {e.Name}", "Needs a signed change before it can be used. Hours are paid as they are used.", 0, q => With(q, e.Name, x => x with { HoursLimit = x.HoursLimit + 20 })));
        }
        return list;
    }

    /// <summary>Pulls every single lever, then pairs of the ones that helped most if none closes everything.</summary>
    public static List<WayOut> WaysOut(Plan p, CheckResult now, int top)
    {
        (int, int) Size(CheckResult c) => (c.Holes, c.EmptySeats);
        var levers = Levers(p);
        var cap = Share(levers.Count + 15);
        var tried = levers.Select(l => { var q = l.Pull(p); return (Lever: l, Plan: q, Check: CheckOf(q, Try(q, cap: cap))); })
            .Where(x => now.Holes > 0 ? x.Check.Holes < now.Holes : x.Check.Holes == 0 && x.Check.EmptySeats < now.EmptySeats)
            .OrderBy(x => Size(x.Check)).ThenBy(x => x.Lever.OneOff).ThenBy(x => x.Check.Cost).ToList();
        if (tried.Count > 1 && Size(tried[0].Check) != (0, 0))
        {
            var pool = tried.Take(6).ToList();
            var pairs = from i in Enumerable.Range(0, pool.Count)
                        from j in Enumerable.Range(i + 1, pool.Count - i - 1)
                        let a = pool[i].Lever
                        let b = pool[j].Lever
                        where !(a.Kind == "handover" && b.Kind == "handover")
                        let q = b.Pull(a.Pull(p))
                        select (Lever: new Lever("pair", $"{a.Label}, and {char.ToLowerInvariant(b.Label[0])}{b.Label[1..]}", string.Join(". ", $"{a.Why} {b.Why}".TrimEnd('.').Split(". ").Distinct()) + ".", a.OneOff + b.OneOff, x => q), Plan: q, Check: CheckOf(q, Try(q, cap: cap)));
            tried = [.. tried.Concat(pairs.Where(x => Size(x.Check).CompareTo(Size(tried[0].Check)) < 0))
                .OrderBy(x => Size(x.Check)).ThenBy(x => x.Lever.OneOff).ThenBy(x => x.Check.Cost)];
        }
        return [.. tried.Take(top).Select(x => new WayOut(x.Lever.Kind, x.Lever.Label, x.Lever.Why, x.Lever.OneOff, x.Check.Holes, x.Check.EmptySeats, x.Check.Cost, x.Plan))];
    }

    /// <summary>Who could take one seat with the rest of the rota left as it is, and what each of them would break.</summary>
    public static List<Candidate> Candidates(Plan p, Seat seat)
    {
        CheckResult Put(string? name) => Checker.Check(p with { Rota = [.. p.Rota.Select((r, i) => i == seat.Week ? r.With(seat.Band, r[seat.Band].With(seat.Role, name)) : r)] });
        static string Key(Finding f) => f.Code + f.Title;
        var empty = Put(null).Findings.Select(Key).ToHashSet();
        var current = p.Rota[seat.Week][seat.Band][seat.Role];
        return [.. p.Team.Select(e =>
        {
            var check = Put(e.Name);
            var broken = check.Findings.Where(f => f.Code != "EMPTY" && f.Seats.Any(s => s.Week == seat.Week && s.Band == seat.Band)
                    && (f.Code is "NOBODY" or "RESPONSE" || f.Seats.Contains(seat) || !empty.Contains(Key(f))))
                .Where(f => seat.Role == 0 || f.Code != "RESPONSE").Select(f => f.Title).ToList();
            return new Candidate(e.Name, broken.Count == 0, e.Name == current, broken, Hours(p, e.Name, seat.Week, seat.Band));
        }).OrderByDescending(c => c.Ok).ThenBy(c => c.Problems.Count)];
    }

    public static NewClientAnswer NewClient(Plan p, App app, List<string> knownBy)
    {
        var today = CheckOf(p, Try(p, Goal.Cheapest));
        var terms = new[] { 15, 60, 0 }.Select(minutes =>
        {
            var q = p with
            {
                Apps = [.. p.Apps.Where(a => a.Name != app.Name), app with { ResponseMinutes = minutes }],
                Team = [.. p.Team.Select(e => knownBy.Contains(e.Name) && !e.CanFix.Contains(app.Name) ? e with { CanFix = [.. e.CanFix, app.Name] } : e)],
            };
            var check = CheckOf(q, Try(q, Goal.Cheapest));
            // Business hours calls are not on the rota, but someone still has to be able to take them.
            List<string> unknown = minutes == 0 && !q.Team.Any(e => e.CanFix.Contains(app.Name)) ? [$"Nobody in the team can fix {app.Name}"] : [];
            var holes = check.Holes + unknown.Count;
            return new Term(minutes, holes, holes - today.Holes, check.EmptySeats, check.Cost, check.Cost - today.Cost,
                [.. unknown, .. check.Findings.Select(f => f.Title)], check.Holes > 0 ? WaysOut(q, check, 3) : [], q);
        }).ToList();
        return new(today.Holes, terms);
    }

    static Plan Without(Plan p, string name) => With(p, name, e => e with { MaxWeeks = 0 });

    public static WeakPoints WeakPoints(Plan p)
    {
        var cap = Share(p.Team.Count * (Trainable(p).Count() + 1));
        var today = CheckOf(p, Try(p));
        var losses = p.Team.Select(e =>
        {
            var c = CheckOf(p, Try(Without(p, e.Name), cap: cap));
            return new Loss(e.Name, c.Holes, c.EmptySeats, [.. c.Findings.Select(f => f.Title)]);
        }).OrderByDescending(l => l.Holes).ThenByDescending(l => l.EmptySeats).ToList();
        var exposed = losses.Where(l => l.Holes > 0).ToList();
        var before = exposed.Sum(l => l.Holes);
        var best = exposed.Count == 0 ? null : Trainable(p).Select(t =>
        {
            var q = Train(p, t.Who.Name, t.App);
            // Losing the trainee cannot get better, so that case keeps its old count.
            var after = exposed.Sum(l => l.Name == t.Who.Name ? l.Holes : CheckOf(q, Try(Without(q, l.Name), cap: cap)).Holes);
            return new Training(t.Who.Name, t.App, t.Hours, before, after, q);
        }).Where(t => t.HolesAfter < before).OrderBy(t => t.HolesAfter).ThenBy(t => t.Hours).FirstOrDefault();
        return new(today.Holes, losses, best);
    }
}
