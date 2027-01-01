using Check;

namespace Router.Tests;

// The checker is the judge of every route, so it is tested with layouts made by hand.
public class CheckTests
{
    private static CheckedRun Run(string tag, double w, double h, double? fall, params Pt[] path) =>
        new(tag, w, h, fall, (path[0].X, path[0].Y, path[0].Z), (path[^1].X, path[^1].Y, path[^1].Z), false, path);

    private static List<string> Problems(IReadOnlyList<Solid> solids, params CheckedRun[] runs) =>
        LayoutCheck.Problems(240, 120, 30, solids, runs);

    [Fact]
    public void Two_runs_that_only_touch_are_fine() =>
        Assert.Empty(Problems([], Run("A", 10, 8, null, new(12, 24, 0), new(120, 24, 0)),
            Run("B", 10, 8, null, new(12, 34, 0), new(120, 34, 0))));

    [Fact]
    public void Two_runs_that_overlap_with_their_full_size_are_named() =>
        Assert.Contains(Problems([], Run("A", 10, 8, null, new(12, 24, 0), new(120, 24, 0)),
            Run("B", 10, 8, null, new(60, 6, 4), new(60, 60, 4))), p => p.Contains("A") && p.Contains("B"));

    [Fact]
    public void A_run_through_a_beam_is_named() =>
        Assert.Contains(Problems([new Solid("B-1", 60, 66, 0, 120, 18, 30)],
            Run("A", 10, 8, null, new(12, 24, 16), new(120, 24, 16))), p => p.Contains("B-1"));

    [Fact]
    public void A_drain_that_climbs_is_named() =>
        Assert.Contains(Problems([], Run("D", 3, 3, 0.25, new(12, 24, 5), new(60, 24, 6))), p => p.Contains("rises"));

    [Fact]
    public void A_drain_that_falls_too_little_is_named() =>
        Assert.Contains(Problems([], Run("D", 3, 3, 0.25, new(12, 24, 5), new(60, 24, 4.5))), p => p.Contains("falls"));

    [Fact]
    public void A_drain_at_the_right_slope_passes() =>
        Assert.Empty(Problems([], Run("D", 3, 3, 0.25, new(12, 24, 5), new(60, 24, 4))));

    [Fact]
    public void A_sloped_drain_is_judged_by_its_true_height_not_by_a_box_around_it()
    {
        // The drain is above the conduit where they cross, although its whole bounding box is not.
        var drain = Run("D", 2, 2, 1, new(12, 24, 12), new(132, 24, 2));
        var conduit = Run("C", 2, 2, null, new(24, 12, 7), new(24, 36, 7));
        Assert.Empty(Problems([], drain, conduit));
    }

    [Fact]
    public void A_path_that_does_not_reach_its_connections_is_named()
    {
        var run = Run("A", 4, 4, null, new(12, 24, 0), new(60, 24, 0)) with { End = (66, 24, 0) };
        Assert.Contains(Problems([], run), p => p.Contains("end"));
    }

    [Fact]
    public void A_run_outside_the_space_or_turning_off_square_is_named()
    {
        Assert.NotEmpty(Problems([], Run("A", 10, 8, null, new(12, 24, 25), new(60, 24, 25))));
        Assert.NotEmpty(Problems([], Run("A", 4, 4, null, new(12, 24, 0), new(60, 60, 0))));
    }
}
