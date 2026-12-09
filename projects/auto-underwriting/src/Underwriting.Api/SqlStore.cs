namespace Underwriting.Api;

/// <summary>Placeholder until phase 2.</summary>
public sealed class SqlStore(string connectionString, int applicationCap = MemoryStore.DefaultCap) : IUnderwritingStore
{
    public string Kind => "sqlserver";
    Exception Missing() => new NotImplementedException($"{connectionString.Length}{applicationCap}");
    public Task<IReadOnlyList<RuleSet>> RuleSets(CancellationToken ct = default) => throw Missing();
    public Task<SaveResult?> FindSubmission(string idempotencyKey, string requestHash, CancellationToken ct = default) => throw Missing();
    public Task<SaveResult> Save(NewApplication application, CancellationToken ct = default) => throw Missing();
    public Task<ApplicationRecord?> Application(long id, CancellationToken ct = default) => throw Missing();
    public Task<IReadOnlyList<ApplicationSummary>> Applications(int take, CancellationToken ct = default) => throw Missing();
    public Task<IReadOnlyList<QueueItem>> Queue(int take, CancellationToken ct = default) => throw Missing();
    public Task<QueueItem?> Case(long id, CancellationToken ct = default) => throw Missing();
    public Task<ReviewCase?> ClaimNext(string reviewer, DateTimeOffset now, TimeSpan lease, CancellationToken ct = default) => throw Missing();
    public Task<bool> SaveCase(ReviewCase updated, int expectedVersion, NewAudit audit, CancellationToken ct = default) => throw Missing();
    public Task<ReviewCase> OpenOverride(long applicationId, string reviewer, string reason, DateTimeOffset now, CancellationToken ct = default) => throw Missing();
    public Task<IReadOnlyList<AuditEntry>> Audit(long? applicationId, int take, CancellationToken ct = default) => throw Missing();
    public Task Reset(CancellationToken ct = default) => throw Missing();
}

public static class DbBootstrap
{
    public static Task Apply(string connectionString, CancellationToken ct = default) => throw new NotImplementedException();
}
