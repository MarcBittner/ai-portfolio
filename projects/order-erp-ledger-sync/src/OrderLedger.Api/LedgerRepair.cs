namespace OrderLedger.Api;

public record RepairResult(int Requeued, int Adjusted);

/// <summary>
/// Fixes what reconciliation finds without rewriting history: a wrong amount gets an adjusting entry,
/// a missing or stuck posting goes back to the outbox.
/// </summary>
public sealed class LedgerRepair(IOrderStore store, IErpLedger ledger, TimeProvider time, SyncOptions options, ILogger<LedgerRepair> log)
{
    public async Task<RepairResult> Run(CancellationToken ct = default)
    {
        var snapshot = await store.Snapshot(0, ct);
        var report = Reconciler.Compute(snapshot.OrderStates, snapshot.Journals, time.GetUtcNow(), options.StaleSeconds);
        int requeued = 0, adjusted = 0;
        foreach (var f in report.Findings)
        {
            if (f.OrderId is not { } id) continue;
            if (f.Kind == FindingKinds.AmountMismatch && await store.Order(id, ct) is { } order)
            {
                if (await ledger.PostAdjustment(f.ExternalRef, order.SubtotalCents, order.TaxCents, time.GetUtcNow(), ct) is { } posted)
                {
                    adjusted++;
                    log.LogWarning("Repair posted adjustment {DocId} for order {OrderId}", posted.DocId, id);
                }
            }
            else if (f.Kind is FindingKinds.MissingInErp or FindingKinds.Stuck)
            {
                requeued += await store.Requeue(id, time.GetUtcNow(), ct);
                log.LogWarning("Repair re-queued order {OrderId} ({Finding})", id, f.Kind);
            }
        }
        return new RepairResult(requeued, adjusted);
    }
}
