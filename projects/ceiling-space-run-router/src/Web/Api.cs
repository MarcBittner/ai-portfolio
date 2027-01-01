using Check;
using Router;

namespace Web;

public record RouteRequest(string? Version, string? Scan, int? Height, Dictionary<string, int>? Moves, Dictionary<string, int>? Typed);

public record FieldView(string Key, string Name, int? Value, int? Typed, string Seen, int Confidence, int[] Box, int[] Allowed);

public record RowView(string Tag, string Kind, bool TagRead, IReadOnlyList<FieldView> Fields);

public record RunView(string Tag, string Kind, int? Width, int? Height, double[] Start, double[] End,
    IReadOnlyList<double[]>? Path, int? LengthIn, string State);

public record SolidView(string Name, string Kind, double X, double Y, double W, double D, double Bottom, double Top, bool NorthSouth);

public record Answer(int Total, int Fitted, int Height, string Drawing, IReadOnlyList<RowView> Schedule,
    IReadOnlyList<SolidView> Steel, IReadOnlyList<RunView> Runs, IReadOnlyList<Miss> Misses, IReadOnlyList<string> Held,
    int PlainFitted, int Millis, IReadOnlyList<string> CheckerProblems, int Width, int Depth);

public static class Api
{
    public static readonly int[] Heights = [22, 24, 26, 28, 30, 32, 34];

    private static double In(int ticks) => ticks / (double)Units.Inch;

    /// <summary>Null and a reason when the request asks for something the page does not offer.</summary>
    public static (Answer? Answer, string? Refused) Route(RouteRequest request, Drawings drawings)
    {
        var version = request.Version ?? "A";
        var scan = request.Scan ?? "clean";
        var height = request.Height ?? SampleFloor.Height;
        if (version is not ("A" or "B")) return (null, "The drawing version is A or B.");
        if (scan is not ("clean" or "smudged")) return (null, "The scan is clean or smudged.");
        if (!Heights.Contains(height)) return (null, "That ceiling height is not offered.");
        var moves = request.Moves ?? [];
        var typed = request.Typed ?? [];
        if (moves.Count > 10 || typed.Count > 40) return (null, "Too many changes in one request.");

        var rows = drawings.Read(version, scan);
        var keys = rows.SelectMany(r => r.Fields.Select(f => $"{r.Tag}.{f.Name}")).ToHashSet();
        var sizes = new Dictionary<string, (int W, int H)>();
        var schedule = new List<RowView>();
        var held = new List<string>();
        foreach (var row in rows)
        {
            var kind = SampleFloor.KindOf(row.Tag);
            var values = new List<int>();
            var views = new List<FieldView>();
            foreach (var f in row.Fields)
            {
                var key = $"{row.Tag}.{f.Name}";
                var allowed = kind switch
                {
                    RunKind.Duct => f.Name == "width" ? Catalog.DuctWidths : Catalog.DuctHeights,
                    RunKind.Drain => Catalog.DrainSizes,
                    _ => Catalog.ConduitSizes,
                };
                int? by = typed.TryGetValue(key, out var t) ? t : null;
                if (by is { } v && !allowed.Contains(v)) return (null, $"{v} in is not a catalog size for {row.Tag}.");
                if ((by ?? f.Value) is { } use) values.Add(use);
                views.Add(new FieldView(key, f.Name, f.Value, by, f.Seen, (int)f.Confidence, [f.X, f.Y, f.W, f.H], allowed));
            }
            schedule.Add(new RowView(row.Tag, Text.Kind(kind), row.TagRead, views));
            // A row whose tag could not be read is used only after a person confirms a size in it.
            var confirmed = row.TagRead || row.Fields.Any(f => typed.ContainsKey($"{row.Tag}.{f.Name}"));
            if (values.Count == row.Fields.Count && confirmed)
                sizes[row.Tag] = kind == RunKind.Duct ? (values[0], values[1]) : (values[0], values[0]);
            else held.Add(row.Tag);
        }
        if (typed.Keys.Any(k => !keys.Contains(k))) return (null, "There is no such size on this drawing.");

        var floor = SampleFloor.With(sizes, height);
        foreach (var (beam, offset) in moves)
        {
            if (!floor.Obstacles.Any(o => o.Name == beam && o.Kind == SteelKind.Beam)) return (null, "There is no such beam.");
            if (offset != 0 && !Advisor.Offsets.Contains(offset)) return (null, "That beam move is not offered.");
            floor = Advisor.Move(floor, beam, offset);
        }
        if (!Advisor.OnFloor(floor)) return (null, "That move would push the beam off the floor.");

        var clock = System.Diagnostics.Stopwatch.StartNew();
        var solution = Solver.Solve(floor, new Limits(Millis: 4000, Nodes: 400));
        var millis = (int)clock.ElapsedMilliseconds;
        var misses = Advisor.Explain(floor, solution);
        var problems = Judge(floor, solution);

        var runs = SampleFloor.Tags.Select(tag =>
        {
            var i = floor.Runs.ToList().FindIndex(r => r.Tag == tag);
            var ghost = SampleFloor.With(SampleFloor.Tags.ToDictionary(t => t, _ => (2, 2)), height).Runs.Single(r => r.Tag == tag);
            var spec = i < 0 ? ghost : floor.Runs[i];
            double[] Point(Conn c, int z) => [In(c.X), In(c.Y), In(z)];
            var path = i < 0 ? null : solution.Paths[i];
            return new RunView(tag, Text.Kind(spec.Kind), i < 0 ? null : (int)In(spec.Width), i < 0 ? null : (int)In(spec.Height),
                Point(spec.Start, spec.StartZ(floor.Height)), Point(spec.End, spec.EndZ(floor.Height)),
                path?.Select(p => new[] { In(p.X), In(p.Y), In(p.Z) }).ToList(),
                path is null ? null : (int)Math.Round(Length(path)), i < 0 ? "held" : path is null ? "missing" : "routed");
        }).ToList();
        var steel = floor.Obstacles.Select(o =>
        {
            var b = o.At(floor.Height);
            return new SolidView(o.Name, o.Kind.ToString().ToLowerInvariant(), In(b.X0), In(b.Y0), In(b.X1 - b.X0),
                In(b.Y1 - b.Y0), In(b.Z0), In(b.Z1), Advisor.RunsNorthSouth(o));
        }).ToList();

        return (new Answer(SampleFloor.Tags.Count, solution.Fitted, height, $"drawings/schedule-{version}-{scan}.png", schedule,
            steel, runs, misses, held, solution.PlainFitted, millis, problems, SampleFloor.Width, SampleFloor.Depth), null);
    }

    private static double Length(IReadOnlyList<P> path) =>
        path.Zip(path.Skip(1), (a, b) => Math.Sqrt(Math.Pow(b.X - a.X, 2) + Math.Pow(b.Y - a.Y, 2) + Math.Pow(b.Z - a.Z, 2))).Sum() / Units.Inch;

    // The finder's answer goes to the checker as plain inches; the checker knows nothing else about it.
    public static List<string> Judge(Floor floor, Solution solution)
    {
        var solids = floor.Obstacles.Select(o =>
        {
            var b = o.At(floor.Height);
            return new Solid(o.Name, In(b.X0), In(b.X1), In(b.Y0), In(b.Y1), In(b.Z0), In(b.Z1));
        }).ToList();
        var runs = floor.Runs.Select((r, i) => (r, path: solution.Paths[i])).Where(x => x.path is not null).Select(x =>
            new CheckedRun(x.r.Tag, In(x.r.Width), In(x.r.Height),
                x.r.Kind == RunKind.Drain ? x.r.Fall * 2 / 16.0 : null,
                (In(x.r.Start.X), In(x.r.Start.Y), In(x.r.StartZ(floor.Height))),
                (In(x.r.End.X), In(x.r.End.Y), In(x.r.EndZ(floor.Height))), x.r.Kind == RunKind.Drain,
                x.path!.Select(p => new Pt(In(p.X), In(p.Y), In(p.Z))).ToList())).ToList();
        return LayoutCheck.Problems(In(floor.Width), In(floor.Depth), In(floor.Height), solids, runs);
    }
}
