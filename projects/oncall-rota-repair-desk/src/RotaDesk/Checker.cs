using System.Globalization;

namespace RotaDesk;

/// <summary>Reads a rota against every rule and says what breaks. It shares no logic with the solver beyond the clock.</summary>
public static class Checker
{
    /// <summary>A week on call limits a person's life even if nobody calls, so it weighs as much as four hours of calls.</summary>
    public const double WeekWeight = 4;
    public const double NightWeight = 2;

    public static readonly string[] Bands = ["day", "night"];
    public static readonly string[] Roles = ["primary", "backup"];

    public static bool CanFix(Engineer e, string app, int week) =>
        e.CanFix.Contains(app) || (e.ReadyFromWeek.TryGetValue(app, out var from) && week + 1 >= from);

    static string F(FormattableString s) => FormattableString.Invariant(s);
    static string Day(DateOnly d) => d.ToString("d MMMM", CultureInfo.InvariantCulture);
    public static string WeekOf(Plan p, int week) => $"week of {Day(p.Start.AddDays(7 * week))}";
    static string Capital(string s) => char.ToUpperInvariant(s[0]) + s[1..];
    static string And(IEnumerable<string> names)
    {
        var l = names.ToList();
        return l.Count < 2 ? string.Concat(l) : string.Join(", ", l[..^1]) + " and " + l[^1];
    }

    record Turn(Engineer Who, int Week, int Band, int Role, bool Night)
    {
        public Seat Seat => new(Week, Band, Role);
    }

    public static CheckResult Check(Plan p)
    {
        var team = p.Team.ToDictionary(e => e.Name);
        var findings = new List<Finding>();
        var turns = new List<Turn>();
        var cover = new List<Cover>();
        var calls = p.Team.ToDictionary(e => e.Name, _ => 0.0);
        var load = p.Team.ToDictionary(e => e.Name, _ => 0.0);
        int holes = 0, empty = 0;

        for (var w = 0; w < p.Weeks; w++)
            for (var b = 0; b < 2; b++)
            {
                var pair = p.Rota[w][b];
                var on = new Engineer?[] { pair.Primary is { } x ? team[x] : null, pair.Secondary is { } y ? team[y] : null };
                var night = on.Select(e => e != null && Clock.IsNight(p, e, w, b)).ToArray();
                for (var r = 0; r < 2; r++)
                {
                    if (on[r] is { } e)
                    {
                        turns.Add(new(e, w, b, r, night[r]));
                        load[e.Name] += WeekWeight * (night[r] ? NightWeight : 1);
                        continue;
                    }
                    empty++;
                    findings.Add(new("EMPTY", F($"No {Roles[r]} for the {Bands[b]} shift, {WeekOf(p, w)}"),
                        r == 1 ? "The primary has nobody to hand to when two calls land together." : "The first call has nowhere to go.", [new(w, b, r)]));
                }
                foreach (var app in p.Apps.Where(a => a.ResponseMinutes > 0))
                {
                    var fixer = Array.FindIndex(on, e => e != null && CanFix(e, app.Name, w));
                    cover.Add(new(w, b, app.Name, fixer < 0 ? "nobody" : fixer == 1 && app.ResponseMinutes <= 15 ? "late" : "ok", fixer < 0 ? null : on[fixer]!.Name));
                    if (fixer >= 0)
                    {
                        var hours = (b == 0 ? app.DayCalls : app.NightCalls) * app.HoursPerCall;
                        calls[on[fixer]!.Name] += hours;
                        load[on[fixer]!.Name] += hours * (night[fixer] ? NightWeight : 1);
                    }
                    if (fixer < 0)
                    {
                        holes++;
                        findings.Add(new("NOBODY", $"Nobody on call can fix {app.Name}, {Bands[b]} shift, {WeekOf(p, w)}",
                            $"{app.Client} is promised a P1 response in {app.ResponseMinutes} minutes. "
                            + (on.Any(e => e != null) ? $"{And(on.Where(e => e != null).Select(e => e!.Name))} would answer the phone and could not fix it."
                                : "Nobody is on call."), [new(w, b, 0), new(w, b, 1)], 1));
                    }
                    else if (fixer == 1 && app.ResponseMinutes <= 15)
                    {
                        holes++;
                        findings.Add(new("RESPONSE", $"{app.Name} would miss its {app.ResponseMinutes} minutes, {Bands[b]} shift, {WeekOf(p, w)}",
                            $"{on[0]?.Name ?? "Nobody"} takes the first call and cannot fix {app.Name}. Handing over to {on[1]!.Name} uses up the {app.ResponseMinutes} minutes promised to {app.Client}.",
                            [new(w, b, 0)], 1));
                    }
                }
            }

        PersonalRules(p, turns, calls, findings);

        var people = p.Team.Select(e =>
        {
            var mine = turns.Where(t => t.Who.Name == e.Name).ToList();
            return new PersonLoad(e.Name, mine.Count, mine.Count(t => t.Night), calls[e.Name], load[e.Name], e.LoadBefore + load[e.Name],
                e.SupportHours + e.ProjectHours + calls[e.Name], e.HoursLimit, mine.Count * e.StandbyPerWeek + calls[e.Name] * e.HourlyRate);
        }).ToList();
        string[] order = ["CLOCK", "NOBODY", "RESPONSE", "AWAY", "HOURS", "WEEKS", "NIGHTS", "REST", "TWICE", "EMPTY"];
        return new([.. findings.OrderBy(f => Array.IndexOf(order, f.Code)).ThenBy(f => f.Seats[0].Week)],
            people, cover, people.Sum(x => x.Cost), p.Budget, holes, empty);
    }

    static void PersonalRules(Plan p, List<Turn> turns, Dictionary<string, double> calls, List<Finding> findings)
    {
        foreach (var t in turns.Where(t => Clock.IsAway(p, t.Who, t.Week, t.Band)))
            findings.Add(new("AWAY", $"{t.Who.Name} is away in the {WeekOf(p, t.Week)}",
                $"On leave {And(t.Who.Away.Select(a => a.From == a.To ? Day(a.From) : $"{Day(a.From)} to {Day(a.To)}"))}, and {Roles[t.Role]} on the {Bands[t.Band]} shift that week.", [t.Seat]));

        // One clock problem hits everyone in the same place, so it is reported once.
        var late = turns.Select(t => (Turn: t, Shift: Clock.Shifts(p, t.Week, t.Band).FirstOrDefault(s => !Clock.InWindow(s, t.Who.Zone, t.Who.Window))))
            .Where(x => x.Shift != null).GroupBy(x => (x.Turn.Band, x.Turn.Who.Zone, x.Turn.Who.Window));
        foreach (var g in late)
        {
            var (turn, shift) = g.OrderBy(x => x.Shift!.Start).First();
            var names = g.Select(x => x.Turn.Who.Name).Distinct().ToList();
            string from = Clock.Text(Clock.Local(shift!.Start, turn.Who.Zone), "HH:mm"), to = Clock.Text(Clock.Local(shift.End, turn.Who.Zone), "HH:mm");
            // A clock change is the cause only if the same shift was inside the contract on the first day.
            var moved = !Clock.InWindow(Clock.Shifts(p, 0, turn.Band)[0], turn.Who.Zone, turn.Who.Window) ? default : new[] { p.HandoverZone, turn.Who.Zone }.Distinct().Select(z => (Zone: z, Day: Clock.ChangeDay(p, z))).FirstOrDefault(x => x.Day != null);
            var place = Clock.Place(turn.Who.Zone);
            findings.Add(new("CLOCK", $"The {Bands[turn.Band]} shift runs {from} to {to} in {place}, outside {(names.Count == 1 ? $"{names[0]}'s contract" : $"{names.Count} contracts")}",
                $"{And(names)} may work {turn.Who.Window.Replace("-", " to ")} {place} time."
                + (moved.Day is { } day ? $" {Clock.Place(moved.Zone)} clocks change on {Day(day)}, which moves the shift for them." : "")
                + $" First bad shift: {Clock.Text(Clock.Local(shift.Start, p.DeskZone), "dddd d MMMM, HH:mm")} {Clock.Place(p.DeskZone)}.",
                [.. g.Select(x => x.Turn.Seat)]));
        }

        foreach (var g in turns.GroupBy(t => t.Who.Name))
        {
            var (e, mine) = (g.First().Who, g.OrderBy(t => t.Week).ToList());
            foreach (var twice in mine.GroupBy(t => t.Week).Where(x => x.Count() > 1))
                findings.Add(new("TWICE", $"{e.Name} holds two seats in the {WeekOf(p, twice.Key)}", "One person cannot be their own backup or work both shifts.", [.. twice.Select(t => t.Seat)]));
            foreach (var t in mine.Where(t => t.Week == 0 ? e.OnCallWeekBefore : mine.Any(o => o.Week == t.Week - 1)).DistinctBy(t => t.Week))
                findings.Add(new("REST", $"{e.Name} is on call two weeks running, {WeekOf(p, t.Week)}",
                    t.Week == 0 ? "They were on call in the week before this plan starts." : "The rule is at least one week off between turns.", [.. mine.Where(o => o.Week == t.Week || o.Week == t.Week - 1).Select(o => o.Seat)]));
            if (mine.Count > e.MaxWeeks)
                findings.Add(new("WEEKS", $"{e.Name} has {mine.Count} weeks on call, the limit is {e.MaxWeeks}",
                    e.Employment == "contractor" ? "The contract sets this limit." : "The team agreed this limit.", [.. mine.Select(t => t.Seat)]));
            var nights = mine.Where(t => t.Night).ToList();
            if (nights.Count > e.MaxNightWeeks)
                findings.Add(new("NIGHTS", $"{e.Name} has {nights.Count} night {(nights.Count == 1 ? "week" : "weeks")}, the limit is {e.MaxNightWeeks}",
                    $"This shift covers the night in {Clock.Place(e.Zone)}.", [.. nights.Select(t => t.Seat)]));
            var used = e.SupportHours + e.ProjectHours + calls[e.Name];
            if (used > e.HoursLimit + 1e-9)
                findings.Add(new("HOURS", F($"{e.Name} would be {used - e.HoursLimit:0.#} h over {(e.Employment == "contractor" ? "the contract" : "their hours")}"),
                    F($"{e.SupportHours:0.#} h support, {e.ProjectHours:0.#} h lent to projects and {calls[e.Name]:0.#} h of expected calls make {used:0.#} h. The limit is {e.HoursLimit:0.#} h."),
                    [.. mine.Select(t => t.Seat)]));
        }
    }
}
