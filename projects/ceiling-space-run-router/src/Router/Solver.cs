namespace Router;

public record Limits(int Millis = 4000, int Nodes = 400);

/// <param name="TimedOut">The search stopped on its limit, so a run without a route is not shown impossible.</param>
public record Solution(List<P>?[] Paths, bool TimedOut)
{
    /// <summary>How many runs the plain way (list order, first come) routed.</summary>
    public int PlainFitted { get; init; }

    public int Fitted => Paths.Count(p => p is not null);
}

/// <summary>
/// Priority-based search: plan each run alone; where two collide, try "first goes before second" and
/// "second goes before first", each time planning the later run around the earlier one. Sound (every
/// layout returned is free of collisions), neither complete nor optimal.
/// </summary>
public static class Solver
{
    public static readonly Limits Full = new(Millis: 4000, Nodes: 400);

    public static Solution Plain(Floor floor, Limits limits)
    {
        var run = new Session(floor, limits);
        var paths = run.InOrder(Enumerable.Range(0, floor.Runs.Count));
        return new Solution(paths, run.Deadline.Hit) { PlainFitted = paths.Count(p => p is not null) };
    }

    public static Solution Solve(Floor floor, Limits limits)
    {
        var session = new Session(floor, limits);
        // The plain way first: whatever the search does afterwards, it keeps the better of the two.
        var best = session.InOrder(Enumerable.Range(0, floor.Runs.Count));
        var stopped = session.Deadline.Hit;
        var plain = best.Count(p => p is not null);
        if (best.Any(p => p is null) && !stopped) stopped = session.Search(ref best);
        return new Solution(best, stopped && best.Any(p => p is null)) { PlainFitted = plain };
    }

    private sealed record Route(List<P> Path, List<Box> Boxes);

    private sealed record Node(Route?[] Routes, bool[,] Before, int Missing);

    private sealed class Session(Floor floor, Limits limits)
    {
        private readonly LevelSearch _level = new();
        private readonly DrainSearch _drain = new();
        private readonly List<Box> _steel = floor.Steel.ToList();
        public Deadline Deadline { get; } = new(limits.Millis);

        private Route? Plan(int i, IEnumerable<Route?> avoid)
        {
            var spec = floor.Runs[i];
            var blockers = new List<Box>(_steel);
            foreach (var other in avoid)
                if (other is not null) blockers.AddRange(other.Boxes);
            var path = spec.Kind == RunKind.Drain
                ? _drain.Find(floor, spec, blockers, Deadline)
                : _level.Find(floor, spec, blockers, Deadline);
            return path is null ? null : new Route(path, Sweep.Boxes(spec, path));
        }

        public List<P>?[] InOrder(IEnumerable<int> order)
        {
            var routes = new Route?[floor.Runs.Count];
            foreach (var i in order) routes[i] = Plan(i, routes);
            return Done(routes);
        }

        private static List<P>?[] Done(Route?[] routes) =>
            routes.Select(r => r is null ? null : Sweep.Corners(r.Path)).ToArray();

        /// <returns>True when a limit stopped the search before it had finished.</returns>
        public bool Search(ref List<P>?[] best)
        {
            var n = floor.Runs.Count;
            var alone = new Route?[n];
            for (var i = 0; i < n; i++) alone[i] = Plan(i, []);
            if (Deadline.Hit) return true;
            var hopeless = alone.Count(r => r is null);
            var found = best.Count(p => p is not null);
            var open = new Stack<Node>();
            open.Push(new Node(alone, new bool[n, n], hopeless));
            var expanded = 0;
            while (open.TryPop(out var node))
            {
                // A run that lost its route keeps losing it further down, so this branch cannot do better.
                if (n - node.Missing <= found) continue;
                if (Deadline.Passed || ++expanded > limits.Nodes) return true;
                if (FirstClash(node.Routes) is not { } clash)
                {
                    best = Done(node.Routes);
                    found = n - node.Missing;
                    if (node.Missing == hopeless) return false;
                    continue;
                }
                var children = new List<Node>();
                foreach (var (first, later) in new[] { (clash.A, clash.B), (clash.B, clash.A) })
                    if (Child(node, first, later) is { } child) children.Add(child);
                foreach (var child in children.OrderByDescending(c => c.Missing).ThenByDescending(c => Clashes(c.Routes)))
                    open.Push(child);
            }
            return false;
        }

        private static (int A, int B)? FirstClash(Route?[] routes)
        {
            for (var i = 0; i < routes.Length; i++)
                for (var j = i + 1; j < routes.Length; j++)
                    if (routes[i] is { } a && routes[j] is { } b && Sweep.Collide(a.Boxes, b.Boxes))
                        return (i, j);
            return null;
        }

        private static int Clashes(Route?[] routes)
        {
            var count = 0;
            for (var i = 0; i < routes.Length; i++)
                for (var j = i + 1; j < routes.Length; j++)
                    if (routes[i] is { } a && routes[j] is { } b && Sweep.Collide(a.Boxes, b.Boxes)) count++;
            return count;
        }

        private Node? Child(Node node, int first, int later)
        {
            var n = floor.Runs.Count;
            if (node.Before[later, first]) return null;
            var before = (bool[,])node.Before.Clone();
            for (var a = 0; a < n; a++)
                for (var b = 0; b < n; b++)
                    if ((a == first || node.Before[a, first]) && (b == later || node.Before[later, b]))
                        before[a, b] = true;
            var routes = (Route?[])node.Routes.Clone();
            var missing = node.Missing;
            // The later run and all that follow it, each after everything that goes before it.
            var affected = Enumerable.Range(0, n).Where(k => k == later || before[later, k])
                .OrderBy(k => Enumerable.Range(0, n).Count(a => before[a, k]));
            foreach (var k in affected)
            {
                if (routes[k] is not { } current) continue;
                var ahead = Enumerable.Range(0, n).Where(a => before[a, k]).Select(a => routes[a]).ToList();
                if (!ahead.Any(r => r is not null && Sweep.Collide(r.Boxes, current.Boxes))) continue;
                routes[k] = Plan(k, ahead);
                if (routes[k] is null) missing++;
                if (Deadline.Hit) return null;
            }
            return new Node(routes, before, missing);
        }
    }
}
