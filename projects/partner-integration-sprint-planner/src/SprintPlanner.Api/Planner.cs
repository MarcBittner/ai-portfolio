namespace SprintPlanner;

public record Left(string Id, string Reason);
public record Draft(List<(string Id, string Assignee)> Picked, List<Left> Left);
public record Problem(string Id, string Text);
public record Forecast(string Id, string Name, int TargetSprint, DateOnly TargetDate, int? ForecastSprint,
    DateOnly? ForecastDate, int OpenPoints, string Status, string? LastItem);

public static class Planner
{
    public static int Capacity(Person p) => p.Days * 8 / 10;

    public static Draft Fill(IReadOnlyList<Item> items, IReadOnlyList<Person> people, int sprint)
    {
        var free = people.ToDictionary(p => p.Id, Capacity);
        var covered = items.Where(i => i.Done).Select(i => i.Id).ToHashSet();
        var picked = new List<(string, string)>();
        var left = new List<Left>();
        var queue = items.Where(i => !i.Done).OrderBy(i => i.Rank).ToList();
        var progress = true;

        while (progress)
        {
            progress = false;
            foreach (var item in queue.ToList())
            {
                if (item.Blocker is not null && sprint < item.BlockedUntil) continue;
                if (item.DependsOn is not null && !covered.Contains(item.DependsOn)) continue;
                var person = people.Where(p => p.Team == item.Team && free[p.Id] >= item.Points)
                    .OrderByDescending(p => free[p.Id]).ThenBy(p => p.Id).FirstOrDefault();
                if (person is null) continue;
                free[person.Id] -= item.Points;
                covered.Add(item.Id);
                picked.Add((item.Id, person.Id));
                queue.Remove(item);
                progress = true;
                break;
            }
        }

        foreach (var item in queue)
        {
            var most = people.Where(p => p.Team == item.Team).Select(p => free[p.Id]).DefaultIfEmpty(0).Max();
            left.Add(new Left(item.Id,
                item.Blocker is not null && sprint < item.BlockedUntil ? $"Blocked: {item.Blocker}"
                : item.DependsOn is not null && !covered.Contains(item.DependsOn) ? $"Waits for {item.DependsOn}"
                : $"No room in {item.Team}: needs {item.Points} points, most free is {most}"));
        }
        return new Draft(picked, left);
    }

    public static List<Problem> Check(IReadOnlyList<Item> items, IReadOnlyList<Person> people)
    {
        var problems = new List<Problem>();
        var byId = items.ToDictionary(i => i.Id);
        var committed = items.Where(i => i.InSprint && !i.Done).OrderBy(i => i.Rank).ToList();
        foreach (var i in committed)
        {
            if (i.Blocker is not null && Sprints.Current < i.BlockedUntil)
                problems.Add(new(i.Id, $"{i.Id} is committed but blocked: {i.Blocker}"));
            if (i.DependsOn is { } d && !byId[d].Done && !byId[d].InSprint)
                problems.Add(new(i.Id, $"{i.Id} needs {d}, which is not in this sprint"));
            if (i.Assignee is null)
                problems.Add(new(i.Id, $"{i.Id} has no owner"));
        }
        foreach (var p in people)
        {
            var load = committed.Where(i => i.Assignee == p.Id).Sum(i => i.Points);
            if (load > Capacity(p))
                problems.Add(new(p.Id, $"{p.Name} has {load} points and room for {Capacity(p)}"));
        }
        return problems;
    }

    // Sprint 14 is the committed board; later sprints are filled by the same rules as Fill.
    public static List<Forecast> Roadmap(IReadOnlyList<Item> items, IReadOnlyList<Person> people,
        IReadOnlyList<Objective> objectives)
    {
        var byId = items.ToDictionary(i => i.Id);
        var landed = new Dictionary<string, int>();
        var state = items.ToList();

        var firm = state.Where(i => i.Done).Select(i => i.Id).ToHashSet();
        var load = new Dictionary<string, int>();
        var moved = true;
        while (moved)
        {
            moved = false;
            foreach (var i in state.Where(i => i.InSprint && !i.Done && !firm.Contains(i.Id)).OrderBy(i => i.Rank))
            {
                var owner = people.FirstOrDefault(p => p.Id == i.Assignee);
                if (owner is null) continue;
                if (i.Blocker is not null && Sprints.Current < i.BlockedUntil) continue;
                if (i.DependsOn is not null && !firm.Contains(i.DependsOn)) continue;
                if (load.GetValueOrDefault(owner.Id) + i.Points > Capacity(owner)) continue;
                load[owner.Id] = load.GetValueOrDefault(owner.Id) + i.Points;
                firm.Add(i.Id);
                landed[i.Id] = Sprints.Current;
                moved = true;
                break;
            }
        }
        state = state.Select(i => i with { Done = firm.Contains(i.Id) }).ToList();

        for (var sprint = Sprints.Current + 1; sprint <= Sprints.Current + 12 && state.Any(i => !i.Done); sprint++)
        {
            var ids = Fill(state, people, sprint).Picked.Select(p => p.Id).ToHashSet();
            foreach (var id in ids) landed[id] = sprint;
            state = state.Select(i => ids.Contains(i.Id) ? i with { Done = true } : i).ToList();
        }

        return objectives.Select(o =>
        {
            var open = items.Where(i => i.Objective == o.Id && !i.Done).ToList();
            var never = open.FirstOrDefault(i => !landed.ContainsKey(i.Id));
            var last = never ?? open.OrderByDescending(i => landed[i.Id]).ThenBy(i => byId[i.Id].Rank).FirstOrDefault();
            int? at = never is not null ? null : last is null ? Sprints.Current : landed[last.Id];
            var status = at is null ? $"No date: {never!.Id} fits nobody" : at > o.TargetSprint ? $"Late by {at - o.TargetSprint} sprint{(at - o.TargetSprint > 1 ? "s" : "")}" : "On time";
            return new Forecast(o.Id, o.Name, o.TargetSprint, Sprints.Ends(o.TargetSprint), at,
                at is null ? null : Sprints.Ends(at.Value), open.Sum(i => i.Points), status, never is null ? last?.Id : null);
        }).ToList();
    }
}
