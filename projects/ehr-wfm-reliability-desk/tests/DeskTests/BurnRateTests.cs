using Desk.Domain;

public class BurnRateTests
{
    private static Window Errors(double rate) => new((long)Math.Round(100000 * (1 - rate)), 100000);

    private static Decision Decide(double m5, double m30, double h1, double h6) =>
        BurnRate.Assess(0.999, Errors(m5), Errors(m30), Errors(h1), Errors(h6), Errors(0.0002)).Decision;

    [Fact] public void Pages_when_long_and_short_windows_both_burn() => Assert.Equal(Decision.Page, Decide(0.02, 0.02, 0.02, 0.005));

    [Fact] public void Does_not_page_for_a_spike_that_already_stopped() => Assert.Equal(Decision.Healthy, Decide(0, 0, 0.02, 0.003));

    [Fact] public void Tickets_a_slow_steady_burn() => Assert.Equal(Decision.Ticket, Decide(0.008, 0.008, 0.008, 0.008));

    [Fact]
    public void Budget_left_is_the_unspent_share_of_30_days() =>
        Assert.Equal(0.8, BurnRate.Assess(0.999, Errors(0), Errors(0), Errors(0), Errors(0), Errors(0.0002)).BudgetLeft, 3);
}

public class PhiScrubberTests
{
    [Fact]
    public void Removes_identifiers_and_resident_names()
    {
        var result = PhiScrubber.Scrub("Dose for Ines Varga (MRN-204881, born 3/4/1938) missed; son at (555) 010-2234, a@b.org", ["Ines Varga"]);

        Assert.Equal("Dose for [resident] ([record number], born [date]) missed; son at [phone], [email]", result.Text);
        Assert.Equal(5, result.Removed.Count);
    }

    [Fact]
    public void Leaves_engineering_detail_alone()
    {
        const string text = "Connection pool hit 200 at 08:05 after release 2026.12.1";
        Assert.Equal(text, PhiScrubber.Scrub(text, ["Ines Varga"]).Text);
    }
}
