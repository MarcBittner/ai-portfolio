namespace Router;

/// <summary>Why something cannot be, and the piece of steel it turns on (empty when no single one).</summary>
public record Proof(string Blocker, string Text);

/// <summary>
/// Proofs that hold for any right-angle route, not only for routes on the search grid. No proof
/// here means nothing: the search may still fail to find a route.
/// </summary>
public static class Prover
{
    public static Proof? Alone(Floor floor, RunSpec run)
    {
        var startZ = run.StartZ(floor.Height);
        var endZ = run.EndZ(floor.Height);
        if (startZ < 0 || endZ < 0)
            return new Proof("", $"its {(startZ < 0 ? "start" : "end")} connection sits {Text.Length(-Math.Min(startZ, endZ))} below the ceiling line");
        foreach (var o in floor.Obstacles)
            foreach (var (conn, z, which) in new[] { (run.Start, startZ, "start"), (run.End, run.Kind == RunKind.Drain ? 0 : endZ, "end") })
                if (Around(run, conn, z).Overlaps(o.At(floor.Height)))
                    return new Proof(o.Name, $"its {which} connection is inside {Text.Name(o)}");
        if (run.Kind == RunKind.Drain && Slope(run, startZ) is { } slope) return slope;
        if (Connected(floor, run, floor.Obstacles))
            return run.Kind == RunKind.Drain ? SlopeUnder(floor, run, startZ) : null;

        foreach (var o in floor.Obstacles.OrderByDescending(o => o.Kind == SteelKind.Beam))
        {
            if (!Connected(floor, run, floor.Obstacles.Where(x => x != o).ToList())) continue;
            var under = floor.Height - o.Drop;
            if (o.Kind == SteelKind.Beam && under < run.Height)
                return new Proof(o.Name, $"{o.Name} {(under > 0 ? $"leaves {Text.Length(under)} under it" : "leaves nothing under it")} and the {Text.Kind(run.Kind)} needs {Text.Length(run.Height)}, with no way round");
            return new Proof(o.Name, $"{Text.Name(o)} closes every way from its start to its end");
        }
        return new Proof("", "the steel and the no-go zone together close every way from its start to its end");
    }

    private static Proof? Slope(RunSpec run, int startZ)
    {
        // No right-angle route is shorter than this, so no route needs less fall.
        var flat = Math.Abs(run.Start.X - run.End.X) + Math.Abs(run.Start.Y - run.End.Y);
        var need = (int)((long)flat * run.Fall / Units.Step);
        return need <= startZ
            ? null
            : new Proof("", $"it has to fall at least {Text.Length(need)} over {flat / (12 * Units.Inch)} ft and starts only {Text.Length(startZ)} above the ceiling");
    }

    // A drain that must pass under a beam crossing the whole floor is no higher there than the
    // opening allows, and still has to fall all the way from the near face of the beam to its stack.
    private static Proof? SlopeUnder(Floor floor, RunSpec run, int startZ)
    {
        var half = run.Width / 2;
        foreach (var o in floor.Obstacles.Where(o => o.Kind == SteelKind.Beam))
        {
            var northSouth = o.Y0 <= 0 && o.Y1 >= floor.Depth;
            var eastWest = o.X0 <= 0 && o.X1 >= floor.Width;
            if (!northSouth && !eastWest) continue;
            var (from, to, lo, hi) = northSouth ? (run.Start.X, run.End.X, o.X0, o.X1) : (run.Start.Y, run.End.Y, o.Y0, o.Y1);
            int flat;
            if (from < lo && to > hi) flat = to - (lo - half);
            else if (from > hi && to < lo) flat = hi + half - to;
            else continue;
            var room = Math.Min(startZ, floor.Height - o.Drop - run.Height);
            var need = (int)Math.Ceiling((double)flat * run.Fall / Units.Step);
            if (room >= 0 && need > room)
                return new Proof(o.Name, $"it can only pass under {o.Name} {Text.Length(room)} above the ceiling, and from there to its stack it still has to fall at least {Text.Length(need)}");
        }
        return null;
    }

    private static Box Around(RunSpec run, Conn c, int z) =>
        new(c.X - run.Width / 2, c.X + run.Width / 2, c.Y - run.Width / 2, c.Y + run.Width / 2, z, z + run.Height);

    // Flood fill over every distinct region of the space the run's centre could be in. The cuts lie
    // on the faces of the steel grown by the run's size, so no gap falls between grid lines.
    private static bool Connected(Floor floor, RunSpec run, IReadOnlyList<Obstacle> steel)
    {
        var half = run.Width / 2;
        var startZ = run.StartZ(floor.Height);
        var endZ = run.EndZ(floor.Height);
        var drain = run.Kind == RunKind.Drain;
        int x0 = half, x1 = floor.Width - half, y0 = half, y1 = floor.Depth - half, z1 = floor.Height - run.Height;
        if (x1 < x0 || y1 < y0 || z1 < 0) return false;
        var boxes = steel.Select(o => o.At(floor.Height))
            .Select(b => new Box(b.X0 - half, b.X1 + half, b.Y0 - half, b.Y1 + half, b.Z0 - run.Height, b.Z1)).ToList();

        static int[] Cuts(int lo, int hi, IEnumerable<int> at) =>
            at.Append(lo).Append(hi).Where(v => v >= lo && v <= hi).Distinct().Order().ToArray();
        var xs = Cuts(x0, x1, boxes.SelectMany(b => new[] { b.X0, b.X1 }).Append(run.Start.X).Append(run.End.X));
        var ys = Cuts(y0, y1, boxes.SelectMany(b => new[] { b.Y0, b.Y1 }).Append(run.Start.Y).Append(run.End.Y));
        var zs = Cuts(0, z1, boxes.SelectMany(b => new[] { b.Z0, b.Z1 }).Append(startZ).Append(Math.Min(endZ, z1)));

        // Element 2i is the cut itself, 2i+1 the open piece above it.
        int nx = xs.Length * 2 - 1, ny = ys.Length * 2 - 1, nz = zs.Length * 2 - 1;
        var closed = new bool[nx * ny * nz];
        static (int, int) Range(int[] cuts, int lo, int hi)
        {
            int from = int.MaxValue, to = -1;
            for (var i = 0; i < cuts.Length * 2 - 1; i++)
            {
                var twice = cuts[i / 2] + cuts[(i + 1) / 2];
                if (twice > 2L * lo && twice < 2L * hi) { from = Math.Min(from, i); to = i; }
            }
            return (from, to);
        }
        foreach (var b in boxes)
        {
            var (xa, xb) = Range(xs, b.X0, b.X1);
            var (ya, yb) = Range(ys, b.Y0, b.Y1);
            var (za, zb) = Range(zs, b.Z0, b.Z1);
            for (var k = za; k <= zb; k++)
                for (var j = ya; j <= yb; j++)
                    for (var i = xa; i <= xb; i++)
                        closed[(k * ny + j) * nx + i] = true;
        }

        int At(int[] cuts, int v) => Array.IndexOf(cuts, v) * 2;
        var start = (At(zs, startZ) * ny + At(ys, run.Start.Y)) * nx + At(xs, run.Start.X);
        if (startZ > z1 || closed[start]) return false;
        var goalX = At(xs, run.End.X);
        var goalY = At(ys, run.End.Y);
        var goalZ = At(zs, Math.Min(endZ, z1));
        var queue = new Queue<int>();
        queue.Enqueue(start);
        closed[start] = true;
        Span<int> stride = [1, nx, nx * ny];
        Span<int> size = [nx, ny, nz];
        Span<int> pos = stackalloc int[3];
        while (queue.TryDequeue(out var cell))
        {
            pos[0] = cell % nx;
            pos[1] = cell / nx % ny;
            pos[2] = cell / (nx * ny);
            if (pos[0] == goalX && pos[1] == goalY && (drain ? pos[2] <= goalZ : pos[2] == goalZ)) return true;
            for (var axis = 0; axis < 3; axis++)
                for (var sign = -1; sign <= 1; sign += 2)
                {
                    if (drain && axis == 2 && sign > 0) continue; // a drain never climbs
                    var to = pos[axis] + sign;
                    if (to < 0 || to >= size[axis]) continue;
                    var next = cell + sign * stride[axis];
                    if (closed[next]) continue;
                    closed[next] = true;
                    queue.Enqueue(next);
                }
        }
        return false;
    }

    /// <summary>A narrow place too small for all the runs that have to cross it at once.</summary>
    public static Proof? Together(Floor floor, IReadOnlyList<RunSpec> runs)
    {
        foreach (var alongX in new[] { true, false })
        {
            var faces = floor.Obstacles.SelectMany(o => alongX ? new[] { o.X0, o.X1 } : [o.Y0, o.Y1])
                .Distinct().Order().ToList();
            for (var f = 0; f + 1 < faces.Count; f++)
            {
                var at = (faces[f] + faces[f + 1]) / 2;
                if (Cut(floor, runs, alongX, at) is { } proof) return proof;
            }
        }
        return null;
    }

    private static Proof? Cut(Floor floor, IReadOnlyList<RunSpec> runs, bool alongX, int at)
    {
        var across = runs.Where(r =>
        {
            var (a, b) = alongX ? (r.Start.X, r.End.X) : (r.Start.Y, r.End.Y);
            return Math.Min(a, b) < at && Math.Max(a, b) > at;
        }).ToList();
        if (across.Count < 2) return null;
        var here = floor.Obstacles.Where(o => alongX ? o.X0 < at && o.X1 > at : o.Y0 < at && o.Y1 > at).ToList();
        if (here.Count == 0) return null;

        // The cut seen face on, in strips: how much clear height each has, in one or two pieces.
        var length = alongX ? floor.Depth : floor.Width;
        var edges = here.SelectMany(o => alongX ? new[] { o.Y0, o.Y1 } : [o.X0, o.X1]).Append(0).Append(length)
            .Distinct().Order().ToList();
        var strips = new List<(int Width, int Clear)>();
        for (var i = 0; i + 1 < edges.Count; i++)
        {
            var mid = (edges[i] + edges[i + 1]) / 2;
            var top = floor.Height;
            foreach (var o in here)
            {
                var (lo, hi) = alongX ? (o.Y0, o.Y1) : (o.X0, o.X1);
                if (lo < mid && hi > mid) top = Math.Min(top, o.At(floor.Height).Z0);
            }
            strips.Add((edges[i + 1] - edges[i], Math.Max(0, top)));
        }

        var names = string.Join(" and ", here.Select(o => o.Name).Order());
        var tags = string.Join(", ", across.Select(r => r.Tag));
        var area = strips.Sum(s => (long)s.Width * s.Clear);
        if (across.Sum(r => (long)r.Width * r.Height) > area)
            return new Proof(here[0].Name, $"{tags} all have to pass {names}, and together they are larger than the opening");

        var clearest = strips.Max(s => s.Clear);
        // Runs over half the clear height cannot go one above another: they need widths side by side.
        var tall = across.Where(r => r.Height * 2 > clearest).ToList();
        if (tall.Count < 2) return null;
        var shortest = tall.Min(r => r.Height);
        var room = strips.Where(s => s.Clear >= shortest).Sum(s => s.Width);
        var wide = tall.Sum(r => r.Width);
        return wide > room
            ? new Proof(here[0].Name, $"{string.Join(", ", tall.Select(r => r.Tag))} all have to pass {names}; too tall to stack, side by side they need {Text.Length(wide)} and there is {Text.Length(room)}")
            : null;
    }
}
