namespace OrderLedger.Api;

public sealed class ErpFaults
{
    readonly object gate = new();
    bool outage;
    int failNext;
    int loseReplyNext;

    public (bool Outage, int FailNext, int LoseReplyNext) State
    {
        get { lock (gate) return (outage, failNext, loseReplyNext); }
    }

    public void SetOutage(bool on) { lock (gate) outage = on; }
    public void FailNext(int n) { lock (gate) failNext = n; }
    public void LoseReplyNext(int n) { lock (gate) loseReplyNext = n; }

    public void Clear()
    {
        lock (gate) (outage, failNext, loseReplyNext) = (false, 0, 0);
    }

    public void BeforePost()
    {
        lock (gate)
        {
            if (outage) throw new ErpUnavailableException("ERP returned 503: service unavailable");
            if (failNext > 0)
            {
                failNext--;
                throw new ErpUnavailableException("ERP returned 503: transient failure");
            }
        }
    }

    public void AfterPost()
    {
        lock (gate)
        {
            if (loseReplyNext > 0)
            {
                loseReplyNext--;
                throw new ErpUnavailableException("ERP call timed out after the journal was written (reply lost)");
            }
        }
    }
}

public sealed class FaultInjectingLedger(IErpLedger inner, ErpFaults faults) : IErpLedger
{
    public async Task<PostResult> PostJournal(string externalRef, long subtotalCents, long taxCents, DateTimeOffset now, CancellationToken ct = default)
    {
        faults.BeforePost();
        var result = await inner.PostJournal(externalRef, subtotalCents, taxCents, now, ct);
        faults.AfterPost();
        return result;
    }

    public Task<PostResult?> PostAdjustment(string externalRef, long subtotalCents, long taxCents, DateTimeOffset now, CancellationToken ct = default) =>
        inner.PostAdjustment(externalRef, subtotalCents, taxCents, now, ct);

    public Task<IReadOnlyList<JournalEntry>> Entries(CancellationToken ct = default) => inner.Entries(ct);
}
