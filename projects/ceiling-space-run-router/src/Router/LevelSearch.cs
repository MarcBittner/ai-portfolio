using System.Diagnostics;

namespace Router;

/// <summary>A* for a duct or conduit: one move is 6 in across or 1 in up or down.</summary>
internal sealed class LevelSearch
{
    private const int Turn = 12 * Units.Inch;
    private const int Climb = 3 * Units.ZStep;

    private int[] _g = [], _from = [], _seen = [];
    private byte[] _blocked = [];
    private int _stamp;

    public List<P>? Find(Floor floor, RunSpec run, IReadOnlyList<Box> blockers, Deadline deadline)
    {
        var taken = new Taken(floor);
        int nx = taken.Nx, ny = taken.Ny;
        var maxZ = floor.Height - run.Height;
        var startZ = run.StartZ(floor.Height);
        var endZ = run.EndZ(floor.Height);
        if (startZ < 0 || endZ < 0 || maxZ < 0) return null;
        var nz = maxZ / Units.ZStep + 1;
        var nodes = nx * ny * nz;
        if (_blocked.Length < nodes)
        {
            _blocked = new byte[nodes];
            _g = new int[nodes * 7];
            _from = new int[nodes * 7];
            _seen = new int[nodes * 7];
        }
        Array.Clear(_blocked, 0, nodes);
        Mark(floor, run, blockers, nx, ny, nz);

        int Index(int x, int y, int z) => (z * ny + y) * nx + x;
        int sx = run.Start.X / Units.Step, sy = run.Start.Y / Units.Step, sz = startZ / Units.ZStep;
        int ex = run.End.X / Units.Step, ey = run.End.Y / Units.Step, ez = endZ / Units.ZStep;
        var start = Index(sx, sy, sz);
        var goal = Index(ex, ey, ez);
        if ((_blocked[start] & 1) != 0 || (_blocked[goal] & 1) != 0) return null;

        int Estimate(int x, int y, int z) =>
            (Math.Abs(x - ex) + Math.Abs(y - ey)) * Units.Step + Math.Abs(z - ez) * Climb;

        _stamp++;
        var open = new PriorityQueue<int, long>();
        var first = start * 7;
        _seen[first] = _stamp;
        _g[first] = 0;
        _from[first] = -1;
        open.Enqueue(first, 0);
        var popped = 0;
        while (open.TryDequeue(out var state, out var priority))
        {
            if ((++popped & 2047) == 0 && deadline.Passed) return null;
            var node = state / 7;
            var dir = state % 7;
            var x = node % nx;
            var y = node / nx % ny;
            var z = node / (nx * ny);
            var g = _g[state];
            if ((priority >> 32) > g + Estimate(x, y, z)) continue;
            if (node == goal) return Path(state, nx, ny);
            for (var next = 1; next <= 6; next++)
            {
                if (dir != 0 && next == ((dir - 1) ^ 1) + 1) continue; // never straight back
                int tx = x, ty = y, tz = z, low = node, axis = (next - 1) / 2, sign = next % 2 == 1 ? 1 : -1;
                if (axis == 0) tx += sign; else if (axis == 1) ty += sign; else tz += sign;
                if (tx < 0 || ty < 0 || tz < 0 || tx >= nx || ty >= ny || tz >= nz) continue;
                var to = Index(tx, ty, tz);
                if (sign < 0) low = to;
                if ((_blocked[low] & (2 << axis)) != 0) continue;
                var cost = g + (axis == 2 ? Climb : Units.Step) + (dir != 0 && dir != next ? Turn : 0);
                var id = to * 7 + next;
                if (_seen[id] == _stamp && _g[id] <= cost) continue;
                _seen[id] = _stamp;
                _g[id] = cost;
                _from[id] = state;
                open.Enqueue(id, ((long)(cost + Estimate(tx, ty, tz)) << 32) - cost);
            }
        }
        return null;
    }

    // Bit 1: the place is taken. Bits 2, 4, 8: the move from here one step up in x, y or z is taken.
    private void Mark(Floor floor, RunSpec run, IReadOnlyList<Box> blockers, int nx, int ny, int nz)
    {
        var half = run.Width / 2;
        var walls = new List<Box>
        {
            new(int.MinValue / 4, half, int.MinValue / 4, int.MaxValue / 4, int.MinValue / 4, int.MaxValue / 4),
            new(floor.Width - half, int.MaxValue / 4, int.MinValue / 4, int.MaxValue / 4, int.MinValue / 4, int.MaxValue / 4),
            new(int.MinValue / 4, int.MaxValue / 4, int.MinValue / 4, half, int.MinValue / 4, int.MaxValue / 4),
            new(int.MinValue / 4, int.MaxValue / 4, floor.Depth - half, int.MaxValue / 4, int.MinValue / 4, int.MaxValue / 4),
        };
        // A wall may be touched, so the walls are pushed out by the run's own half width before inflating.
        foreach (var (box, grow) in blockers.Select(b => (b, true)).Concat(walls.Select(w => (w, false))))
        {
            var h = grow ? half : 0;
            int x0 = box.X0 - h, x1 = box.X1 + h, y0 = box.Y0 - h, y1 = box.Y1 + h;
            int z0 = grow ? box.Z0 - run.Height : box.Z0, z1 = box.Z1;
            var xn = Taken.Nodes(x0, x1, Units.Step, nx);
            var xe = Taken.Edges(x0, x1, Units.Step, nx);
            var yn = Taken.Nodes(y0, y1, Units.Step, ny);
            var ye = Taken.Edges(y0, y1, Units.Step, ny);
            var zn = Taken.Nodes(z0, z1, Units.ZStep, nz);
            var ze = Taken.Edges(z0, z1, Units.ZStep, nz);
            Fill(xn, yn, zn, 1, nx, ny);
            Fill(xe, yn, zn, 2, nx, ny);
            Fill(xn, ye, zn, 4, nx, ny);
            Fill(xn, yn, ze, 8, nx, ny);
        }
    }

    private void Fill((int From, int To) x, (int From, int To) y, (int From, int To) z, byte bit, int nx, int ny)
    {
        for (var k = z.From; k <= z.To; k++)
            for (var j = y.From; j <= y.To; j++)
                for (var i = x.From; i <= x.To; i++)
                    _blocked[(k * ny + j) * nx + i] |= bit;
    }

    private List<P> Path(int state, int nx, int ny)
    {
        var path = new List<P>();
        for (var s = state; s >= 0; s = _from[s])
        {
            var node = s / 7;
            path.Add(new P(node % nx * Units.Step, node / nx % ny * Units.Step, node / (nx * ny) * Units.ZStep));
        }
        path.Reverse();
        return path;
    }
}

internal sealed class Deadline(int millis)
{
    private readonly Stopwatch _clock = Stopwatch.StartNew();
    public bool Hit { get; private set; }
    public bool Passed => Hit || (Hit = _clock.ElapsedMilliseconds >= millis);
}
