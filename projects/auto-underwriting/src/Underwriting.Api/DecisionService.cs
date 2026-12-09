using Underwriting.Api.Pulls;

namespace Underwriting.Api;

public sealed record Replay(bool Matches, int RuleSetVersion, DecisionResult Recorded, DecisionResult Replayed);

public sealed class DecisionService(IUnderwritingStore store, IDataPuller puller, PiiHasher pii, TimeProvider time, ILogger<DecisionService> log)
{
    public async Task<SaveResult> Submit(string idempotencyKey, Submission s, CancellationToken ct)
    {
        var requestHash = pii.RequestHash(s);
        // Looked up first so that a retry does not pull the applicant's credit file a second time.
        if (await store.FindSubmission(idempotencyKey, requestHash, ct) is { } earlier) return earlier;

        var submittedAt = time.GetUtcNow();
        var data = await puller.Pull(new PullSubject(s.Ssn, s.ApplicantName, s.Loan.StatedMonthlyIncomeCents), ct);
        var decidedAt = time.GetUtcNow();
        var rules = RuleSet.InEffect(await store.RuleSets(ct), decidedAt);
        var inputs = Inputs(s.Loan, data);
        var result = RulesEngine.Evaluate(rules, inputs, data.Unavailable);

        var saved = await store.Save(new NewApplication(
            idempotencyKey,
            requestHash,
            new Applicant(s.ApplicantName, s.Ssn[^4..], pii.SsnHash(s.Ssn)),
            s.Loan,
            new DecisionRecord(inputs, data.Pulls, rules.Version, result, decidedAt),
            Route(result, submittedAt),
            submittedAt), ct);

        if (!saved.Duplicate)
            log.LogInformation("Application {ApplicationId} decided {Outcome} under rule set {RuleSetVersion}",
                saved.Application.Id, result.Outcome, rules.Version);
        return saved;
    }

    public async Task<Replay?> Replay(long applicationId, CancellationToken ct)
    {
        if (await store.Application(applicationId, ct) is not { } application) return null;
        var record = application.Decision;
        var rules = (await store.RuleSets(ct)).Single(r => r.Version == record.RuleSetVersion);
        var replayed = RulesEngine.Evaluate(rules, record.Inputs, record.Result.UnavailableSources);
        var matches = RulesEngine.Fingerprint(replayed) == RulesEngine.Fingerprint(record.Result);
        if (!matches) log.LogError("Replay of application {ApplicationId} does not match its decision record", applicationId);
        return new Replay(matches, record.RuleSetVersion, record.Result, replayed);
    }

    static RuleInputs Inputs(LoanRequest loan, PulledData d) => new(
        loan.LoanAmountCents,
        loan.TermMonths,
        loan.CollateralValueCents,
        loan.StatedMonthlyIncomeCents,
        d.Bureau?.CreditScore,
        d.Bureau?.TradelineCount,
        d.Bureau?.DerogatoryCount,
        d.Bureau?.BankruptcyCount,
        d.Bureau?.MonthlyDebtCents,
        d.Income?.VerifiedMonthlyIncomeCents,
        d.Income?.EmploymentMonths,
        d.Identity?.Identity,
        d.Identity?.FraudAlertCount);

    /// <summary>A referral goes to a person; if any rule failed outright, approving it takes two.</summary>
    static NewCase? Route(DecisionResult result, DateTimeOffset submittedAt)
    {
        if (result.Outcome != Outcome.Refer) return null;
        var kind = result.Exception ?? throw new InvalidOperationException("A referral has no exception kind");
        var reasons = result.Rules.Where(r => r.Verdict != Verdict.Pass).Select(r => r.RuleId)
            .Concat(result.UnavailableSources.Select(s => "unavailable:" + s))
            .ToList();
        return new NewCase(kind, result.Rules.Any(r => r.Verdict == Verdict.Fail), reasons, submittedAt + ReviewWorkflow.Sla(kind));
    }
}
