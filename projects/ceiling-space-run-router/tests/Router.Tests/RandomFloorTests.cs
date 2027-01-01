using Router;

namespace Router.Tests;

public class RandomFloorTests
{
    // A node limit and a generous clock, so the same floors are searched the same way on any machine.
    private static readonly Limits Steady = new(Millis: 60000, Nodes: 20);

    [Fact]
    public void The_checker_never_fails_a_result_on_a_thousand_random_floors()
    {
        var failures = new System.Collections.Concurrent.ConcurrentBag<string>();
        var fitted = 0;
        Parallel.For(0, 1000, new ParallelOptions { MaxDegreeOfParallelism = 2 }, seed =>
        {
            var floor = RandomFloors.Make(seed, 240, 144, 6);
            var found = Solver.Solve(floor, Steady);
            Interlocked.Add(ref fitted, found.Fitted);
            foreach (var problem in Make.Judge(floor, found)) failures.Add($"floor {seed}: {problem}");
        });
        Assert.Empty(failures);
        Assert.True(fitted > 3000, $"only {fitted} runs were routed, so the test proves little");
    }

    [Fact]
    public void Nothing_proven_impossible_is_ever_routed()
    {
        for (var seed = 0; seed < 150; seed++)
        {
            var floor = RandomFloors.Make(seed, 240, 144, 6);
            var found = Solver.Solve(floor, Steady);
            for (var i = 0; i < floor.Runs.Count; i++)
                if (Prover.Alone(floor, floor.Runs[i]) is { } proof)
                    Assert.True(found.Paths[i] is null, $"floor {seed}: {floor.Runs[i].Tag} was routed although {proof.Text}");
            var routed = floor.Runs.Where((_, i) => found.Paths[i] is not null).ToList();
            Assert.Null(Prover.Together(floor, routed));
        }
    }
}
