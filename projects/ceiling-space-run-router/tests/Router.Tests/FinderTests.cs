using Router;
using static Router.Tests.Make;

namespace Router.Tests;

public class FinderTests
{
    private static readonly Limits Quick = new(Millis: 20000, Nodes: 200);

    [Fact]
    public void A_run_ducks_under_a_beam_and_the_checker_agrees()
    {
        var f = Floor(240, 120, 26, [Beam("B-1", 120, 6, 0, 120, 12)], Duct("S-1", 16, 10, (24, 60), (216, 60)));
        var s = Solver.Solve(f, Quick);
        Assert.Equal(1, s.Fitted);
        Assert.Empty(Judge(f, s));
        Assert.Contains(s.Paths[0]!, p => p.Z <= 4 * In);
    }

    [Fact]
    public void A_drain_only_falls_and_at_its_slope()
    {
        var f = Floor(240, 120, 26, [], Drain("D-1", 3, (24, 60, 2), (216, 36, 14)));
        var s = Solver.Solve(f, Quick);
        Assert.Equal(1, s.Fitted);
        Assert.Empty(Judge(f, s));
    }

    // Two ducts whose straight routes cross, in a space with no room to stack them: going one
    // after another leaves the second without a route, swapping who goes first does not.
    private static Floor WhoGoesFirst() => Floor(192, 96, 12,
        [new Obstacle("Z-1", SteelKind.Zone, 0, 72 * In, 60 * In, 96 * In),
         new Obstacle("Z-2", SteelKind.Zone, 120 * In, 192 * In, 60 * In, 96 * In)],
        Duct("S-1", 24, 8, (24, 30), (168, 30)),
        Duct("S-2", 24, 8, (96, 78), (96, 18)));

    [Fact]
    public void The_search_never_does_worse_than_one_after_another_and_both_pass_the_checker()
    {
        var f = WhoGoesFirst();
        var plain = Solver.Plain(f, Quick);
        var found = Solver.Solve(f, Quick);
        Assert.True(found.Fitted >= plain.Fitted);
        Assert.Empty(Judge(f, plain));
        Assert.Empty(Judge(f, found));
    }

    [Fact]
    public void A_gap_smaller_than_the_pipe_is_proven_and_the_beam_is_named()
    {
        var f = Floor(240, 120, 26, [Beam("B-3", 120, 8, 0, 120, 24)], Drain("D-3", 3, (24, 60, 2), (216, 60, 20)));
        var proof = Prover.Alone(f, f.Runs[0]);
        Assert.NotNull(proof);
        Assert.Equal("B-3", proof.Blocker);
        Assert.Contains("2 in", proof.Text);
        Assert.Equal(0, Solver.Solve(f, Quick).Fitted);
    }

    [Fact]
    public void The_same_pipe_fits_once_the_ceiling_is_two_inches_lower()
    {
        var f = Floor(240, 120, 28, [Beam("B-3", 120, 8, 0, 120, 24)], Drain("D-3", 3, (24, 60, 2), (150, 60, 20)));
        Assert.Null(Prover.Alone(f, f.Runs[0]));
        var s = Solver.Solve(f, Quick);
        Assert.Equal(1, s.Fitted);
        Assert.Empty(Judge(f, s));
    }

    [Fact]
    public void A_drain_too_long_for_its_start_height_is_proven_by_arithmetic()
    {
        var f = Floor(480, 120, 12, [], Drain("D-1", 3, (24, 60, 5), (456, 60, 8)));
        var proof = Prover.Alone(f, f.Runs[0]);
        Assert.NotNull(proof);
        Assert.Contains("fall", proof.Text);
    }

    [Fact]
    public void A_way_round_means_no_proof()
    {
        var f = Floor(240, 120, 26, [Beam("B-3", 120, 8, 0, 84, 24)], Duct("S-1", 16, 10, (24, 36), (216, 36)));
        Assert.Null(Prover.Alone(f, f.Runs[0]));
        Assert.Equal(1, Solver.Solve(f, Quick).Fitted);
    }

    [Fact]
    public void Runs_that_each_fit_but_not_side_by_side_are_proven_for_the_gap()
    {
        var f = Floor(240, 60, 26, [Beam("B-1", 120, 6, 0, 60, 14)],
            Duct("S-1", 24, 10, (24, 12), (216, 12)), Duct("S-2", 24, 10, (24, 48), (216, 48)),
            Duct("S-3", 16, 10, (24, 30), (216, 30)));
        Assert.All(f.Runs, r => Assert.Null(Prover.Alone(f, r)));
        var proof = Prover.Together(f, f.Runs);
        Assert.NotNull(proof);
        Assert.Equal("B-1", proof.Blocker);
    }

    [Fact]
    public void A_time_limit_that_runs_out_is_reported_and_proves_nothing()
    {
        var f = WhoGoesFirst();
        var s = Solver.Solve(f, new Limits(Millis: 0, Nodes: 1));
        Assert.True(s.TimedOut);
        Assert.Empty(Judge(f, s));
    }
}
public class SlopeProofTests
{
    [Fact]
    public void A_gap_just_big_enough_is_still_too_low_when_the_drain_has_to_fall_past_it()
    {
        var f = Make.Floor(240, 120, 27, [Make.Beam("B-3", 120, 8, 0, 120, 24)], Make.Drain("D-3", 3, (24, 60, 2), (216, 60, 20)));
        var proof = Prover.Alone(f, f.Runs[0]);
        Assert.NotNull(proof);
        Assert.Equal("B-3", proof.Blocker);
        Assert.Contains("fall", proof.Text);
    }
}
