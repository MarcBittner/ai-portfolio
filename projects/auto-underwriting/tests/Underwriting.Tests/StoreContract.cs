using Underwriting.Api;

namespace Underwriting.Tests;

/// <summary>Behaviour every store must have; run once per implementation.</summary>
public abstract class StoreContract : IAsyncLifetime
{
    static readonly DateTimeOffset Now = Samples.Now;
    static readonly TimeSpan Lease = TimeSpan.FromMinutes(5);

    protected IUnderwritingStore Store = null!;

    protected abstract Task<IUnderwritingStore> Create(int cap);

    public async Task InitializeAsync()
    {
        Store = await Create(MemoryStore.DefaultCap);
        await Store.Reset();
    }

    public Task DisposeAsync() => Task.CompletedTask;

    protected static NewApplication Application(string key, RuleInputs? inputs = null, string hash = "hash-1", DateTimeOffset? slaDue = null)
    {
        var result = Samples.Evaluate(inputs ?? Samples.Clean);
        var record = new DecisionRecord(inputs ?? Samples.Clean, [new PullResult("credit-bureau", PullStatus.Ok, 1, 12, null)], Samples.Rules.Version, result, Now);
        var routed = result.Outcome == Outcome.Refer
            ? new NewCase(result.Exception!.Value, result.Rules.Any(r => r.Verdict == Verdict.Fail), result.Rules.Where(r => r.Verdict != Verdict.Pass).Select(r => r.RuleId).ToList(), slaDue ?? Now.AddHours(24))
            : null;
        return new NewApplication(key, hash, new Applicant("Test Applicant", "0001", new string('a', 64)), Samples.Loan, record, routed, Now);
    }

    static RuleInputs Thin => Samples.Clean with { CreditScore = null, TradelineCount = 1 };
    static RuleInputs Declined => Samples.Clean with { MonthlyDebtCents = 600_000 };

    [Fact]
    public async Task Rule_sets_round_trip()
    {
        var stored = (await Store.RuleSets()).OrderBy(s => s.Version).ToList();
        Assert.Equal(SeedRuleSets.All.Count, stored.Count);
        foreach (var (expected, actual) in SeedRuleSets.All.Zip(stored))
        {
            Assert.Equal((expected.Version, expected.EffectiveFrom), (actual.Version, actual.EffectiveFrom));
            Assert.Equal(expected.Rules.OrderBy(r => r.Rank), actual.Rules.OrderBy(r => r.Rank));
            Assert.Equal(expected.Tiers.OrderBy(t => t.MinScore), actual.Tiers.OrderBy(t => t.MinScore));
        }
    }

    [Fact]
    public async Task A_stored_decision_replays_to_the_same_result()
    {
        var saved = await Store.Save(Application("k-replay", Declined));
        var read = (await Store.Application(saved.Application.Id))!;
        var rules = (await Store.RuleSets()).Single(s => s.Version == read.Decision.RuleSetVersion);
        var replayed = RulesEngine.Evaluate(rules, read.Decision.Inputs, read.Decision.Result.UnavailableSources);
        Assert.Equal(RulesEngine.Fingerprint(read.Decision.Result), RulesEngine.Fingerprint(replayed));
        Assert.Equal(Declined, read.Decision.Inputs);
        Assert.Equal(Samples.Loan, read.Loan);
        Assert.Equal("0001", read.SsnLast4);
    }

    [Fact]
    public async Task The_same_key_stores_one_application_and_a_changed_body_is_refused()
    {
        Assert.Null(await Store.FindSubmission("k1", "hash-1"));
        var first = await Store.Save(Application("k1"));
        var again = await Store.Save(Application("k1"));
        Assert.Equal((false, true, first.Application.Id), (first.Duplicate, again.Duplicate, again.Application.Id));
        Assert.Equal(first.Application.Id, (await Store.FindSubmission("k1", "hash-1"))!.Application.Id);
        await Assert.ThrowsAsync<IdempotencyConflictException>(() => Store.Save(Application("k1", hash: "hash-2")));
        await Assert.ThrowsAsync<IdempotencyConflictException>(() => Store.FindSubmission("k1", "hash-2"));
        Assert.False((await Store.Save(Application("K1"))).Duplicate);
        Assert.Equal(2, (await Store.Applications(10)).Count);
    }

    [Fact]
    public async Task Concurrent_submissions_with_one_key_store_one_application()
    {
        var results = await Task.WhenAll(Enumerable.Range(0, 8).Select(_ => Task.Run(() => Store.Save(Application("k-race", Thin)))));
        Assert.Single(results.Select(r => r.Application.Id).Distinct());
        Assert.Single(results, r => !r.Duplicate);
        Assert.Single(await Store.Queue(10));
    }

    [Fact]
    public async Task Saving_writes_the_audit_trail_and_routes_referrals()
    {
        var saved = await Store.Save(Application("k1", Thin));
        var trail = await Store.Audit(saved.Application.Id, 10);
        Assert.Equal(["routed", "decided", "submitted"], trail.Select(e => e.Action));
        var item = Assert.Single(await Store.Queue(10));
        Assert.Equal((ReviewStatus.Open, saved.Application.Id, 1), (item.Case.Status, item.Case.ApplicationId, item.Case.Version));
        Assert.Equal(item.Case.Id, (await Store.Case(item.Case.Id))!.Case.Id);
        var summary = Assert.Single(await Store.Applications(10));
        Assert.Equal((Outcome.Refer, (Outcome?)null), (summary.SystemOutcome, summary.FinalOutcome));
    }

    [Fact]
    public async Task Claim_next_takes_the_most_urgent_case_and_never_the_same_one_twice()
    {
        await Store.Save(Application("later", Thin, slaDue: Now.AddHours(24)));
        var urgent = await Store.Save(Application("urgent", Thin, slaDue: Now.AddHours(4)));
        var first = (await Store.ClaimNext("alex", Now, Lease))!;
        Assert.Equal(urgent.Application.Id, first.ApplicationId);
        Assert.Equal(("alex", Now + Lease, 2), (first.ClaimedBy, first.LeaseExpiresAt!.Value, first.Version));
        Assert.NotEqual(first.Id, (await Store.ClaimNext("blair", Now, Lease))!.Id);
        Assert.Null(await Store.ClaimNext("casey", Now, Lease));
        Assert.Equal(first.Id, (await Store.ClaimNext("casey", Now + Lease, Lease))!.Id);
    }

    [Fact]
    public async Task Concurrent_claimers_get_different_cases()
    {
        for (var i = 0; i < 4; i++) await Store.Save(Application("k" + i, Thin));
        var claims = await Task.WhenAll(Enumerable.Range(0, 8).Select(i => Task.Run(() => Store.ClaimNext("r" + i, Now, Lease))));
        var got = claims.Where(c => c is not null).Select(c => c!.Id).ToList();
        Assert.Equal(got.Count, got.Distinct().Count());
        // READPAST may skip a row another claimer has locked, so a caller can come away empty; a retry drains the rest.
        while (await Store.ClaimNext("late", Now, Lease) is { } more) got.Add(more.Id);
        Assert.Equal(4, got.Distinct().Count());
    }

    [Fact]
    public async Task A_stale_version_cannot_overwrite_a_case()
    {
        await Store.Save(Application("k1", Thin));
        var open = (await Store.Queue(1))[0].Case;
        var mine = ReviewWorkflow.Claim(open, "alex", Now, Lease);
        var theirs = ReviewWorkflow.Claim(open, "blair", Now, Lease);
        var audit = new NewAudit(Now, "alex", AuditActions.Claimed, "Claimed");
        Assert.True(await Store.SaveCase(mine, open.Version, audit));
        Assert.False(await Store.SaveCase(theirs, open.Version, audit with { Actor = "blair" }));
        Assert.Equal("alex", (await Store.Case(open.Id))!.Case.ClaimedBy);
        Assert.DoesNotContain(await Store.Audit(open.ApplicationId, 10), e => e.Actor == "blair");
    }

    [Fact]
    public async Task A_resolved_case_keeps_its_fields_and_sets_the_final_outcome()
    {
        await Store.Save(Application("k1", Thin));
        var claimed = (await Store.ClaimNext("alex", Now, Lease))!;
        var done = ReviewWorkflow.Act(claimed, new ReviewAction(ReviewActionKind.Decline, "alex", "No verifiable credit history", ["THIN_FILE"], "a1"), Now);
        Assert.True(await Store.SaveCase(done, claimed.Version, new NewAudit(Now, "alex", AuditActions.Declined, "No verifiable credit history")));
        var read = (await Store.Case(done.Id))!.Case;
        Assert.Equal((ReviewStatus.Declined, "alex", Now, done.LastActionKey, done.Version), (read.Status, read.ResolvedBy, read.ResolvedAt!.Value, read.LastActionKey, read.Version));
        Assert.Equal(["THIN_FILE"], read.ReasonCodes);
        Assert.Equal(done.Reasons, read.Reasons);
        Assert.Equal(Outcome.Decline, (await Store.Applications(1))[0].FinalOutcome);
    }

    [Fact]
    public async Task Only_a_system_decline_can_be_overridden_once_and_not_by_the_requester_alone()
    {
        var approved = await Store.Save(Application("ok"));
        var declined = await Store.Save(Application("no", Declined));
        Assert.Equal("not_declined", (await Assert.ThrowsAsync<ReviewRuleException>(() => Store.OpenOverride(approved.Application.Id, "alex", "Strong compensating factors", Now))).Code);
        Assert.Equal("not_found", (await Assert.ThrowsAsync<ReviewRuleException>(() => Store.OpenOverride(999, "alex", "Strong compensating factors", Now))).Code);

        var c = await Store.OpenOverride(declined.Application.Id, "alex", "Strong compensating factors", Now);
        Assert.Equal((ReviewStatus.AwaitingSecondReview, "alex", true), (c.Status, c.FirstReviewer, c.RequiresSecondReviewer));
        Assert.Equal("override_exists", (await Assert.ThrowsAsync<ReviewRuleException>(() => Store.OpenOverride(declined.Application.Id, "blair", "Strong compensating factors", Now))).Code);
        Assert.Null(await Store.ClaimNext("alex", Now, Lease));
        Assert.Equal(c.Id, (await Store.ClaimNext("blair", Now, Lease))!.Id);
    }

    [Fact]
    public async Task An_override_without_a_real_reason_is_refused()
    {
        var declined = await Store.Save(Application("no", Declined));
        var e = await Assert.ThrowsAsync<ReviewRuleException>(() => Store.OpenOverride(declined.Application.Id, "alex", "   ok    ", Now));
        Assert.Equal(ReviewWorkflow.InvalidReason, e.Code);
        Assert.Empty(await Store.Queue(10));
    }

    [Fact]
    public async Task The_demo_cap_holds_and_reset_empties_the_store()
    {
        var small = await Create(2);
        await small.Reset();
        await small.Save(Application("a"));
        await small.Save(Application("b", Thin));
        await Assert.ThrowsAsync<DemoCapException>(() => small.Save(Application("c")));
        Assert.True((await small.Save(Application("a"))).Duplicate);
        await small.Reset();
        Assert.Empty(await small.Applications(10));
        Assert.Empty(await small.Queue(10));
        Assert.Empty(await small.Audit(null, 10));
        Assert.Equal(1, (await small.Save(Application("c"))).Application.Id);
    }
}

public sealed class MemoryStoreTests : StoreContract
{
    protected override Task<IUnderwritingStore> Create(int cap) => Task.FromResult<IUnderwritingStore>(new MemoryStore(cap));
}
