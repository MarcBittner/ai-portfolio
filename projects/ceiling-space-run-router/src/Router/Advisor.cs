namespace Router;

/// <summary>Proven: no route exists. Gap: proven that these runs cannot all pass. Unsure: the search found none.</summary>
public enum Verdict { Proven, Gap, TimedOut, NotFound }

/// <summary>A change to the floor that was tried by routing it, with what that showed.</summary>
public record Fix(string Text, int? Height, string? Beam, int? Offset, int Fitted);

public record Miss(string Tag, Verdict Verdict, string Reason, IReadOnlyList<Fix> Fixes);

public static class Advisor
{
    public static readonly int[] Offsets = [24, -24, 48, -48, 72, -72, 96, -96]; // inches
    public const int MostLower = 8, Step = 2, MostRoom = 34; // inches, the steps the page offers

    public static bool RunsNorthSouth(Obstacle beam) => beam.Y1 - beam.Y0 > beam.X1 - beam.X0;

    public static Floor Move(Floor floor, string beam, int offsetInches)
    {
        var by = offsetInches * Units.Inch;
        return floor with
        {
            Obstacles = floor.Obstacles.Select(o => o.Name != beam || o.Kind != SteelKind.Beam ? o
                : RunsNorthSouth(o) ? o with { X0 = o.X0 + by, X1 = o.X1 + by }
                : o with { Y0 = o.Y0 + by, Y1 = o.Y1 + by }).ToList(),
        };
    }

    public static bool OnFloor(Floor floor) =>
        floor.Obstacles.All(o => o.X0 >= 0 && o.Y0 >= 0 && o.X1 <= floor.Width && o.Y1 <= floor.Depth);

    public static List<Miss> Explain(Floor floor, Solution solution, int millis = 5000,
        IReadOnlyDictionary<string, int>? moved = null)
    {
        var misses = new List<Miss>();
        var clock = new Deadline(millis);
        var counts = new Dictionary<string, int>();
        Proof? together = null;
        var lookedTogether = false;
        for (var i = 0; i < floor.Runs.Count; i++)
        {
            if (solution.Paths[i] is not null) continue;
            var run = floor.Runs[i];
            if (Prover.Alone(floor, run) is { } proof)
            {
                misses.Add(new Miss(run.Tag, Verdict.Proven, proof.Text, Fixes(floor, i, proof, solution, clock, moved, counts)));
                continue;
            }
            if (!lookedTogether)
            {
                together = Prover.Together(floor, floor.Runs.Where(r => Prover.Alone(floor, r) is null).ToList());
                lookedTogether = true;
            }
            if (together is not null && together.Text.Contains(run.Tag))
                misses.Add(new Miss(run.Tag, Verdict.Gap, together.Text, Fixes(floor, i, together, solution, clock, moved, counts)));
            else if (solution.TimedOut)
                misses.Add(new Miss(run.Tag, Verdict.TimedOut,
                    "no route was found within the time limit; this does not show that none exists", []));
            else
                misses.Add(new Miss(run.Tag, Verdict.NotFound,
                    "the search found no route beside the other runs; this does not show that none exists", []));
        }
        return misses;
    }

    // The smallest ceiling change and the smallest beam move that give this run a route, each
    // tried on the whole floor rather than reasoned about.
    private static List<Fix> Fixes(Floor floor, int run, Proof proof, Solution now, Deadline clock,
        IReadOnlyDictionary<string, int>? moved, Dictionary<string, int> counts)
    {
        var fixes = new List<Fix>();
        for (var lower = Step; lower <= MostLower && floor.Height / Units.Inch + lower <= MostRoom && !clock.Passed; lower += Step)
        {
            var changed = floor with { Height = floor.Height + lower * Units.Inch };
            if (Try(changed, run, now, clock) is null) continue;
            var fitted = Count($"h{lower}", changed, counts);
            var room = changed.Height / Units.Inch;
            fixes.Add(new Fix($"lower the ceiling by {lower} in (Room above ceiling: {room} in)", room, null, null, fitted));
            break;
        }
        var beams = floor.Obstacles.Where(o => o.Kind == SteelKind.Beam)
            .OrderByDescending(o => o.Name == proof.Blocker).ToList();
        foreach (var offset in Offsets)
        {
            foreach (var beam in beams)
            {
                if (clock.Passed) return fixes;
                var was = moved?.GetValueOrDefault(beam.Name) ?? 0;
                var to = was + offset;
                if (to != 0 && !Offsets.Contains(to)) continue;
                var changed = Move(floor, beam.Name, offset);
                if (!OnFloor(changed) || Try(changed, run, now, clock) is null) continue;
                var fitted = Count($"{beam.Name}{to}", changed, counts);
                var way = RunsNorthSouth(beam) ? to > 0 ? "east" : "west" : to > 0 ? "south" : "north";
                var text = to == 0 ? $"put beam {beam.Name} back as drawn"
                    : was == 0 ? $"move beam {beam.Name} {Math.Abs(to)} in {way}"
                    : $"set beam {beam.Name} to {Math.Abs(to)} in {way}";
                fixes.Add(new Fix(text, null, beam.Name, to, fitted));
                return fixes;
            }
        }
        return fixes;
    }

    // The count shown beside a fix is what the visitor gets after choosing it, so it is searched with the same limits.
    private static int Count(string key, Floor changed, Dictionary<string, int> counts) =>
        counts.TryGetValue(key, out var kept) ? kept : counts[key] = Solver.Solve(changed, Solver.Full).Fitted;

    private static int? Try(Floor changed, int run, Solution now, Deadline clock)
    {
        if (Prover.Alone(changed, changed.Runs[run]) is not null) return null;
        // The plain way often already shows it, at a fraction of the cost of the search.
        var result = Solver.Plain(changed, new Limits(Millis: 1500));
        if (result.Paths[run] is null || result.Fitted <= now.Fitted)
            result = Solver.Solve(changed, new Limits(Millis: 1200, Nodes: 60));
        return result.Paths[run] is not null && result.Fitted > now.Fitted ? result.Fitted : null;
    }
}
