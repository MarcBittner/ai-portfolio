namespace Router;

/// <summary>Which places and which single moves are taken, for the centre of one run.</summary>
internal sealed class Taken
{
    public readonly int Nx, Ny;

    public Taken(Floor floor)
    {
        Nx = floor.Width / Units.Step + 1;
        Ny = floor.Depth / Units.Step + 1;
    }

    // The node indices i where the point i*step (node), or the move from i to i+1 (edge), meets the open range.
    public static (int From, int To) Nodes(int lo, int hi, int step, int count) =>
        (Math.Max(0, Floor(lo, step) + 1), Math.Min(count - 1, Floor(hi - 1, step)));

    public static (int From, int To) Edges(int lo, int hi, int step, int count) =>
        (Math.Max(0, Floor(lo, step)), Math.Min(count - 2, Floor(hi - 1, step)));

    public static int Floor(int a, int b) => a >= 0 ? a / b : -((-a + b - 1) / b);
}
