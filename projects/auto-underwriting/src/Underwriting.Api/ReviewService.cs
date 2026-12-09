namespace Underwriting.Api;

public sealed class ReviewService(IUnderwritingStore store, ApiOptions options, TimeProvider time, ILogger<ReviewService> log)
{
    public const string NotFound = "not_found";
    public const string Conflict = "conflict";
    const int MaxAttempts = 3;

    public Task<QueueItem> Claim(long caseId, string reviewer, CancellationToken ct) => Change(caseId, c =>
    {
        var now = time.GetUtcNow();
        return (ReviewWorkflow.Claim(c.Case, reviewer, now, options.Lease), new NewAudit(now, reviewer, AuditActions.Claimed, "Claimed the case"));
    }, ct);

    public async Task<QueueItem?> ClaimNext(string reviewer, CancellationToken ct)
    {
        if (await store.ClaimNext(reviewer, time.GetUtcNow(), options.Lease, ct) is not { } claimed) return null;
        return await Find(claimed.Id, ct);
    }

    public Task<QueueItem> Act(long caseId, string reviewer, string idempotencyKey, ReviewActionKind kind, ActionRequest request, CancellationToken ct) => Change(caseId, item =>
    {
        var codes = request.ReasonCodes ?? [];
        if (codes.Any(c => c is null)) throw new ReviewRuleException(ReviewWorkflow.InvalidReasonCodes, "Reason codes must not be null");
        var reason = Validation.Reason(request.Reason, item.ApplicantName);
        var now = time.GetUtcNow();
        var updated = ReviewWorkflow.Act(item.Case, new ReviewAction(kind, reviewer, reason, codes.OfType<string>().ToList(), idempotencyKey), now);
        return (updated, new NewAudit(now, reviewer, AuditAction(updated.Status), reason));
    }, ct);

    public async Task<QueueItem> Override(long applicationId, string reviewer, string? reason, CancellationToken ct)
    {
        var application = await store.Application(applicationId, ct) ?? throw new ReviewRuleException(NotFound, "No such application");
        var opened = await store.OpenOverride(applicationId, reviewer, Validation.Reason(reason, application.ApplicantName), time.GetUtcNow(), ct);
        log.LogInformation("{Reviewer} requested an override on application {ApplicationId}, case {CaseId}", reviewer, applicationId, opened.Id);
        return new QueueItem(opened, application.ApplicantName, application.Loan.LoanAmountCents);
    }

    /// <summary>
    /// Compare-and-swap: if someone else changed the case between the read and the write, the rule is applied again
    /// to what they left. A change that returns the case unchanged (a repeated action) writes nothing.
    /// </summary>
    async Task<QueueItem> Change(long caseId, Func<QueueItem, (ReviewCase, NewAudit)> change, CancellationToken ct)
    {
        for (var attempt = 0; attempt < MaxAttempts; attempt++)
        {
            var item = await Find(caseId, ct);
            var (updated, audit) = change(item);
            if (ReferenceEquals(updated, item.Case)) return item;
            if (await store.SaveCase(updated, item.Case.Version, audit, ct))
            {
                log.LogInformation("{Reviewer}: case {CaseId} {Action}", audit.Actor, caseId, audit.Action);
                return item with { Case = updated };
            }
        }
        throw new ReviewRuleException(Conflict, "The case kept changing; reload and try again");
    }

    async Task<QueueItem> Find(long caseId, CancellationToken ct) =>
        await store.Case(caseId, ct) ?? throw new ReviewRuleException(NotFound, "No such review case");

    static string AuditAction(ReviewStatus after) => after switch
    {
        ReviewStatus.Approved => AuditActions.Approved,
        ReviewStatus.Declined => AuditActions.Declined,
        ReviewStatus.InfoRequested => AuditActions.InfoRequested,
        ReviewStatus.AwaitingSecondReview => AuditActions.SecondReviewRequired,
        _ => throw new InvalidOperationException("No audit action for status " + after),
    };
}
