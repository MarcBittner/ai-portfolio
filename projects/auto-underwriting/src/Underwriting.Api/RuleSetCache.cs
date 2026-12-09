namespace Underwriting.Api;

/// <summary>A published rule set never changes; the short lifetime is only so that a new version is picked up.</summary>
public sealed class RuleSetCache(IUnderwritingStore store, TimeProvider time)
{
    static readonly TimeSpan Lifetime = TimeSpan.FromSeconds(30);

    sealed record Entry(IReadOnlyList<RuleSet> Sets, DateTimeOffset ReadAt);

    volatile Entry? cached;

    public async Task<IReadOnlyList<RuleSet>> All(CancellationToken ct) =>
        cached is { } e && time.GetUtcNow() - e.ReadAt < Lifetime ? e.Sets : await Read(ct);

    public async Task<RuleSet> Version(int version, CancellationToken ct) =>
        (await All(ct)).SingleOrDefault(s => s.Version == version)
        // Another instance may have decided under a version published since the last read.
        ?? (await Read(ct)).Single(s => s.Version == version);

    async Task<IReadOnlyList<RuleSet>> Read(CancellationToken ct)
    {
        var readAt = time.GetUtcNow();
        var sets = await store.RuleSets(ct);
        cached = new Entry(sets, readAt);
        return sets;
    }
}
