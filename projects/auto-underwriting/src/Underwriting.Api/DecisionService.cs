using System.Collections.Concurrent;
using Underwriting.Api.Pulls;

namespace Underwriting.Api;

public sealed record Replay(bool Matches, int RuleSetVersion, DecisionResult Recorded, DecisionResult Replayed);

public sealed class DecisionService(IUnderwritingStore store, RuleSetCache ruleSets, IDataPuller puller, PiiHasher pii, TimeProvider time, ILogger<DecisionService> log)
{
    // Longer than the slowest pull PullOptions allows (about 40 s), so in practice only a hung database reaches it.
    static readonly TimeSpan ServerTimeout = TimeSpan.FromSeconds(60);

    readonly ConcurrentDictionary<(string Key, string RequestHash), Lazy<Task<SaveResult>>> inFlight = new();

    /// <summary>Concurrent calls with one key and body share one run. <paramref name="ct"/> stops only this caller's wait.</summary>
    public async Task<SaveResult> Submit(string idempotencyKey, Submission s, CancellationToken ct)
    {
        ct.ThrowIfCancellationRequested();
        var id = (idempotencyKey, pii.RequestHash(s));
        var mine = new Lazy<Task<SaveResult>>(() => Run(id, s));
        var shared = inFlight.GetOrAdd(id, mine);
        var saved = await shared.Value.WaitAsync(ct);
        return shared == mine ? saved : saved with { Duplicate = true };
    }

    async Task<SaveResult> Run((string Key, string RequestHash) id, Submission s)
    {
        try
        {
            // Not the request's token: once the bureau has been queried, the pull must be recorded even if the client has gone.
            using var timeout = new CancellationTokenSource(ServerTimeout, time);
            // Looked up first so that a retry does not pull the applicant's credit file a second time.
            return await store.FindSubmission(id.Key, id.RequestHash, timeout.Token)
                ?? await Decide(id.Key, id.RequestHash, s, timeout.Token);
        }
        // Every caller may have gone, so a failure after the bureau was queried is logged here. Type only: a message can hold PII.
        catch (Exception e) when (e is not (DemoCapException or IdempotencyConflictException))
        {
            log.LogError("Submission failed: {Error}", e.GetType().Name);
            throw;
        }
        finally
        {
            inFlight.TryRemove(id, out _);
        }
    }

    async Task<SaveResult> Decide(string idempotencyKey, string requestHash, Submission s, CancellationToken ct)
    {
        var submittedAt = time.GetUtcNow();
        var data = await puller.Pull(new PullSubject(s.Ssn, s.ApplicantName, s.Loan.StatedMonthlyIncomeCents), ct);
        var decidedAt = time.GetUtcNow();
        var rules = RuleSet.InEffect(await ruleSets.All(ct), decidedAt);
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
        var rules = await ruleSets.Version(record.RuleSetVersion, ct);
        var unavailable = record.Pulls.Where(p => p.Status != PullStatus.Ok).Select(p => p.Source).ToList();
        var replayed = RulesEngine.Evaluate(rules, record.Inputs, unavailable);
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
