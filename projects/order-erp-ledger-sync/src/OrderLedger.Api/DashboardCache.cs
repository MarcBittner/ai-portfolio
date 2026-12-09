namespace OrderLedger.Api;

/// <summary>
/// Shares one snapshot between all readers, so database load does not grow with the number of open browser tabs.
/// Writes through this instance invalidate it at once; the maximum age covers writes made elsewhere.
/// </summary>
public sealed class DashboardCache(IOrderStore store, TimeProvider time) : IDisposable
{
    public const int RecentOrders = 50;
    static readonly TimeSpan MaxAge = TimeSpan.FromSeconds(5);

    sealed record Entry(StoreSnapshot Snapshot, long Version, DateTimeOffset LoadedAt);

    readonly SemaphoreSlim loading = new(1, 1);
    Entry? entry;
    long version;

    public void Invalidate() => Interlocked.Increment(ref version);

    public async Task<StoreSnapshot> Get(CancellationToken ct = default)
    {
        if (Fresh(Volatile.Read(ref entry)) is { } hit) return hit;
        await loading.WaitAsync(ct);
        try
        {
            if (Fresh(entry) is { } loaded) return loaded;
            var v = Interlocked.Read(ref version);
            var snapshot = await store.Snapshot(RecentOrders, ct);
            Volatile.Write(ref entry, new Entry(snapshot, v, time.GetUtcNow()));
            return snapshot;
        }
        finally
        {
            loading.Release();
        }
    }

    StoreSnapshot? Fresh(Entry? e) =>
        e is not null && e.Version == Interlocked.Read(ref version) && time.GetUtcNow() - e.LoadedAt < MaxAge ? e.Snapshot : null;

    public void Dispose() => loading.Dispose();
}
