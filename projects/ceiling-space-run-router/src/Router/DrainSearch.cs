namespace Router;

/// <summary>
/// A* for a drain. Its height is not a grid level: it falls by exactly its slope with each 6 in across,
/// may drop further, and never climbs. A place can be reached cheaper or higher, so both are kept.
/// </summary>
internal sealed class DrainSearch
{
    private const int Turn = 12 * Units.Inch;
    private const int MostLabels = 600_000;

    private record struct Label(int State, int G, int Z, int From);

    public List<P>? Find(Floor floor, RunSpec run, IReadOnlyList<Box> blockers, Deadline deadline)
    {
        var taken = new Taken(floor);
        int nx = taken.Nx, ny = taken.Ny;
        var startZ = run.StartZ(floor.Height);
        var highest = Math.Min(run.EndZ(floor.Height), floor.Height - run.Height);
        if (startZ < 0 || highest < 0) return null;

        // Taken heights (open ranges of the pipe's bottom) for each place and each 6 in move.
        var at = new List<(int Lo, int Hi)>?[nx * ny];
        var alongX = new List<(int Lo, int Hi)>?[nx * ny];
        var alongY = new List<(int Lo, int Hi)>?[nx * ny];
        var half = run.Width / 2;
        foreach (var b in blockers)
        {
            int x0 = b.X0 - half, x1 = b.X1 + half, y0 = b.Y0 - half, y1 = b.Y1 + half;
            var range = (b.Z0 - run.Height, b.Z1);
            var xn = Taken.Nodes(x0, x1, Units.Step, nx);
            var xe = Taken.Edges(x0, x1, Units.Step, nx);
            var yn = Taken.Nodes(y0, y1, Units.Step, ny);
            var ye = Taken.Edges(y0, y1, Units.Step, ny);
            Add(at, xn, yn, range, nx);
            Add(alongX, xe, yn, range, nx);
            Add(alongY, xn, ye, range, nx);
        }
        static bool Free(List<(int Lo, int Hi)>? ranges, int bottom, int top)
        {
            if (ranges is null) return true;
            foreach (var (lo, hi) in ranges)
                if (bottom < hi && top > lo) return false;
            return true;
        }

        int sx = run.Start.X / Units.Step, sy = run.Start.Y / Units.Step;
        int ex = run.End.X / Units.Step, ey = run.End.Y / Units.Step;
        bool Inside(int x, int y) => x >= 0 && y >= 0 && x < nx && y < ny
            && x * Units.Step >= half && x * Units.Step <= floor.Width - half
            && y * Units.Step >= half && y * Units.Step <= floor.Depth - half;
        if (!Inside(sx, sy) || !Inside(ex, ey) || !Free(at[sy * nx + sx], startZ, startZ)) return null;

        int Steps(int x, int y) => Math.Abs(x - ex) + Math.Abs(y - ey);

        var labels = new List<Label>();
        var best = new Dictionary<int, List<int>>();
        var open = new PriorityQueue<int, long>();

        void Offer(int x, int y, int dir, int g, int z, int from)
        {
            if (z - run.Fall * Steps(x, y) < 0) return; // it could never reach the stack
            var state = (y * nx + x) * 7 + dir;
            if (!best.TryGetValue(state, out var list)) best[state] = list = [];
            // A label makes another needless only if it could become it: same height for no more cost,
            // or enough cheaper to pay for the drop between them through clear space.
            var here = at[y * nx + x];
            bool Covers(int ag, int az, int bg, int bz) =>
                az == bz ? ag <= bg : az > bz && ag + Turn < bg && Free(here, bz, az);
            foreach (var i in list)
                if (Covers(labels[i].G, labels[i].Z, g, z)) return;
            list.RemoveAll(i => Covers(g, z, labels[i].G, labels[i].Z));
            list.Add(labels.Count);
            labels.Add(new Label(state, g, z, from));
            var f = g + Steps(x, y) * Units.Step;
            open.Enqueue(labels.Count - 1, ((long)f << 32) - g);
        }

        Offer(sx, sy, 0, 0, startZ, -1);
        var popped = 0;
        while (open.TryDequeue(out var index, out _))
        {
            if ((++popped & 1023) == 0 && (deadline.Passed || labels.Count > MostLabels)) return null;
            var (state, g, z, _) = labels[index];
            if (!best[state].Contains(index)) continue;
            int node = state / 7, dir = state % 7, x = node % nx, y = node / nx;
            if (x == ex && y == ey && z <= highest) return Path(labels, index, nx);
            for (var next = 1; next <= 4; next++)
            {
                if (dir is >= 1 and <= 4 && next == ((dir - 1) ^ 1) + 1) continue;
                int tx = x + (next == 1 ? 1 : next == 2 ? -1 : 0), ty = y + (next == 3 ? 1 : next == 4 ? -1 : 0);
                if (!Inside(tx, ty)) continue;
                var low = z - run.Fall;
                var edges = next <= 2 ? alongX : alongY;
                var edge = Math.Min(y, ty) * nx + Math.Min(x, tx);
                if (low < 0 || !Free(edges[edge], low, z)) continue;
                Offer(tx, ty, next, g + Units.Step + (dir != 0 && dir != next ? Turn : 0), low, index);
            }
            // Drop: one inch, or to just under whatever is next door, or to the height of the stack.
            var targets = new HashSet<int> { z - Units.ZStep, highest, 0 };
            foreach (var near in new[] { alongX[node], alongY[node], x > 0 ? alongX[node - 1] : null, y > 0 ? alongY[node - nx] : null })
                if (near is not null)
                    foreach (var (lo, _) in near) targets.Add(lo);
            foreach (var to in targets)
                if (to >= 0 && to < z && Free(at[node], to, z))
                    Offer(x, y, dir, g + Turn, to, index); // one fitting, however far it drops
        }
        return null;
    }

    private static void Add(List<(int, int)>?[] into, (int From, int To) x, (int From, int To) y, (int, int) range, int nx)
    {
        for (var j = y.From; j <= y.To; j++)
            for (var i = x.From; i <= x.To; i++)
                (into[j * nx + i] ??= []).Add(range);
    }

    private static List<P> Path(List<Label> labels, int index, int nx)
    {
        var path = new List<P>();
        for (var i = index; i >= 0; i = labels[i].From)
        {
            var node = labels[i].State / 7;
            path.Add(new P(node % nx * Units.Step, node / nx * Units.Step, labels[i].Z));
        }
        path.Reverse();
        return path;
    }
}
