namespace Underwriting.Tests;

public class ReviewWorkflowTests
{
    static readonly DateTimeOffset Now = Samples.Now;
    static readonly TimeSpan Lease = TimeSpan.FromMinutes(5);

    static ReviewCase Open(bool second = false) => new(1, 1, ExceptionKind.PolicyReferral, ReviewStatus.Open, second, ["CREDIT_HISTORY"],
        Now, Now.AddHours(24), null, null, null, null, null, [], null, 1);

    static ReviewAction Action(ReviewActionKind kind, string who, string key = "k1", params string[] codes) =>
        new(kind, who, "Checked the supporting documents", codes, key);

    static string Code(Action act) => Assert.Throws<ReviewRuleException>(act).Code;

    [Fact]
    public void A_live_lease_blocks_others_and_an_expired_one_does_not()
    {
        var held = ReviewWorkflow.Claim(Open(), "alex", Now, Lease);
        Assert.Equal(ReviewWorkflow.Claimed, Code(() => ReviewWorkflow.Claim(held, "blair", Now.AddMinutes(4), Lease)));
        Assert.Equal("blair", ReviewWorkflow.Claim(held, "blair", Now.AddMinutes(5), Lease).ClaimedBy);
    }

    [Fact]
    public void Acting_needs_a_live_claim()
    {
        Assert.Equal(ReviewWorkflow.NotClaimed, Code(() => ReviewWorkflow.Act(Open(), Action(ReviewActionKind.Approve, "alex"), Now)));
        var held = ReviewWorkflow.Claim(Open(), "alex", Now, Lease);
        Assert.Equal(ReviewWorkflow.NotClaimed, Code(() => ReviewWorkflow.Act(held, Action(ReviewActionKind.Approve, "alex"), Now.AddMinutes(6))));
    }

    [Fact]
    public void A_reason_is_mandatory()
    {
        var held = ReviewWorkflow.Claim(Open(), "alex", Now, Lease);
        Assert.Equal(ReviewWorkflow.InvalidReason, Code(() => ReviewWorkflow.Act(held, Action(ReviewActionKind.Approve, "alex") with { Reason = "   ok   " }, Now)));
    }

    [Theory]
    [InlineData()]
    [InlineData("NOT_A_CODE")]
    [InlineData("CREDIT_SCORE", "BANKRUPTCY", "DELINQUENCY", "EMPLOYMENT", "THIN_FILE")]
    public void A_decline_needs_one_to_four_known_reason_codes(params string[] codes)
    {
        var held = ReviewWorkflow.Claim(Open(), "alex", Now, Lease);
        Assert.Equal(ReviewWorkflow.InvalidReasonCodes, Code(() => ReviewWorkflow.Act(held, Action(ReviewActionKind.Decline, "alex", "k1", codes), Now)));
    }

    [Fact]
    public void Overriding_a_system_failure_takes_two_different_reviewers()
    {
        var held = ReviewWorkflow.Claim(Open(second: true), "alex", Now, Lease);
        var first = ReviewWorkflow.Act(held, Action(ReviewActionKind.Approve, "alex"), Now);
        Assert.Equal(ReviewStatus.AwaitingSecondReview, first.Status);
        Assert.Equal(ReviewWorkflow.FourEyes, Code(() => ReviewWorkflow.Claim(first, "alex", Now, Lease)));
        Assert.Equal(ReviewWorkflow.FourEyes, Code(() => ReviewWorkflow.Act(first, Action(ReviewActionKind.Approve, "alex", "k2"), Now)));

        var second = ReviewWorkflow.Act(ReviewWorkflow.Claim(first, "blair", Now, Lease), Action(ReviewActionKind.Approve, "blair", "k3"), Now);
        Assert.Equal((ReviewStatus.Approved, "alex", "blair"), (second.Status, second.FirstReviewer, second.ResolvedBy));
    }

    [Fact]
    public void A_decline_keeps_its_reasons_in_the_order_given()
    {
        var held = ReviewWorkflow.Claim(Open(), "alex", Now, Lease);
        var done = ReviewWorkflow.Act(held, Action(ReviewActionKind.Decline, "alex", "k1", "THIN_FILE", "BANKRUPTCY"), Now);
        Assert.Equal(["THIN_FILE", "BANKRUPTCY"], done.ReasonCodes);
    }

    [Fact]
    public void Repeating_an_action_changes_nothing()
    {
        var held = ReviewWorkflow.Claim(Open(), "alex", Now, Lease);
        var done = ReviewWorkflow.Act(held, Action(ReviewActionKind.Approve, "alex"), Now);
        Assert.Same(done, ReviewWorkflow.Act(done, Action(ReviewActionKind.Approve, "alex"), Now));
        Assert.Equal(ReviewWorkflow.AlreadyResolved, Code(() => ReviewWorkflow.Act(done, Action(ReviewActionKind.Approve, "alex", "k2"), Now)));
    }

    [Fact]
    public void An_idempotency_key_cannot_be_reused_for_a_different_action()
    {
        var held = ReviewWorkflow.Claim(Open(), "alex", Now, Lease);
        var done = ReviewWorkflow.Act(held, Action(ReviewActionKind.Decline, "alex", "k1", "THIN_FILE", "EMPLOYMENT"), Now);
        Assert.Same(done, ReviewWorkflow.Act(done, Action(ReviewActionKind.Decline, "alex", "k1", "EMPLOYMENT", "THIN_FILE"), Now));
        Assert.Equal(ReviewWorkflow.KeyReuse, Code(() => ReviewWorkflow.Act(done, Action(ReviewActionKind.Decline, "alex", "k1", "THIN_FILE"), Now)));
        Assert.Equal(ReviewWorkflow.KeyReuse, Code(() => ReviewWorkflow.Act(done, Action(ReviewActionKind.Approve, "alex"), Now)));
        Assert.Equal(ReviewWorkflow.KeyReuse, Code(() => ReviewWorkflow.Act(done,
            Action(ReviewActionKind.Decline, "alex", "k1", "THIN_FILE", "EMPLOYMENT") with { Reason = "A different justification" }, Now)));
    }

    [Fact]
    public void Requesting_information_releases_the_case()
    {
        var held = ReviewWorkflow.Claim(Open(), "alex", Now, Lease);
        var waiting = ReviewWorkflow.Act(held, Action(ReviewActionKind.RequestInfo, "alex"), Now);
        Assert.Equal((ReviewStatus.InfoRequested, (string?)null), (waiting.Status, waiting.ClaimedBy));
        Assert.Equal("blair", ReviewWorkflow.Claim(waiting, "blair", Now, Lease).ClaimedBy);
    }
}
