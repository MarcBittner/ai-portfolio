namespace OrderLedger.Api;

public interface IOrderStore
{
    string Kind { get; }
    Task<IReadOnlyList<Product>> Products();
    Task<PlaceResult> PlaceOrder(string idempotencyKey, PlaceOrderRequest request, DateTimeOffset now);
    Task<IReadOnlyList<OrderView>> Orders(int top);
    Task<int> OrderCount();
    Task<OrderView?> Order(long id);
    Task<IReadOnlyList<OutboxItem>> ClaimDue(int batch, DateTimeOffset now, int lockSeconds);
    Task MarkPosted(long orderId, string erpDocId, DateTimeOffset now);
    Task MarkFailed(long orderId, string error, DateTimeOffset nextAttemptAt, int maxAttempts, DateTimeOffset now);
    Task<int> Requeue(long? orderId, DateTimeOffset now);
    Task<OutboxSummary> Summary();
    Task<ReconciliationReport> Reconcile(DateTimeOffset now, int staleSeconds);
    Task Reset();
}

public interface IErpLedger
{
    Task<PostResult> PostJournal(string externalRef, long subtotalCents, long taxCents, DateTimeOffset now);
    Task<IReadOnlyList<JournalEntry>> Entries();
    Task Remove(string externalRef);
    Task Tamper(string externalRef, long deltaCents);
}
