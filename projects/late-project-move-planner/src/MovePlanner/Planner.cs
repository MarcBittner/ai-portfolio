namespace MovePlanner;

public class Planner(Portfolio p)
{
    public const int MostPlans = 150_000;

    readonly Simulation sim = new(p);

    /// Hard dates first, then the weeks they are missed by, then money. Fewer moves break a tie.
    public static int Compare(Outcome a, Outcome b)
    {
        var c = a.HardMissed.CompareTo(b.HardMissed);
        if (c == 0) c = a.HardWeeksLate.CompareTo(b.HardWeeksLate);
        if (c == 0) c = a.Total.CompareTo(b.Total);
        return c == 0 ? a.Moves.Count.CompareTo(b.Moves.Count) : c;
    }

    /// Why this set of moves may not be made, or null.
    public string? Blocked(IReadOnlyList<Move> moves)
    {
        foreach (var m in moves)
        {
            if (p.People.Find(d => d.Id == m.Person) is not { } person) return $"{m.Person} is not on the people list.";
            if (p.Projects.Find(x => x.Id == m.Project) is not { } project) return $"{m.Project} is not on the project list.";
            if (person.Project == m.Project) return $"{m.Person} already works on {m.Project}.";
            if (person.Locked) return $"{m.Person} is marked as not to be moved.";
            if (!Person.Has(person.Skills, project.Skill)) return $"{m.Person} does not have {project.Skill}, which {m.Project} needs.";
        }
        if (moves.Select(m => m.Person).Distinct().Count() < moves.Count) return "One person is moved twice.";
        foreach (var from in moves.Select(m => p.People.First(d => d.Id == m.Person).Project).Distinct())
            if (Emptied(moves, from)) return $"{from} would be left with nobody who knows it, and it is not marked as one you may stop.";
        return null;
    }

    bool Emptied(IReadOnlyList<Move> moves, string project) =>
        !p.Projects.First(x => x.Id == project).MayStop
        && p.People.Where(d => d.Project == project).All(d => moves.Any(m => m.Person == d.Id));

    public Answer Solve(PlanRequest request, CancellationToken stop = default)
    {
        var now = sim.Run([]);
        var focus = Focus(now);
        var (best, tried, depth) = Best(now, Math.Clamp(request.MaxMoves, 1, 3), stop);
        var (asked, note) = request.Ask is { Count: > 0 } ask ? Grant(ask, now) : (null, null);
        Outcome? own = null, earlier = null;
        var ownBlocked = request.Own is null ? null : Blocked(request.Own);
        if (request.Own is { Count: > 0 } mine && ownBlocked is null) own = sim.Run(mine);
        var earlierBlocked = request.Earlier is null ? null : Blocked(request.Earlier);
        if (request.Earlier is not null && earlierBlocked is null) earlier = sim.Run(request.Earlier);

        var weeks = new Dictionary<string, Dictionary<string, List<WeekRow>>>();
        foreach (var (key, o) in new[] { ("now", now), ("asked", asked), ("best", best), ("own", own) })
            if (o is not null) weeks[key] = p.Projects.ToDictionary(x => x.Id, x => sim.Weeks(o.Moves, x.Id));
        return new Answer(focus, now, asked, note, best, own, ownBlocked, earlier, earlierBlocked, tried, depth,
            focus is null ? [] : Candidates(focus), Margins(best), weeks);
    }

    /// The project the page talks about: the hard date missed by most weeks, else the costliest late project.
    string? Focus(Outcome now) => now.Landings.Where(l => l.WeeksLate > 0)
        .OrderByDescending(l => p.Projects.First(x => x.Id == l.Project).Hard).ThenByDescending(l => l.WeeksLate).ThenByDescending(l => l.Cost)
        .FirstOrDefault()?.Project;

    /// Tries every allowed plan up to maxMoves; a portfolio too large for that gets fewer moves, never a sample of plans.
    (Outcome Best, int Tried, int Depth) Best(Outcome now, int maxMoves, CancellationToken stop)
    {
        var single = p.People.Select(d => d.Locked ? [] : p.Projects
            .Where(x => x.Id != d.Project && Person.Has(d.Skills, x.Skill)).Select(x => new Move(d.Id, x.Id)).ToList()).ToList();
        var depth = maxMoves;
        while (depth > 1 && Count(single, depth) > MostPlans) depth--;

        var (best, tried) = (now, 1);
        var plan = new List<Move>(depth);
        void Extend(int from)
        {
            stop.ThrowIfCancellationRequested();
            for (var i = from; i < single.Count; i++)
                foreach (var move in single[i])
                {
                    plan.Add(move);
                    // Adding a move can never refill a project, so an emptied one ends the branch.
                    if (!Emptied(plan, p.People[i].Project))
                    {
                        tried++;
                        var o = sim.Run(plan);
                        if (Compare(o, best) < 0) best = o;
                        if (plan.Count < depth) Extend(i + 1);
                    }
                    plan.RemoveAt(plan.Count - 1);
                }
        }
        Extend(0);
        return (best, tried, depth);
    }

    static double Count(List<List<Move>> single, int depth)
    {
        var plans = new double[depth + 1];
        plans[0] = 1;
        foreach (var options in single)
            for (var k = depth; k > 0; k--) plans[k] += plans[k - 1] * options.Count;
        return plans.Sum();
    }

    /// What a head count does: the right skill, taken from the projects with most weeks to spare. Licences and knowledge are not looked at.
    (Outcome?, string?) Grant(Ask ask, Outcome now)
    {
        if (p.Projects.Find(x => x.Id == ask.Project) is not { } project) throw new InputException($"{ask.Project} is not on the project list.");
        var spare = now.Landings.ToDictionary(l => l.Project, l => p.Projects.First(x => x.Id == l.Project).Due - (l.Finish ?? Simulation.Horizon + 1));
        var moves = new List<Move>();
        foreach (var person in p.People.Where(d => d.Project != project.Id).OrderByDescending(d => spare[d.Project]))
        {
            if (moves.Count >= Math.Clamp(ask.Count, 0, 10)) break;
            List<Move> next = [.. moves, new Move(person.Id, project.Id)];
            if (Blocked(next) is null) moves = next;
        }
        var note = moves.Count < ask.Count ? $"Only {moves.Count} of the {ask.Count} asked for can be moved." : null;
        return (sim.Run(moves), note);
    }

    List<Candidate> Candidates(string focus)
    {
        var skill = p.Projects.First(x => x.Id == focus).Skill;
        return [.. p.People.Where(d => d.Project != focus && Person.Has(d.Skills, skill)).Select(d =>
        {
            Move[] move = [new Move(d.Id, focus)];
            var why = Blocked(move);
            return new Candidate(d.Id, d.Project, why is null ? sim.Run(move) : null, why);
        }).OrderBy(c => c.Outcome is null).ThenBy(c => c.Outcome, Comparer<Outcome?>.Create((a, b) => a is null || b is null ? 0 : Compare(a, b)))];
    }

    /// For each hard date the plan keeps: how many more person-weeks the project can turn out to need.
    List<Margin> Margins(Outcome plan)
    {
        var margins = new List<Margin>();
        foreach (var x in p.Projects.Where(x => x.Hard && plan.Landings.First(l => l.Project == x.Id).WeeksLate == 0))
        {
            var extra = 0.0;
            while (extra < 100 && Lands(x, extra + 0.5, plan) <= x.Due) extra += 0.5;
            margins.Add(new Margin(x.Id, x.Due, extra));
        }
        return margins;
    }

    int Lands(Project x, double extra, Outcome plan)
    {
        var bigger = p with { Projects = [.. p.Projects.Select(y => y.Id == x.Id ? y with { Work = y.Work + extra } : y)] };
        return new Simulation(bigger).Run(plan.Moves).Landings.First(l => l.Project == x.Id).Finish ?? Simulation.Horizon + 1;
    }
}
