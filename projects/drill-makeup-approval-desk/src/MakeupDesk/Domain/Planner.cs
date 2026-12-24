namespace MakeupDesk.Domain;

public static class Verdict
{
    public const string Ready = "ready", Costs = "costs", Change = "change", Short = "short", NoDay = "noday", Never = "never", Decided = "decided";
}

/// <param name="Losers">Open requests that still had a day, and have none once this one is approved. For Short: approved on the suggested day.</param>
/// <param name="Suggested">Nearest day that passes every rule and takes nobody else's last day. For Short: the nearest day that passes every rule.</param>
public sealed record Advice(
    string Verdict, IReadOnlyList<Check> Checks, IReadOnlyList<int> Losers, DateOnly? Suggested, TimeOnly? SuggestedEnd, DateOnly? AddDay);

/// <summary>
/// Places open requests on make-up days. A request takes one seat, and a member takes one seat a day.
/// Requests are placed in order of their last possible day; a later one may move an earlier one to another
/// day but can never push it out. That gives the largest number of requests that can still be made up.
/// </summary>
public static class Planner
{
    public static IReadOnlyDictionary<int, DateOnly> Place(State s)
    {
        var open = s.Requests.Where(r => r.Status == Status.Open)
            .OrderBy(r => RuleBook.LastDay(s, r)).ThenBy(r => r.Id).ToList();
        var flow = new Flow();
        foreach (var d in s.Days) flow.Link(d.Day, "seat", d.Seats - s.ApprovedOn(d.Day).Count());
        foreach (var r in open)
            foreach (var day in s.Days.Select(d => d.Day).Where(d => RuleBook.DayWorks(s, r, d)).Order())
            {
                flow.Link((r.MemberId, day), day, 1);
                flow.Link(r.Id, (r.MemberId, day), 1);
            }
        foreach (var r in open) flow.Push(r.Id, "seat", []);
        return open.Select(r => (r.Id, To: flow.UsedFrom(r.Id))).Where(x => x.To is not null)
            .ToDictionary(x => x.Id, x => (((int, DateOnly))x.To!).Item2);
    }

    /// <summary>Augmenting paths: request, then member and day, then day, then seat.</summary>
    sealed class Flow
    {
        readonly Dictionary<object, List<(object To, bool Forward)>> _links = [];
        readonly Dictionary<(object, object), int> _left = [];

        public void Link(object from, object to, int capacity)
        {
            if (!_left.TryAdd((from, to), Math.Max(0, capacity))) return;
            _left[(to, from)] = 0;
            Out(from).Add((to, true));
            Out(to).Add((from, false));
        }

        public bool Push(object from, object target, HashSet<object> seen)
        {
            if (from.Equals(target)) return true;
            if (!seen.Add(from)) return false;
            foreach (var (to, _) in Out(from))
            {
                if (_left[(from, to)] == 0 || !Push(to, target, seen)) continue;
                _left[(from, to)]--;
                _left[(to, from)]++;
                return true;
            }
            return false;
        }

        public object? UsedFrom(object from) =>
            Out(from).Where(l => l.Forward && _left[(from, l.To)] == 0).Select(l => l.To).FirstOrDefault();

        List<(object To, bool Forward)> Out(object node) =>
            _links.TryGetValue(node, out var list) ? list : _links[node] = [];
    }

    public static IReadOnlyList<int> Losers(State s, Request r)
    {
        var before = Place(s);
        var after = Place(s.With(r with { Status = Status.Approved }));
        return before.Keys.Where(id => id != r.Id && !after.ContainsKey(id)).Order().ToList();
    }

    public static Advice Advise(State s, Request r)
    {
        var checks = RuleBook.Checks(s, r);
        if (r.Status != Status.Open) return new(Verdict.Decided, checks, [], null, null, null);
        if (!RuleBook.CanEverBeMadeUp(s, r)) return new(Verdict.Never, checks, [], null, null, null);

        var passes = checks.All(c => c.Passed);
        var losers = passes ? Losers(s, r) : [];
        if (passes && losers.Count == 0) return new(Verdict.Ready, checks, losers, null, null, null);

        var end = EndFor(s, r);
        var usable = s.Days.Select(d => d.Day).Where(d => RuleBook.DayWorks(s, r, d))
            .OrderBy(d => Math.Abs(d.DayNumber - r.Day.DayNumber)).ThenBy(d => d).ToList();
        DateOnly? suggested = usable.Where(d => Losers(s, r with { Day = d }).Count == 0).Select(d => (DateOnly?)d).FirstOrDefault();

        if (passes) return new(Verdict.Costs, checks, losers, suggested, suggested is null ? null : end, null);
        if (suggested is not null) return new(Verdict.Change, checks, losers, suggested, end, null);
        if (usable.Count > 0) return new(Verdict.Short, checks, Losers(s, r with { Day = usable[0] }), usable[0], end, DayToAdd(s, r));
        return new(Verdict.NoDay, checks, losers, null, null, DayToAdd(s, r));
    }

    /// <summary>The first weekend day without a supervisor on which this request would pass every other rule.</summary>
    public static DateOnly? DayToAdd(State s, Request r)
    {
        for (var day = s.Today.AddDays(1); day <= RuleBook.LastDay(s, r); day = day.AddDays(1))
        {
            if (day.DayOfWeek is not (DayOfWeek.Saturday or DayOfWeek.Sunday) || s.Days.Any(d => d.Day == day)) continue;
            var withDay = s with { Days = [.. s.Days, new MakeupDay(day, "", 1)] };
            if (RuleBook.DayWorks(withDay, r, day)) return day;
        }
        return null;
    }

    static TimeOnly? EndFor(State s, Request r)
    {
        var needed = r.Starts.ToTimeSpan() + TimeSpan.FromHours(r.Periods * s.Rules.HoursPerPeriod);
        if (needed >= TimeSpan.FromDays(1)) return null;
        var end = TimeOnly.FromTimeSpan(needed);
        return end > r.Ends ? end : r.Ends;
    }
}
