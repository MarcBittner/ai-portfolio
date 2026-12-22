using ReleaseBoard;
using Xunit;

public class RulesTests
{
    static string[] In(Board b) => Planner.Plan(b).Where(r => r.Committed).Select(r => r.ItemId).ToArray();
    static string Why(Board b, string id) => Planner.Plan(b).Single(r => r.ItemId == id).Reason;

    [Fact]
    public void The_sample_release_commits_by_priority_and_says_why_the_rest_wait()
    {
        var b = Seed.For("filings");
        Assert.Equal(["F-101", "F-102", "F-103", "F-104", "F-106", "F-108"], In(b));
        Assert.Contains("vendor", Why(b, "F-105"));
        Assert.Contains("Acceptance criteria", Why(b, "F-107"));
        Assert.StartsWith("QA is full", Why(b, "F-109"));
        Assert.Contains("F-105", Why(b, "F-110"));
    }

    [Fact]
    public void A_vendor_arriving_pushes_lower_work_out()
    {
        var b = Actions.SetReady(Seed.For("filings"), Actions.Manager, "F-105", null, true);
        Assert.Contains("F-105", In(b));
        Assert.DoesNotContain("F-108", In(b));
    }

    [Fact]
    public void Nobody_is_planned_past_their_days()
    {
        var b = Actions.SetDays(Seed.For("filings"), Actions.Manager, "marcus", 0);
        Assert.All(Planner.Loads(b, Planner.Plan(b)), l => Assert.True(l.Planned <= l.Days));
    }

    [Fact]
    public void A_single_owner_of_a_changed_area_is_a_risk()
    {
        var b = Seed.For("filings");
        Assert.Contains(Planner.Check(b, Planner.Plan(b)).Risks, r => r.StartsWith("Only Tomas knows fee rules"));
    }

    [Fact]
    public void Go_is_refused_until_review_qa_and_defects_are_clear()
    {
        var b = Seed.For("filings");
        var refused = Assert.Throws<Refused>(() => Actions.Decide(b, Actions.Manager, "go", "", DateTimeOffset.UtcNow));
        Assert.Contains("F-102 has no code review", refused.Blockers);
        Assert.Throws<Refused>(() => Actions.Pass(b, Actions.Qa, "F-101"));

        b = Actions.Fix(b, Actions.Developer, "D-41");
        b = Actions.Fix(b, Actions.Developer, "D-42");
        b = Actions.Review(b, Actions.Developer, "F-102");
        b = Actions.Pass(b, Actions.Qa, "F-101");
        b = Actions.Pass(b, Actions.Qa, "F-102");
        b = Actions.Decide(b, Actions.Manager, "go", "ship it", DateTimeOffset.UtcNow);
        Assert.Equal("go", b.Decision!.Call);
        Assert.Null(Actions.SetRelease(b, Actions.Manager, 17, null).Decision);
    }

    [Theory]
    [InlineData(Actions.Developer)]
    [InlineData(Actions.Qa)]
    public void Only_the_manager_records_the_decision(string role) =>
        Assert.Equal(403, Assert.Throws<Refused>(() => Actions.Decide(Seed.For("filings"), role, "no-go", "", DateTimeOffset.UtcNow)).Status);
}
