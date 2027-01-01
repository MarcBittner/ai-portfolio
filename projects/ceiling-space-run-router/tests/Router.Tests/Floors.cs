using Check;
using Router;

namespace Router.Tests;

internal static class Make
{
    public const int In = Units.Inch;

    public static Floor Floor(int width, int depth, int height, Obstacle[] steel, params RunSpec[] runs) =>
        new(width * In, depth * In, height * In, steel, runs);

    public static Obstacle Beam(string name, int x, int wide, int y0, int y1, int drop) =>
        new(name, SteelKind.Beam, x * In, (x + wide) * In, y0 * In, y1 * In, drop * In);

    public static RunSpec Duct(string tag, int w, int h, (int X, int Y) a, (int X, int Y) b) =>
        new(tag, RunKind.Duct, w * In, h * In, new Conn(a.X * In, a.Y * In, 0), new Conn(b.X * In, b.Y * In, 0));

    public static RunSpec Drain(string tag, int d, (int X, int Y, int Below) a, (int X, int Y, int Below) b, int fall = 2) =>
        new(tag, RunKind.Drain, d * In, d * In, new Conn(a.X * In, a.Y * In, a.Below * In),
            new Conn(b.X * In, b.Y * In, b.Below * In), fall);

    /// <summary>Hands the finder's answer to the checker, which knows nothing about the finder.</summary>
    public static List<string> Judge(Floor f, Solution s)
    {
        static double D(int v) => v / (double)In;
        var solids = f.Obstacles.Select(o => o.At(f.Height))
            .Zip(f.Obstacles, (b, o) => new Solid(o.Name, D(b.X0), D(b.X1), D(b.Y0), D(b.Y1), D(b.Z0), D(b.Z1))).ToList();
        var runs = f.Runs.Select((r, i) => (r, path: s.Paths[i])).Where(x => x.path is not null).Select(x =>
            new CheckedRun(x.r.Tag, D(x.r.Width), D(x.r.Height), x.r.Kind == RunKind.Drain ? x.r.Fall * 2 / 16.0 : null,
                (D(x.r.Start.X), D(x.r.Start.Y), D(x.r.StartZ(f.Height))),
                (D(x.r.End.X), D(x.r.End.Y), D(x.r.EndZ(f.Height))), x.r.Kind == RunKind.Drain,
                x.path!.Select(p => new Pt(D(p.X), D(p.Y), D(p.Z))).ToList())).ToList();
        return LayoutCheck.Problems(D(f.Width), D(f.Depth), D(f.Height), solids, runs);
    }
}
