namespace Underwriting.Api;

/// <summary>Keeps everything in process memory; behaves like <see cref="SqlStore"/> (both run the same contract tests).</summary>
public sealed class MemoryStore(int applicationCap = MemoryStore.DefaultCap) : IUnderwritingStore
{
    public const int DefaultCap = 500;

    readonly object gate = new();
    readonly List<(NewApplication New, ApplicationRecord Record)> applications = [];
    readonly Dictionary<string, int> byKey = new(StringComparer.Ordinal);
    readonly List<ReviewCase> cases = [];
    readonly List<AuditEntry> audit = [];

    public string Kind => "memory";

    public Task<IReadOnlyList<RuleSet>> RuleSets(CancellationToken ct = default) => Task.FromResult(SeedRuleSets.All);

    public Task<SaveResult?> FindSubmission(string idempotencyKey, string requestHash, CancellationToken ct = default)
    {
        lock (gate) return Task.FromResult(Find(idempotencyKey, requestHash));
    }

    SaveResult? Find(string key, string hash)
    {
        if (!byKey.TryGetValue(key, out var i)) return null;
        var (submitted, record) = applications[i];
        return submitted.RequestHash == hash ? new SaveResult(record, true) : throw new IdempotencyConflictException();
    }

    public Task<SaveResult> Save(NewApplication a, CancellationToken ct = default)
    {
        lock (gate)
        {
            if (Find(a.IdempotencyKey, a.RequestHash) is { } earlier) return Task.FromResult(earlier);
            if (applications.Count >= applicationCap) throw new DemoCapException();

            var id = applications.Count + 1;
            var record = new ApplicationRecord(id, a.Applicant.Name, a.Applicant.SsnLast4, a.Loan, a.SubmittedAt, a.Decision);
            byKey[a.IdempotencyKey] = applications.Count;
            applications.Add((a, record));

            Log(id, null, new NewAudit(a.SubmittedAt, Actors.Applicant, AuditActions.Submitted, "Application received"));
            Log(id, null, new NewAudit(a.Decision.DecidedAt, Actors.System, AuditActions.Decided,
                $"{a.Decision.Result.Outcome} under rule set v{a.Decision.RuleSetVersion}"));
            if (a.Case is { } n)
            {
                var c = new ReviewCase(cases.Count + 1, id, n.Kind, ReviewStatus.Open, n.RequiresSecondReviewer, n.Reasons,
                    a.SubmittedAt, n.SlaDueAt, null, null, null, null, null, [], null, 1);
                cases.Add(c);
                Log(id, c.Id, new NewAudit(a.Decision.DecidedAt, Actors.System, AuditActions.Routed, $"Sent to review: {n.Kind}"));
            }
            return Task.FromResult(new SaveResult(record, false));
        }
    }

    void Log(long applicationId, long? caseId, NewAudit e) =>
        audit.Add(new AuditEntry(audit.Count + 1, e.At, applicationId, caseId, e.Actor, e.Action, e.Detail));

    public Task<ApplicationRecord?> Application(long id, CancellationToken ct = default)
    {
        lock (gate) return Task.FromResult(id >= 1 && id <= applications.Count ? applications[(int)id - 1].Record : null);
    }

    public Task<IReadOnlyList<ApplicationSummary>> Applications(int take, CancellationToken ct = default)
    {
        lock (gate)
        {
            IReadOnlyList<ApplicationSummary> list = applications.AsEnumerable().Reverse().Take(take).Select(x => Summarise(x.Record)).ToList();
            return Task.FromResult(list);
        }
    }

    ApplicationSummary Summarise(ApplicationRecord r)
    {
        var system = r.Decision.Result.Outcome;
        var c = cases.LastOrDefault(x => x.ApplicationId == r.Id);
        Outcome? final = c is null ? system : c.Status switch
        {
            ReviewStatus.Approved => Outcome.Approve,
            ReviewStatus.Declined => Outcome.Decline,
            _ => null,
        };
        return new ApplicationSummary(r.Id, r.ApplicantName, r.Loan.LoanAmountCents, system, final, r.SubmittedAt);
    }

    QueueItem Item(ReviewCase c)
    {
        var a = applications[(int)c.ApplicationId - 1].Record;
        return new QueueItem(c, a.ApplicantName, a.Loan.LoanAmountCents);
    }

    public Task<IReadOnlyList<QueueItem>> Queue(int take, CancellationToken ct = default)
    {
        lock (gate)
        {
            IReadOnlyList<QueueItem> list = cases.Where(c => !c.IsResolved).OrderBy(c => c.SlaDueAt).ThenBy(c => c.Id)
                .Concat(cases.Where(c => c.IsResolved).OrderByDescending(c => c.ResolvedAt).ThenByDescending(c => c.Id))
                .Take(take).Select(Item).ToList();
            return Task.FromResult(list);
        }
    }

    public Task<QueueItem?> Case(long id, CancellationToken ct = default)
    {
        lock (gate) return Task.FromResult(id >= 1 && id <= cases.Count ? Item(cases[(int)id - 1]) : null);
    }

    public Task<ReviewCase?> ClaimNext(string reviewer, DateTimeOffset now, TimeSpan lease, CancellationToken ct = default)
    {
        lock (gate)
        {
            var next = cases
                .Where(c => c.Status is ReviewStatus.Open or ReviewStatus.AwaitingSecondReview && !c.IsClaimed(now) && c.FirstReviewer != reviewer)
                .OrderBy(c => c.SlaDueAt).ThenBy(c => c.Id).FirstOrDefault();
            if (next is null) return Task.FromResult<ReviewCase?>(null);
            var claimed = ReviewWorkflow.Claim(next, reviewer, now, lease);
            cases[(int)claimed.Id - 1] = claimed;
            Log(claimed.ApplicationId, claimed.Id, new NewAudit(now, reviewer, AuditActions.Claimed, "Claimed the next case"));
            return Task.FromResult<ReviewCase?>(claimed);
        }
    }

    public Task<bool> SaveCase(ReviewCase updated, int expectedVersion, NewAudit entry, CancellationToken ct = default)
    {
        lock (gate)
        {
            var i = (int)updated.Id - 1;
            if (i < 0 || i >= cases.Count || cases[i].Version != expectedVersion) return Task.FromResult(false);
            cases[i] = updated;
            Log(updated.ApplicationId, updated.Id, entry);
            return Task.FromResult(true);
        }
    }

    public Task<ReviewCase> OpenOverride(long applicationId, string reviewer, string reason, DateTimeOffset now, CancellationToken ct = default)
    {
        reason = ReviewWorkflow.RequireReason(reason);
        lock (gate)
        {
            if (applicationId < 1 || applicationId > applications.Count) throw new ReviewRuleException("not_found", "No such application");
            if (applications[(int)applicationId - 1].Record.Decision.Result.Outcome != Outcome.Decline)
                throw new ReviewRuleException("not_declined", "Only a system decline can be overridden");
            if (cases.Any(c => c.ApplicationId == applicationId))
                throw new ReviewRuleException("override_exists", "An override was already requested for this application");

            var c = new ReviewCase(cases.Count + 1, applicationId, ExceptionKind.DeclineOverride, ReviewStatus.AwaitingSecondReview, true,
                [reason], now, now + ReviewWorkflow.Sla(ExceptionKind.DeclineOverride), null, null, reviewer, null, null, [], null, 1);
            cases.Add(c);
            Log(applicationId, c.Id, new NewAudit(now, reviewer, AuditActions.OverrideRequested, reason));
            return Task.FromResult(c);
        }
    }

    public Task<IReadOnlyList<AuditEntry>> Audit(long? applicationId, int take, CancellationToken ct = default)
    {
        lock (gate)
        {
            IReadOnlyList<AuditEntry> list = audit.AsEnumerable().Reverse().Where(e => applicationId is null || e.ApplicationId == applicationId).Take(take).ToList();
            return Task.FromResult(list);
        }
    }

    public Task Reset(CancellationToken ct = default)
    {
        lock (gate)
        {
            applications.Clear();
            byKey.Clear();
            cases.Clear();
            audit.Clear();
        }
        return Task.CompletedTask;
    }
}
