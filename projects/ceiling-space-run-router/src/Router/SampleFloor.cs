namespace Router;

/// <summary>One made-up floor, 40 ft by 24 ft. The sizes of its runs come from the drawing schedule.</summary>
public static class SampleFloor
{
    public const int Width = 480, Depth = 288, Height = 26; // inches

    private record Place(string Tag, RunKind Kind, (int X, int Y, int Below) From, (int X, int Y, int Below) To);

    private static readonly Place[] Places =
    [
        new("S-1", RunKind.Duct, (24, 48, 0), (384, 96, 0)),
        new("S-2", RunKind.Duct, (24, 120, 0), (378, 36, 0)),
        new("S-3", RunKind.Duct, (24, 192, 0), (390, 246, 0)),
        new("S-4", RunKind.Duct, (24, 246, 0), (372, 168, 0)),
        new("D-1", RunKind.Drain, (96, 18, 2), (222, 270, 12)),
        new("D-2", RunKind.Drain, (360, 270, 2), (210, 12, 12)),
        new("D-3", RunKind.Drain, (330, 222, 2), (450, 192, 20)),
        new("D-4", RunKind.Drain, (66, 270, 2), (108, 84, 10)),
        new("C-1", RunKind.Conduit, (12, 12, 2), (390, 204, 2)),
        new("C-2", RunKind.Conduit, (12, 156, 2), (390, 12, 2)),
        new("C-3", RunKind.Conduit, (12, 222, 4), (396, 132, 4)),
        new("C-4", RunKind.Conduit, (12, 276, 4), (474, 60, 4)),
    ];

    public static IReadOnlyList<string> Tags => Places.Select(p => p.Tag).ToList();

    public static RunKind KindOf(string tag) => Places.Single(p => p.Tag == tag).Kind;

    public static IReadOnlyList<Obstacle> Steel { get; } =
    [
        Beam("B-1", 144, 6, 12),
        Beam("B-2", 282, 6, 12),
        Beam("B-3", 408, 8, 24),
        Block("K-1", SteelKind.Column, 141, 138, 12, 12),
        Block("K-2", SteelKind.Column, 279, 138, 12, 12),
        Block("Z-1", SteelKind.Zone, 198, 96, 48, 72),
    ];

    private static Obstacle Beam(string name, int x, int wide, int drop) =>
        new(name, SteelKind.Beam, x * Units.Inch, (x + wide) * Units.Inch, 0, Depth * Units.Inch, drop * Units.Inch);

    private static Obstacle Block(string name, SteelKind kind, int x, int y, int w, int d) =>
        new(name, kind, x * Units.Inch, (x + w) * Units.Inch, y * Units.Inch, (y + d) * Units.Inch);

    /// <param name="sizes">Width and height in inches for each tag; a run whose size is not known is left out.</param>
    public static Floor With(IReadOnlyDictionary<string, (int W, int H)> sizes, int heightInches = Height)
    {
        const int inch = Units.Inch;
        var runs = Places.Where(p => sizes.ContainsKey(p.Tag)).Select(p =>
        {
            var (w, h) = sizes[p.Tag];
            // 1/4 in per foot up to 2 in across, 1/8 in per foot from 3 in.
            var fall = p.Kind == RunKind.Drain ? w <= 2 ? 2 : 1 : 0;
            return new RunSpec(p.Tag, p.Kind, w * inch, h * inch,
                new Conn(p.From.X * inch, p.From.Y * inch, p.From.Below * inch),
                new Conn(p.To.X * inch, p.To.Y * inch, p.To.Below * inch), fall);
        }).ToList();
        return new Floor(Width * inch, Depth * inch, heightInches * inch, Steel, runs);
    }
}
