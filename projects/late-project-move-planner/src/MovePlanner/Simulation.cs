namespace MovePlanner;

/// Plays a portfolio forward week by week. Built once per portfolio, then run for thousands of plans.
public class Simulation
{
    public const int Horizon = 52;
    const double Tiny = 1e-9;

    readonly Portfolio p;
    readonly Dictionary<string, int> projectAt = [], personAt = [];
    readonly int[] home;
    readonly bool[,] knows, waits;

    public Simulation(Portfolio portfolio)
    {
        p = portfolio;
        for (var i = 0; i < p.Projects.Count; i++) projectAt[p.Projects[i].Id] = i;
        for (var i = 0; i < p.People.Count; i++) personAt[p.People[i].Id] = i;
        home = [.. p.People.Select(d => projectAt[d.Project])];
        knows = new bool[p.People.Count, p.Projects.Count];
        waits = new bool[p.People.Count, p.Projects.Count];
        for (var i = 0; i < p.People.Count; i++)
            for (var j = 0; j < p.Projects.Count; j++)
            {
                var (person, project) = (p.People[i], p.Projects[j]);
                knows[i, j] = home[i] == j || Person.Has(person.Knows, project.Id);
                waits[i, j] = project.Licensed && !Person.Has(person.Licences, project.Site);
            }
    }

    public Outcome Run(IReadOnlyList<Move> moves) => Play(moves, null, null);

    public List<WeekRow> Weeks(IReadOnlyList<Move> moves, string project)
    {
        var rows = new List<WeekRow>();
        Play(moves, projectAt[project], rows);
        return rows;
    }

    Outcome Play(IReadOnlyList<Move> moves, int? watched, List<WeekRow>? rows)
    {
        int people = home.Length, projects = p.Projects.Count;
        var target = new int[people];
        var joins = new int[people];
        var at = new int[people];
        var ramp = new double[people];
        var arrived = new bool[people];
        var productive = new int?[people];
        var left = new double[projects];
        var finish = new int?[projects];
        var known = new int[projects];
        var learning = new int[projects];

        for (var j = 0; j < projects; j++) left[j] = p.Projects[j].Work;
        for (var i = 0; i < people; i++) { target[i] = -1; at[i] = home[i]; }
        foreach (var m in moves)
        {
            int i = personAt[m.Person], j = projectAt[m.Project];
            target[i] = j;
            joins[i] = waits[i, j] ? Math.Max(2, p.Rules.LicenceWait + 1) : 2;
        }

        var open = projects;
        for (var week = 1; week <= Horizon && open > 0; week++)
        {
            Array.Clear(known);
            Array.Clear(learning);
            for (var i = 0; i < people; i++)
            {
                if (p.People[i].Ends < week) { at[i] = -1; continue; }
                if (target[i] >= 0 && week == joins[i] && finish[target[i]] is null)
                {
                    at[i] = target[i];
                    arrived[i] = true;
                    ramp[i] = knows[i, target[i]] ? p.Rules.RampKnown : p.Rules.RampNew;
                }
                else if (at[i] >= 0 && at[i] != home[i] && finish[at[i]] is not null)
                {
                    at[i] = home[i];
                    ramp[i] = p.Rules.RampKnown;
                }
                if (at[i] < 0 || finish[at[i]] is not null) continue;
                if (ramp[i] > Tiny) learning[at[i]]++;
                else
                {
                    known[at[i]]++;
                    if (at[i] == target[i]) productive[i] ??= week;
                }
            }
            for (var i = 0; i < people; i++)
                if (at[i] >= 0 && ramp[i] > Tiny && finish[at[i]] is null)
                    ramp[i] -= known[at[i]] > 0 ? 1 : 0.5;
            for (var j = 0; j < projects; j++)
            {
                if (finish[j] is not null) continue;
                var output = Math.Max(0, known[j] - p.Rules.Teaching * learning[j]);
                left[j] -= output;
                if (left[j] <= Tiny) { left[j] = 0; finish[j] = week; open--; }
                if (j == watched) rows!.Add(new WeekRow(week, known[j], learning[j], output, Math.Round(left[j], 2)));
            }
        }

        var landings = new List<Landing>(projects);
        int hardMissed = 0, hardWeeks = 0;
        double cost = 0;
        for (var j = 0; j < projects; j++)
        {
            var project = p.Projects[j];
            var late = Math.Max(0, (finish[j] ?? Horizon + 1) - project.Due);
            landings.Add(new Landing(project.Id, finish[j], late, late * project.LateCost));
            cost += late * project.LateCost;
            if (project.Hard && late > 0) { hardMissed++; hardWeeks += late; }
        }
        var details = new List<MoveDetail>(moves.Count);
        foreach (var m in moves)
        {
            int i = personAt[m.Person], j = projectAt[m.Project];
            details.Add(new MoveDetail(m.Person, p.People[i].Project, m.Project, joins[i], productive[i], knows[i, j], waits[i, j], arrived[i]));
        }
        return new Outcome([.. moves], details, landings, hardMissed, hardWeeks, cost, moves.Count * p.Rules.MoveCost);
    }
}
