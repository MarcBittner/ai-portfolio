namespace OrderLedger.Api;

/// <summary>Builds the read models from a snapshot; no database access of its own.</summary>
public sealed class Views(IOrderStore store, ErpFaults faults, GlAccountMap accounts, SyncOptions options, DemoOptions demo, TimeProvider time)
{
    public object Status(StoreSnapshot s)
    {
        var (outage, failNext, loseReplyNext) = faults.State;
        return new
        {
            store = store.Kind,
            demo = demo.Enabled,
            outbox = s.Summary,
            erp = new { outage, failNext, loseReplyNext },
            taxBasisPoints = OrderMath.TaxBasisPoints,
        };
    }

    public ReconciliationReport Reconciliation(StoreSnapshot s) =>
        Reconciler.Compute(s.OrderStates, s.Journals, time.GetUtcNow(), options.StaleSeconds);

    public F0911Batch JdeBatch(StoreSnapshot s) => JdeF0911.Build(
        s.Journals.Select(e => (e.DocId, e.ExternalRef, e.PostedAt.UtcDateTime, (IReadOnlyList<JournalLine>)e.Lines)),
        accounts,
        "B" + time.GetUtcNow().ToString("yyMMdd", System.Globalization.CultureInfo.InvariantCulture));
}
