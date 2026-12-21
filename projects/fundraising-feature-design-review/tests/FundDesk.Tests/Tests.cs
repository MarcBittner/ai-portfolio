using FundDesk.Api;
using Xunit;

public class GiftTests
{
    private static GiftStore Store() => new(Path.Combine(Path.GetTempPath(), $"t-{Guid.NewGuid():N}.db"));

    [Fact]
    public void Same_key_returns_the_same_gift()
    {
        var s = Store();
        var a = s.Give("Ana", 5000, "k");
        var b = s.Give("Ana", 5000, "k");
        Assert.Equal(a.Id, b.Id);
        Assert.True(b.Replayed);
        Assert.Equal(1, s.Totals().Count);
    }

    [Fact]
    public void Key_reused_for_another_gift_is_refused()
    {
        var s = Store();
        s.Give("Ana", 5000, "k");
        Assert.Throws<KeyReusedException>(() => s.Give("Ana", 6000, "k"));
    }

    [Fact]
    public void Without_a_key_retries_double_charge() => Assert.Equal(3, Scenarios.Retry(protect: false).Gifts);

    [Fact]
    public void With_a_key_retries_charge_once() => Assert.True(Scenarios.Retry(protect: true).Ok);

    [Fact]
    public void Concurrent_double_submits_count_each_donor_once()
    {
        for (var i = 0; i < 3; i++) Assert.True(Scenarios.Rush(40).Ok);
    }

    [Theory]
    [InlineData(10000, 3)]
    [InlineData(1, 1)]
    [InlineData(100, 7)]
    [InlineData(99999, 12)]
    public void Installments_sum_to_the_pledge(long cents, int count)
    {
        var plan = GiftStore.Schedule(cents, count, new DateOnly(2027, 1, 31));
        Assert.Equal(cents, plan.Sum(p => p.Cents));
        Assert.True(plan.Max(p => p.Cents) - plan.Min(p => p.Cents) <= 1);
    }

    [Fact]
    public void Pledge_dates_stay_in_month_end() =>
        Assert.Equal("2027-02-28", GiftStore.Schedule(300, 3, new DateOnly(2027, 1, 31))[1].Due);
}

public class ReviewTests
{
    [Fact]
    public void First_draft_has_blockers() =>
        Assert.Contains(Reviews.ReviewDoc(Reviews.DocV1, 1, null).Open, f => f.Severity == "blocker");

    [Fact]
    public void Revised_draft_is_approved_and_resolves_findings()
    {
        var r1 = Reviews.ReviewDoc(Reviews.DocV1, 1, null);
        var r2 = Reviews.ReviewDoc(Reviews.DocV2, 2, r1.Open.Select(f => f.Id));
        Assert.True(r2.Approved);
        Assert.Equal(r1.Open.Count, r2.Resolved.Count);
    }

    [Fact]
    public void A_fix_to_one_section_resolves_only_that_finding()
    {
        var doc = Reviews.DocV1.Replace("change or stop it.", "change or stop it. Non-goal: changing past gifts.");
        var r = Reviews.ReviewDoc(doc, 2, Reviews.ReviewDoc(Reviews.DocV1, 1, null).Open.Select(f => f.Id));
        Assert.Contains("Goals", r.Resolved);
        Assert.DoesNotContain("Goals", r.Open.Select(f => f.Id));
        Assert.False(r.Approved);
    }

    [Fact]
    public void Sample_code_gets_four_notes_each_with_a_reason()
    {
        var notes = Reviews.ReviewCode(Reviews.CodeSample);
        Assert.Equal(4, notes.Count);
        Assert.All(notes, n => Assert.False(string.IsNullOrWhiteSpace(n.Why + n.Try)));
    }

    [Fact]
    public void Clean_code_gets_no_notes() =>
        Assert.Empty(Reviews.ReviewCode("public void Donate(string donor, long cents, string key) { /* transaction, key */ db.Execute(\"INSERT INTO gift(donor, cents, key) VALUES(@d,@c,@k)\"); }"));
}
