using UpfitInventory.Api;

namespace UpfitInventory.Tests;

public class RuleTests
{
    private static Truck Truck(string stock) => Catalog.Seed().Single(t => t.Chassis.Stock == stock);

    [Fact]
    public void Payload_subtracts_body_and_crew()
    {
        var fit = FitRules.Check(Truck("NL-4502").Chassis, Catalog.Body("SVC-108")!, 4000);
        Assert.True(fit.Fits);
        Assert.Equal(16500 - 6900 - 1650 - 500, fit.PayloadLb);
    }

    [Fact]
    public void Wrong_cab_to_axle_is_named()
    {
        var fit = FitRules.Check(Truck("NL-4502").Chassis, Catalog.Body("BOX-16")!, 0);
        Assert.False(fit.Fits);
        Assert.Contains("Cab-to-axle is 84 in", fit.Problems[0]);
    }

    [Theory]
    [InlineData(0, true, 500, "Passes")]
    [InlineData(0, true, 525, "Passes")]
    [InlineData(6, true, 500, "Blocked")]
    [InlineData(0, false, 500, "Blocked")]
    public void A_rule_change_that_alters_a_signed_off_answer_is_blocked(int slack, bool body, int crew, string verdict) =>
        Assert.Equal(verdict, RuleReview.Run(new RuleSet(slack, body, crew), Catalog.Seed()).Verdict);

    [Fact]
    public void A_review_lists_the_trucks_whose_answer_changes()
    {
        var flips = RuleReview.Run(new RuleSet(6), Catalog.Seed()).Flips;
        Assert.Contains(flips, f => f.Stock == "HV-4517" && !f.Before && f.After);
    }

    [Theory]
    [InlineData("A 9 ft service body, payload 7,450 lb.", "")]
    [InlineData("A 9 ft service body, payload 9,000 lb.", "number")]
    [InlineData("A 9 ft service body with a full warranty.", "claim")]
    [InlineData("A great truck.", "left out the body")]
    public void Listing_text_is_checked_against_the_truck(string text, string problem)
    {
        var facts = Listing.Facts(Truck("NL-4501"), Catalog.Body("SVC-108")!);
        var found = Listing.Problem(text, facts, "9 ft service body");
        if (problem.Length == 0) Assert.Equal("", found);
        else Assert.Contains(problem, found);
    }
}
