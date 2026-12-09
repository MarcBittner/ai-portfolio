namespace Underwriting.Api;

public sealed record ReviewView(
    long Id,
    long ApplicationId,
    ExceptionKind Kind,
    ReviewStatus Status,
    bool RequiresSecondReviewer,
    IReadOnlyList<string> Reasons,
    DateTimeOffset CreatedAt,
    DateTimeOffset SlaDueAt,
    string? ClaimedBy,
    DateTimeOffset? LeaseExpiresAt,
    string? FirstReviewer,
    string? ResolvedBy,
    DateTimeOffset? ResolvedAt,
    IReadOnlyList<string> ReasonCodes,
    int Version,
    string ApplicantName,
    long LoanAmountCents,
    bool Claimed,
    bool Overdue);

public sealed record ApplicationDetail(
    long Id,
    string ApplicantName,
    string SsnLast4,
    DateTimeOffset SubmittedAt,
    LoanRequest Loan,
    DecisionRecord Decision,
    Outcome? FinalOutcome,
    ReviewView? Review,
    IReadOnlyList<AuditEntry> Audit);

public sealed class Views(IUnderwritingStore store, TimeProvider time)
{
    const int AuditPerApplication = 100;

    public ReviewView Review(QueueItem item)
    {
        var c = item.Case;
        var now = time.GetUtcNow();
        return new ReviewView(c.Id, c.ApplicationId, c.Kind, c.Status, c.RequiresSecondReviewer, c.Reasons, c.CreatedAt, c.SlaDueAt,
            c.ClaimedBy, c.LeaseExpiresAt, c.FirstReviewer, c.ResolvedBy, c.ResolvedAt, c.ReasonCodes, c.Version,
            item.ApplicantName, item.LoanAmountCents, c.IsClaimed(now), !c.IsResolved && now > c.SlaDueAt);
    }

    public async Task<ApplicationDetail> Detail(ApplicationRecord a, CancellationToken ct)
    {
        var newestFirst = await store.Audit(a.Id, AuditPerApplication, ct);
        var caseId = newestFirst.Select(e => e.CaseId).FirstOrDefault(id => id is not null);
        var item = caseId is long id ? await store.Case(id, ct) : null;
        Outcome? final = item?.Case.Status switch
        {
            null => a.Decision.Result.Outcome,
            ReviewStatus.Approved => Outcome.Approve,
            ReviewStatus.Declined => Outcome.Decline,
            _ => null,
        };
        return new ApplicationDetail(a.Id, a.ApplicantName, a.SsnLast4, a.SubmittedAt, a.Loan, a.Decision, final,
            item is null ? null : Review(item), newestFirst.Reverse().ToList());
    }
}
