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

public record OutboxItem(long OrderId, string ExternalRef, string CustomerRef, long SubtotalCents, long TaxCents, long TotalCents, int Attempts);

public record OutboxSummary(int Pending, int InFlight, int Posted, int DeadLetter);

public record JournalLine(string Account, long DebitCents, long CreditCents);

public record JournalEntry(string DocId, string ExternalRef, DateTimeOffset PostedAt, List<JournalLine> Lines);

public record PostResult(string DocId, bool Duplicate);

public record Finding(string Kind, long? OrderId, string ExternalRef, long ExpectedCents, long ErpCents, string Detail);

public record ReconciliationReport(int Matched, long OrdersPostedCents, long ErpDebitCents, List<Finding> Findings);

public class OrderRejectedException(string code, string message) : Exception(message)
{
    public string Code { get; } = code;
}

public class ErpUnavailableException(string message) : Exception(message);

public static class Accounts
{
    public const string Receivable = "1200";
    public const string TaxPayable = "2200";
    public const string Revenue = "4000";
}

public static class OrderMath
{
    public const int TaxBasisPoints = 825;

    // Integer half-up, identical to the expression in dbo.usp_PlaceOrder.
    public static long Tax(long subtotalCents) => (subtotalCents * TaxBasisPoints + 5000) / 10000;

    public static string ExternalRef(long orderId) => $"ORD-{orderId}";

    public static long? OrderIdOf(string externalRef) =>
        externalRef.StartsWith("ORD-", StringComparison.Ordinal) && long.TryParse(externalRef.AsSpan(4), out var id) ? id : null;

    public static List<JournalLine> Journal(long subtotalCents, long taxCents) =>
    [
        new(Accounts.Receivable, subtotalCents + taxCents, 0),
        new(Accounts.Revenue, 0, subtotalCents),
        new(Accounts.TaxPayable, 0, taxCents),
    ];
}

public static class Reconciler
{
    public static ReconciliationReport Compute(
        IReadOnlyList<(long OrderId, long TotalCents, string SyncStatus, DateTimeOffset CreatedAt)> orders,
        IReadOnlyList<JournalEntry> journals,
        DateTimeOffset now,
        int staleSeconds)
    {
        var findings = new List<Finding>();
        var byRef = journals.ToDictionary(j => j.ExternalRef);
        var matched = 0;
        long ordersPosted = 0;
        var known = new HashSet<string>();

        foreach (var o in orders.OrderBy(o => o.OrderId))
        {
            var xref = OrderMath.ExternalRef(o.OrderId);
            known.Add(xref);
            if (o.SyncStatus == "Posted")
            {
                ordersPosted += o.TotalCents;
                if (!byRef.TryGetValue(xref, out var j))
                    findings.Add(new Finding("MissingInErp", o.OrderId, xref, o.TotalCents, 0, "Order is marked posted but the ERP has no journal for it"));
                else
                {
                    var debit = j.Lines.Sum(l => l.DebitCents);
                    if (debit != o.TotalCents)
                        findings.Add(new Finding("AmountMismatch", o.OrderId, xref, o.TotalCents, debit, "ERP receivable differs from the order total"));
                    else
                        matched++;
                }
            }
            else if (o.SyncStatus == "DeadLetter")
                findings.Add(new Finding("Stuck", o.OrderId, xref, o.TotalCents, 0, "Posting failed repeatedly and is parked in the dead-letter state"));
            else if ((now - o.CreatedAt).TotalSeconds > staleSeconds)
                findings.Add(new Finding("Lagging", o.OrderId, xref, o.TotalCents, 0, "Order has waited longer than the sync window"));
        }

        foreach (var j in journals.OrderBy(j => j.ExternalRef, StringComparer.Ordinal))
        {
            var debit = j.Lines.Sum(l => l.DebitCents);
            var credit = j.Lines.Sum(l => l.CreditCents);
            if (!known.Contains(j.ExternalRef))
                findings.Add(new Finding("Orphan", null, j.ExternalRef, 0, debit, "ERP journal has no matching order"));
            if (debit != credit)
                findings.Add(new Finding("Unbalanced", OrderMath.OrderIdOf(j.ExternalRef), j.ExternalRef, credit, debit, "Journal debits and credits differ"));
        }

        var erpDebit = journals.Sum(j => j.Lines.Sum(l => l.DebitCents));
        return new ReconciliationReport(matched, ordersPosted, erpDebit, findings);
    }
}
