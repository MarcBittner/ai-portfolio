namespace Underwriting.Api;

public sealed record Applicant(string Name, string SsnLast4, string SsnHash);

public sealed record NewCase(ExceptionKind Kind, bool RequiresSecondReviewer, IReadOnlyList<string> Reasons, DateTimeOffset SlaDueAt);

public sealed record NewApplication(
    string IdempotencyKey,
    string RequestHash,
    Applicant Applicant,
    LoanRequest Loan,
    DecisionRecord Decision,
    NewCase? Case,
    DateTimeOffset SubmittedAt);

public sealed record ApplicationRecord(long Id, string ApplicantName, string SsnLast4, LoanRequest Loan, DateTimeOffset SubmittedAt, DecisionRecord Decision);

/// <summary>FinalOutcome is null while a review case is unresolved.</summary>
public sealed record ApplicationSummary(long Id, string ApplicantName, long LoanAmountCents, Outcome SystemOutcome, Outcome? FinalOutcome, DateTimeOffset SubmittedAt);

public sealed record SaveResult(ApplicationRecord Application, bool Duplicate);

public sealed record QueueItem(ReviewCase Case, string ApplicantName, long LoanAmountCents);

public sealed record NewAudit(DateTimeOffset At, string Actor, string Action, string Detail);

public sealed record AuditEntry(long Id, DateTimeOffset At, long ApplicationId, long? CaseId, string Actor, string Action, string Detail);

public static class AuditActions
{
    public const string Submitted = "submitted";
    public const string Decided = "decided";
    public const string Routed = "routed";
    public const string Claimed = "claimed";
    public const string Approved = "approved";
    public const string Declined = "declined";
    public const string InfoRequested = "info_requested";
    public const string SecondReviewRequired = "second_review_required";
    public const string OverrideRequested = "override_requested";
}

public static class Actors
{
    public const string Applicant = "applicant";
    public const string System = "system";
}

public sealed class IdempotencyConflictException() : Exception("That Idempotency-Key was already used for a different application");

public sealed class DemoCapException() : Exception("The demo is full; reset it to submit more applications");

public sealed class StoreBusyException() : Exception("The database is busy; try again in a few seconds");

public interface IUnderwritingStore
{
    string Kind { get; }

    Task<IReadOnlyList<RuleSet>> RuleSets(CancellationToken ct = default);

    /// <summary>The earlier submission under this key, or null. Throws <see cref="IdempotencyConflictException"/> when its hash differs. Keys compare case-sensitively.</summary>
    Task<SaveResult?> FindSubmission(string idempotencyKey, string requestHash, CancellationToken ct = default);

    /// <summary>
    /// Atomically writes the application, its decision record, the review case if any, and the audit rows
    /// submitted (actor applicant), decided and, with a case, routed (actor system).
    /// A repeat of the same key and hash returns the first one with Duplicate set.
    /// Throws <see cref="IdempotencyConflictException"/> or <see cref="DemoCapException"/>.
    /// </summary>
    Task<SaveResult> Save(NewApplication application, CancellationToken ct = default);

    Task<ApplicationRecord?> Application(long id, CancellationToken ct = default);

    /// <summary>Newest first.</summary>
    Task<IReadOnlyList<ApplicationSummary>> Applications(int take, CancellationToken ct = default);

    /// <summary>Unresolved cases by SLA due time, then resolved ones, newest resolution first.</summary>
    Task<IReadOnlyList<QueueItem>> Queue(int take, CancellationToken ct = default);

    Task<QueueItem?> Case(long id, CancellationToken ct = default);

    /// <summary>
    /// Atomically claims the unresolved case with the earliest SLA that is Open or AwaitingSecondReview, has no live lease
    /// and whose first reviewer is not <paramref name="reviewer"/>; concurrent callers get different cases.
    /// Increments the version and writes a claimed audit row. Null when nothing is claimable.
    /// </summary>
    Task<ReviewCase?> ClaimNext(string reviewer, DateTimeOffset now, TimeSpan lease, CancellationToken ct = default);

    /// <summary>Writes the case and its audit row if the stored version still equals <paramref name="expectedVersion"/>; false otherwise.</summary>
    Task<bool> SaveCase(ReviewCase updated, int expectedVersion, NewAudit audit, CancellationToken ct = default);

    /// <summary>
    /// Opens a DeclineOverride case (AwaitingSecondReview, requester as first reviewer) with its audit row.
    /// Throws <see cref="ReviewRuleException"/>: invalid_reason, not_found, not_declined (system outcome is not Decline) or override_exists.
    /// </summary>
    Task<ReviewCase> OpenOverride(long applicationId, string reviewer, string reason, DateTimeOffset now, CancellationToken ct = default);

    /// <summary>Newest first.</summary>
    Task<IReadOnlyList<AuditEntry>> Audit(long? applicationId, int take, CancellationToken ct = default);

    /// <summary>Demo only: removes all applications, cases and audit rows. Rule sets stay.</summary>
    Task Reset(CancellationToken ct = default);
}
