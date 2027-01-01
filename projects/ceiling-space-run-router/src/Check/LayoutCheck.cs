namespace Check;

// This library references nothing of the route finder, so a mistake there cannot hide itself here.
// All lengths are in inches. A point is the centre of a run in plan and its bottom in height.

public record Pt(double X, double Y, double Z);

public record Solid(string Name, double X0, double X1, double Y0, double Y1, double Z0, double Z1);

/// <param name="FallPerFoot">Inches of fall per foot of flat length; null for a run that is not a drain.</param>
public record CheckedRun(string Tag, double Width, double Height, double? FallPerFoot,
    (double X, double Y, double Z) Start, (double X, double Y, double Z) End, bool EndIsStack,
    IReadOnlyList<Pt> Path);

public static class LayoutCheck
{
    private const double Eps = 1e-6;

    public static List<string> Problems(double width, double depth, double height,
        IReadOnlyList<Solid> solids, IReadOnlyList<CheckedRun> runs)
    {
        var found = new List<string>();
        foreach (var r in runs)
        {
            if (r.Path.Count == 0) { found.Add($"{r.Tag} has no path"); continue; }
            Ends(r, found);
            Shape(r, found);
            var half = r.Width / 2;
            if (r.Path.Any(p => p.X - half < -Eps || p.X + half > width + Eps || p.Y - half < -Eps
                    || p.Y + half > depth + Eps || p.Z < -Eps || p.Z + r.Height > height + Eps))
                found.Add($"{r.Tag} leaves the ceiling space");
            foreach (var s in solids)
                if (Segments(r).Any(seg => Meets(seg, (new Pt(0, 0, 0), new Pt(0, 0, 0)),
                        (s.X0 - half, s.X1 + half), (s.Y0 - half, s.Y1 + half), (s.Z0 - r.Height, s.Z1))))
                    found.Add($"{r.Tag} cuts {s.Name}");
        }
        for (var i = 0; i < runs.Count; i++)
            for (var j = i + 1; j < runs.Count; j++)
                if (Overlap(runs[i], runs[j]))
                    found.Add($"{runs[i].Tag} and {runs[j].Tag} overlap");
        return found;
    }

    private static void Ends(CheckedRun r, List<string> found)
    {
        var first = r.Path[0];
        var last = r.Path[^1];
        if (!Same(first.X, r.Start.X) || !Same(first.Y, r.Start.Y) || !Same(first.Z, r.Start.Z))
            found.Add($"{r.Tag} does not reach its start");
        var high = r.EndIsStack ? last.Z <= r.End.Z + Eps : Same(last.Z, r.End.Z);
        if (!Same(last.X, r.End.X) || !Same(last.Y, r.End.Y) || !high)
            found.Add($"{r.Tag} does not reach its end");
    }

    private static void Shape(CheckedRun r, List<string> found)
    {
        foreach (var (a, b) in Segments(r))
        {
            var flat = Math.Abs(b.X - a.X) + Math.Abs(b.Y - a.Y);
            var rise = b.Z - a.Z;
            if (!Same(a.X, b.X) && !Same(a.Y, b.Y))
                found.Add($"{r.Tag} turns off square");
            if (r.FallPerFoot is not { } fall)
            {
                if (flat > Eps && Math.Abs(rise) > Eps) found.Add($"{r.Tag} slopes but is not a drain");
                continue;
            }
            if (rise > Eps) found.Add($"{r.Tag} rises");
            else if (-rise < fall * flat / 12 - Eps) found.Add($"{r.Tag} falls less than its slope");
        }
    }

    private static bool Overlap(CheckedRun a, CheckedRun b)
    {
        var w = (a.Width + b.Width) / 2;
        foreach (var x in Segments(a))
            foreach (var y in Segments(b))
                if (Meets(x, y, (-w, w), (-w, w), (-a.Height, b.Height)))
                    return true;
        return false;
    }

    private static IEnumerable<(Pt A, Pt B)> Segments(CheckedRun r) =>
        r.Path.Count == 1 ? [(r.Path[0], r.Path[0])] : r.Path.Zip(r.Path.Skip(1), (a, b) => (a, b));

    private static bool Same(double a, double b) => Math.Abs(a - b) < Eps;

    // Is there a point s on segment one and t on segment two whose difference lies inside the open box?
    // The answer is the unit square of (s, t) cut by six half-planes: anything left means yes.
    private static bool Meets((Pt A, Pt B) one, (Pt A, Pt B) two,
        (double Lo, double Hi) x, (double Lo, double Hi) y, (double Lo, double Hi) z)
    {
        var left = new List<(double S, double T)> { (0, 0), (1, 0), (1, 1), (0, 1) };
        var axes = new[]
        {
            (one.A.X - two.A.X, one.B.X - one.A.X, -(two.B.X - two.A.X), x),
            (one.A.Y - two.A.Y, one.B.Y - one.A.Y, -(two.B.Y - two.A.Y), y),
            (one.A.Z - two.A.Z, one.B.Z - one.A.Z, -(two.B.Z - two.A.Z), z),
        };
        foreach (var (c, s, t, range) in axes)
        {
            left = Clip(left, p => c + s * p.S + t * p.T - (range.Lo + Eps));
            left = Clip(left, p => range.Hi - Eps - (c + s * p.S + t * p.T));
            if (left.Count == 0) return false;
        }
        return true;
    }

    private static List<(double S, double T)> Clip(List<(double S, double T)> poly, Func<(double S, double T), double> inside)
    {
        var kept = new List<(double S, double T)>();
        for (var i = 0; i < poly.Count; i++)
        {
            var p = poly[i];
            var q = poly[(i + 1) % poly.Count];
            var a = inside(p);
            var b = inside(q);
            if (a >= 0) kept.Add(p);
            if ((a >= 0) != (b >= 0))
            {
                var f = a / (a - b);
                kept.Add((p.S + f * (q.S - p.S), p.T + f * (q.T - p.T)));
            }
        }
        return kept;
    }
}
