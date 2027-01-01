namespace Router;

public static class Sweep
{
    // A long sloped piece would be boxed far taller than it is, so pieces are at most this long.
    private const int Chunk = 4 * Units.Step;

    /// <summary>The space a routed run takes, as boxes that are never smaller than the run.</summary>
    public static List<Box> Boxes(RunSpec run, IReadOnlyList<P> path)
    {
        var boxes = new List<Box>();
        var i = 0;
        while (i < path.Count)
        {
            var from = path[i];
            var j = i + 1;
            while (j < path.Count && SameLine(from, path[i + 1], path[j - 1], path[j])
                   && Math.Abs(path[j].X - from.X) + Math.Abs(path[j].Y - from.Y) <= Chunk) j++;
            var to = path[Math.Max(i, j - 1)];
            boxes.Add(Hull(run, from, to));
            if (j >= path.Count) break;
            i = Math.Max(i + 1, j - 1);
        }
        return boxes;
    }

    private static bool SameLine(P a, P b, P c, P d) =>
        Math.Sign(b.X - a.X) == Math.Sign(d.X - c.X) && Math.Sign(b.Y - a.Y) == Math.Sign(d.Y - c.Y)
        && (b.X != a.X || b.Y != a.Y);

    private static Box Hull(RunSpec run, P a, P b)
    {
        var half = run.Width / 2;
        return new Box(Math.Min(a.X, b.X) - half, Math.Max(a.X, b.X) + half,
            Math.Min(a.Y, b.Y) - half, Math.Max(a.Y, b.Y) + half,
            Math.Min(a.Z, b.Z), Math.Max(a.Z, b.Z) + run.Height);
    }

    public static bool Collide(IReadOnlyList<Box> a, IReadOnlyList<Box> b)
    {
        foreach (var x in a)
            foreach (var y in b)
                if (x.Overlaps(y)) return true;
        return false;
    }

    /// <summary>Drops the points in the middle of a straight piece; heights stay exact.</summary>
    public static List<P> Corners(IReadOnlyList<P> path)
    {
        var kept = new List<P>();
        for (var i = 0; i < path.Count; i++)
        {
            if (i > 0 && i < path.Count - 1)
            {
                var a = kept[^1];
                var b = path[i];
                var c = path[i + 1];
                if (Straight(a, b, c)) continue;
            }
            kept.Add(path[i]);
        }
        return kept;
    }

    private static bool Straight(P a, P b, P c)
    {
        long ux = b.X - a.X, uy = b.Y - a.Y, uz = b.Z - a.Z, vx = c.X - b.X, vy = c.Y - b.Y, vz = c.Z - b.Z;
        return uy * vz == uz * vy && uz * vx == ux * vz && ux * vy == uy * vx && ux * vx + uy * vy + uz * vz > 0;
    }
}
