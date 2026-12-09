namespace OrderLedger.Api;

public record Product(string Sku, string Name, long PriceCents, int Stock);

public record OrderLineIn(string Sku, int Qty);

public record PlaceOrderRequest(string CustomerRef, List<OrderLineIn> Lines);

public record OrderLineView(string Sku, int Qty, long UnitPriceCents);

public record OrderView(
    long Id,
    string ExternalRef,
    string CustomerRef,
    long SubtotalCents,
    long TaxCents,
    long TotalCents,
    DateTimeOffset CreatedAt,
    string SyncStatus,
    int Attempts,
    string? LastError,
    string? ErpDocId,
    List<OrderLineView> Lines);

public record PlaceResult(OrderView Order, bool Duplicate);

public record OutboxItem(long OrderId, string ExternalRef, long SubtotalCents, long TaxCents, int Attempts);

/// <param name="NextDueAt">Earliest due time among unfinished rows that were not claimed; null when there is nothing to wait for.</param>
public record Claim(IReadOnlyList<OutboxItem> Items, DateTimeOffset? NextDueAt);

public record OutboxSummary(int Pending, int InFlight, int Posted, int DeadLetter);

public record JournalEntry(string DocId, string ExternalRef, DateTimeOffset PostedAt, string EntryType, List<JournalLine> Lines);

public record PostResult(string DocId, bool Duplicate);

public record OrderState(long OrderId, long TotalCents, string SyncStatus, DateTimeOffset CreatedAt);

/// <summary>Everything the read endpoints need, loaded in one database round trip.</summary>
public record StoreSnapshot(
    IReadOnlyList<Product> Products,
    IReadOnlyList<OrderView> RecentOrders,
    IReadOnlyList<OrderState> OrderStates,
    IReadOnlyList<JournalEntry> Journals)
{
    public OutboxSummary Summary => new(
        OrderStates.Count(o => o.SyncStatus == SyncStatus.Pending),
        OrderStates.Count(o => o.SyncStatus == SyncStatus.InFlight),
        OrderStates.Count(o => o.SyncStatus == SyncStatus.Posted),
        OrderStates.Count(o => o.SyncStatus == SyncStatus.DeadLetter));
}

public record Finding(string Kind, long? OrderId, string ExternalRef, long ExpectedCents, long ErpCents, string Detail);

public record ReconciliationReport(int Matched, long OrdersPostedCents, long ErpReceivableCents, List<Finding> Findings);

public static class SyncStatus
{
    public const string Pending = "Pending";
    public const string InFlight = "InFlight";
    public const string Posted = "Posted";
    public const string DeadLetter = "DeadLetter";
}

public static class EntryTypes
{
    public const string Sale = "Sale";
    public const string Adjustment = "Adjustment";
}

public static class FindingKinds
{
    public const string MissingInErp = "MissingInErp";
    public const string AmountMismatch = "AmountMismatch";
    public const string Stuck = "Stuck";
    public const string Lagging = "Lagging";
    public const string Orphan = "Orphan";
    public const string Unbalanced = "Unbalanced";
}

public class OrderRejectedException(string code, string message) : Exception(message)
{
    public const string DemoCap = "demo_cap";

    public string Code { get; } = code;
}

public class ErpUnavailableException(string message) : Exception(message);

public static class OrderRules
{
    public const int MaxLines = 20;
    public const int MaxQty = 1000;
    public const int MaxSkuLength = 40;
    public const int MaxCustomerRefLength = 40;
    public const int MaxKeyLength = 64;
    public const string ShopifyKeyPrefix = "shopify-";

    public static string? Validate(string idempotencyKey, PlaceOrderRequest request)
    {
        if (string.IsNullOrWhiteSpace(idempotencyKey) || idempotencyKey.Length > MaxKeyLength || idempotencyKey.Any(c => c is < ' ' or > '~'))
            return $"Idempotency-Key header (1-{MaxKeyLength} printable ASCII characters) is required";
        // Reserved so an anonymous API caller cannot claim the key of a Shopify order before its webhook arrives.
        if (idempotencyKey.StartsWith(ShopifyKeyPrefix, StringComparison.OrdinalIgnoreCase))
            return $"Idempotency-Key must not start with '{ShopifyKeyPrefix}'";
        if (string.IsNullOrWhiteSpace(request.CustomerRef) || request.CustomerRef.Length > MaxCustomerRefLength || request.CustomerRef.Any(char.IsControl))
            return $"customerRef (1-{MaxCustomerRefLength} characters) is required";
        if (request.Lines is not { Count: >= 1 and <= MaxLines } || !request.Lines.All(IsValidLine))
            return $"1-{MaxLines} lines are required, each with a sku and a qty from 1 to {MaxQty}";
        return null;
    }

    public static bool IsValidLine(OrderLineIn? line) =>
        line is not null && !string.IsNullOrWhiteSpace(line.Sku) && line.Sku.Length <= MaxSkuLength && line.Qty is >= 1 and <= MaxQty;
}
