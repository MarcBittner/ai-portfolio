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
    public async Task<PostResult> PostJournal(string externalRef, long subtotalCents, long taxCents, DateTimeOffset now)
    {
        faults.BeforePost();
        var result = await inner.PostJournal(externalRef, subtotalCents, taxCents, now);
        faults.AfterPost();
        return result;
    }

    public Task<IReadOnlyList<JournalEntry>> Entries() => inner.Entries();
    public Task Remove(string externalRef) => inner.Remove(externalRef);
    public Task Tamper(string externalRef, long deltaCents) => inner.Tamper(externalRef, deltaCents);
}

public record SyncOptions(int Batch = 10, int LockSeconds = 30, int MaxAttempts = 5, double BackoffBaseSeconds = 2, double BackoffCapSeconds = 30, int StaleSeconds = 20);

public sealed class OutboxProcessor(IOrderStore store, IErpLedger ledger, TimeProvider time, SyncOptions options)
{
    readonly SemaphoreSlim one = new(1, 1);

    public static TimeSpan Backoff(SyncOptions o, int attemptsSoFar) =>
        TimeSpan.FromSeconds(Math.Min(o.BackoffCapSeconds, o.BackoffBaseSeconds * Math.Pow(2, attemptsSoFar)));

    public async Task<int> RunOnce()
    {
        await one.WaitAsync();
        try
        {
            var now = time.GetUtcNow();
            var items = await store.ClaimDue(options.Batch, now, options.LockSeconds);
            var posted = 0;
            foreach (var item in items)
            {
                try
                {
                    var r = await ledger.PostJournal(item.ExternalRef, item.SubtotalCents, item.TaxCents, time.GetUtcNow());
                    await store.MarkPosted(item.OrderId, r.DocId, time.GetUtcNow());
                    posted++;
                }
                catch (ErpUnavailableException e)
                {
                    await store.MarkFailed(item.OrderId, e.Message, time.GetUtcNow() + Backoff(options, item.Attempts), options.MaxAttempts, time.GetUtcNow());
                }
            }
            return posted;
        }
        finally
        {
            one.Release();
        }
    }
}

public sealed class SyncWorker(OutboxProcessor processor, ILogger<SyncWorker> log) : BackgroundService
{
    protected override async Task ExecuteAsync(CancellationToken ct)
    {
        using var timer = new PeriodicTimer(TimeSpan.FromMilliseconds(500));
        try
        {
            do
            {
                try { await processor.RunOnce(); }
                catch (Exception e) when (e is not OperationCanceledException) { log.LogError(e, "outbox run failed"); }
            }
            while (await timer.WaitForNextTickAsync(ct));
        }
        catch (OperationCanceledException) { }
    }
}
