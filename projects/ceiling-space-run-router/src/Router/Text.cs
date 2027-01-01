using System.Globalization;

namespace Router;

public static class Text
{
    public static string Length(int ticks) =>
        (ticks / (double)Units.Inch).ToString("0.##", CultureInfo.InvariantCulture) + " in";

    public static string Name(Obstacle o) => o.Kind switch
    {
        SteelKind.Beam => $"beam {o.Name}",
        SteelKind.Column => $"column {o.Name}",
        _ => $"no-go zone {o.Name}",
    };

    public static string Kind(RunKind k) => k switch
    {
        RunKind.Duct => "duct",
        RunKind.Drain => "drain pipe",
        _ => "conduit",
    };
}
