namespace Router;

// Every length is a whole number of sixteenths of an inch, so that "touching" and "overlapping" are exact.
public static class Units
{
    public const int Inch = 16;
    public const int Step = 6 * Inch;   // plan grid
    public const int ZStep = Inch;      // height grid
}

public enum RunKind { Duct, Drain, Conduit }

public enum SteelKind { Beam, Column, Zone }

/// <summary>A beam hangs <see cref="Drop"/> below the slab; a column or a no-go zone takes the full height.</summary>
public record Obstacle(string Name, SteelKind Kind, int X0, int X1, int Y0, int Y1, int Drop = 0)
{
    public Box At(int height) => new(X0, X1, Y0, Y1, Kind == SteelKind.Beam ? height - Drop : 0, height);
}

public record Box(int X0, int X1, int Y0, int Y1, int Z0, int Z1)
{
    public bool Overlaps(Box o) => X0 < o.X1 && o.X0 < X1 && Y0 < o.Y1 && o.Y0 < Y1 && Z0 < o.Z1 && o.Z0 < Z1;
}

/// <summary>A connection point. <see cref="Below"/> is how far the top of the run sits under the slab.</summary>
public record Conn(int X, int Y, int Below);

/// <param name="Fall">For a drain: sixteenths of an inch it must fall in each 6 inch step (2 is 1/4 in per foot).</param>
public record RunSpec(string Tag, RunKind Kind, int Width, int Height, Conn Start, Conn End, int Fall = 0)
{
    public int StartZ(int floorHeight) => floorHeight - Start.Below - Height;
    /// <summary>For a drain this is the highest it may arrive: it ties into a vertical stack.</summary>
    public int EndZ(int floorHeight) => floorHeight - End.Below - Height;
}

public record Floor(int Width, int Depth, int Height, IReadOnlyList<Obstacle> Obstacles, IReadOnlyList<RunSpec> Runs)
{
    public IEnumerable<Box> Steel => Obstacles.Select(o => o.At(Height));
}

/// <summary>Centre of the run in plan, and its bottom.</summary>
public readonly record struct P(int X, int Y, int Z);
