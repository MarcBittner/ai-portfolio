namespace OrderLedger.Api;

public interface IOrderStore
{
    string Kind { get; }
    Task<PlaceResult> PlaceOrder(string idempotencyKey, PlaceOrderRequest request, DateTimeOffset now, CancellationToken ct = default);
    Task<OrderView?> Order(long id, CancellationToken ct = default);
    Task<StoreSnapshot> Snapshot(int recentOrders, CancellationToken ct = default);
    Task<Claim> ClaimDue(int batch, DateTimeOffset now, int lockSeconds, CancellationToken ct = default);
    Task MarkPosted(long orderId, string erpDocId, DateTimeOffset now, CancellationToken ct = default);

    /// <summary>Records a failed attempt. A repeat call with the same <paramref name="attemptsSoFar"/> does nothing.</summary>
    Task MarkFailed(long orderId, int attemptsSoFar, string error, DateTimeOffset nextAttemptAt, int maxAttempts, DateTimeOffset now, CancellationToken ct = default);

    Task<int> Requeue(long orderId, DateTimeOffset now, CancellationToken ct = default);
    Task Reset(CancellationToken ct = default);
}

/// <summary>The general ledger. Posted journals are append-only: corrections are new entries.</summary>
public interface IErpLedger
{
    Task<PostResult> PostJournal(string externalRef, long subtotalCents, long taxCents, DateTimeOffset now, CancellationToken ct = default);

    /// <summary>Posts an adjusting entry that brings an existing posting to the given amounts. Returns null when nothing differs.</summary>
    Task<PostResult?> PostAdjustment(string externalRef, long subtotalCents, long taxCents, DateTimeOffset now, CancellationToken ct = default);

    Task<IReadOnlyList<JournalEntry>> Entries(CancellationToken ct = default);
}

/// <summary>Demo only: damages the simulated ERP so reconciliation has something to find.</summary>
public interface IErpSandbox
{
    Task Remove(string externalRef, CancellationToken ct = default);
    Task Tamper(string externalRef, long deltaCents, CancellationToken ct = default);
}
