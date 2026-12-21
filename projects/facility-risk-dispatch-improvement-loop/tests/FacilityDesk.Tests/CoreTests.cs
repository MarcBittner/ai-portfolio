using FacilityDesk;
using Xunit;

public class CoreTests
{
    [Fact]
    public void Slope_of_a_straight_line_is_exact() =>
        Assert.Equal(2.0, Predictive.Slope(new[] { 1.0, 3.0, 5.0, 7.0 }), 9);

    [Fact]
    public void Flat_asset_is_stable_with_no_time_to_limit()
    {
        var p = Predictive.Predict(Seed.Assets[1] with { Weekly = new[] { 2.5, 2.5, 2.5, 2.5 } });
        Assert.Equal("stable", p.Band);
        Assert.Null(p.WeeksToLimit);
    }

    [Fact]
    public void Rising_conveyor_motor_is_act_now()
    {
        var p = Predictive.Predict(Seed.Assets.First(a => a.Id == "A-CONV3"));
        Assert.Equal("act-now", p.Band);
        Assert.InRange(p.WeeksToLimit!.Value, 0.1, 2);
    }

    [Fact]
    public void Asset_already_over_limit_is_zero_weeks() =>
        Assert.Equal(0.0, Predictive.Predict(Seed.Assets[0] with { Limit = 5.0 }).WeeksToLimit);

    [Fact]
    public void Good_cycle_is_released() => Assert.True(Sterilizer.Check(Seed.Cycles[0]).Release);

    [Fact]
    public void Low_temperature_cycle_is_quarantined() =>
        Assert.Contains("temperature", Assert.Single(Sterilizer.Check(Seed.Cycles[1]).Reasons));

    [Fact]
    public void Short_hold_and_failed_indicator_both_reported() =>
        Assert.Equal(2, Sterilizer.Check(Seed.Cycles[2]).Reasons.Count);

    [Fact]
    public void Dispatch_puts_the_unguarded_pinch_point_first_and_ranks_are_dense()
    {
        var plan = Dispatcher.Plan(null);
        Assert.Equal("SR-501", plan[0].Ref);
        Assert.Equal(Enumerable.Range(1, plan.Count), plan.Select(p => p.Rank));
    }

    [Fact]
    public void Dispatch_never_lists_a_released_cycle_or_a_stable_asset()
    {
        var refs = Dispatcher.Plan(null).Select(p => p.Ref).ToList();
        Assert.DoesNotContain("CY-2201", refs);
        Assert.DoesNotContain("A-CMP7", refs);
        Assert.DoesNotContain("A-WALK2", refs);
        Assert.Contains("CY-2202", refs);
    }

    [Fact]
    public void Dispatch_filters_by_site() =>
        Assert.All(Dispatcher.Plan("S-HOSP"), p => Assert.Equal("S-HOSP", p.SiteId));

    [Fact]
    public void Improvement_flags_lead_time_reopens_and_unreviewed_ai_changes()
    {
        var metrics = Improvement.Review(Seed.Weeks).Select(f => f.Metric).ToList();
        Assert.Equal(new[] { "lead time", "reopened tickets", "AI-assisted changes" }, metrics);
    }

    [Fact]
    public void Healthy_weeks_produce_a_single_hold_finding()
    {
        var weeks = Enumerable.Range(1, 4).Select(i => new WeekMetric(i, 40, 5, 9, 4, 4)).ToList();
        Assert.Equal("all", Assert.Single(Improvement.Review(weeks)).Metric);
    }
}
