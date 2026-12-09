using Microsoft.Extensions.Logging.Abstractions;

namespace OrderLedger.Api;

public record SyncOptions(
    int Batch = 10,
    int LockSeconds = 30,
    int MaxAttempts = 5,
    double BackoffBaseSeconds = 2,
    double BackoffCapSeconds = 30,
    int StaleSeconds = 20,
    double IdlePollSeconds = 60);

/// <summary>Wakes the worker when there may be new work, so it does not have to poll the database for it.</summary>
public sealed class OutboxSignal : IDisposable
{
    readonly SemaphoreSlim pending = new(0, 1);

    public void Wake()
    {
        try { pending.Release(); }
        catch (SemaphoreFullException) { }
    }

    public Task WaitAsync(TimeSpan timeout, CancellationToken ct) => pending.WaitAsync(timeout, ct);

    public void Dispose() => pending.Dispose();
}

public record SyncRun(int Claimed, int Posted, DateTimeOffset? NextDueAt);

public sealed class OutboxProcessor(
    IOrderStore store,
    IErpLedger ledger,
    TimeProvider time,
    SyncOptions options,
    ILogger<OutboxProcessor>? logger = null) : IDisposable
{
    readonly SemaphoreSlim one = new(1, 1);
    readonly ILogger log = logger ?? (ILogger)NullLogger.Instance;

    public static TimeSpan Backoff(SyncOptions o, int attemptsSoFar) =>
        TimeSpan.FromSeconds(Math.Min(o.BackoffCapSeconds, o.BackoffBaseSeconds * Math.Pow(2, attemptsSoFar)));

    public async Task<int> RunOnce(CancellationToken ct = default) => (await Run(ct)).Posted;

    public async Task<SyncRun> Run(CancellationToken ct = default)
    {
        await one.WaitAsync(ct);
        try
        {
            var claim = await store.ClaimDue(options.Batch, time.GetUtcNow(), options.LockSeconds, ct);
            var posted = 0;
            var nextDue = claim.NextDueAt;
            foreach (var item in claim.Items)
            {
                try
                {
                    var r = await ledger.PostJournal(item.ExternalRef, item.SubtotalCents, item.TaxCents, time.GetUtcNow(), ct);
                    await store.MarkPosted(item.OrderId, r.DocId, time.GetUtcNow(), ct);
                    posted++;
                    log.LogInformation("Posted order {OrderId} as {DocId} (already in ledger: {Duplicate})", item.OrderId, r.DocId, r.Duplicate);
                }
                catch (Exception e) when (e is not OperationCanceledException)
                {
                    var retryAt = time.GetUtcNow() + Backoff(options, item.Attempts);
                    var attempt = item.Attempts + 1;
                    var dead = attempt >= options.MaxAttempts;
                    log.Log(dead ? LogLevel.Error : LogLevel.Warning, e, "Posting order {OrderId} failed on attempt {Attempt}; dead-lettered: {DeadLettered}", item.OrderId, attempt, dead);
                    // LastError is shown to API callers, so only the ERP's own messages are passed through.
                    var reason = e is ErpUnavailableException ? e.Message : "Posting failed with an internal error";
                    await store.MarkFailed(item.OrderId, item.Attempts, reason, retryAt, options.MaxAttempts, time.GetUtcNow(), ct);
                    if (!dead && (nextDue is null || retryAt < nextDue)) nextDue = retryAt;
                }
            }
            return new SyncRun(claim.Items.Count, posted, nextDue);
        }
        finally
        {
            one.Release();
        }
    }

    /// <summary>Runs <paramref name="action"/> while no posting is in progress.</summary>
    public async Task Exclusive(Func<Task> action, CancellationToken ct = default)
    {
        await one.WaitAsync(ct);
        try { await action(); }
        finally { one.Release(); }
    }

    public void Dispose() => one.Dispose();
}

public sealed class SyncWorker(
    OutboxProcessor processor,
    OutboxSignal signal,
    DashboardCache cache,
    TimeProvider time,
    SyncOptions options,
    ILogger<SyncWorker> log) : BackgroundService
{
    static readonly TimeSpan MinDelay = TimeSpan.FromMilliseconds(250);

    protected override async Task ExecuteAsync(CancellationToken ct)
    {
        var errorDelay = TimeSpan.FromSeconds(1);
        while (!ct.IsCancellationRequested)
        {
            TimeSpan delay;
            try
            {
                var run = await processor.Run(ct);
                if (run.Claimed > 0) cache.Invalidate();
                errorDelay = TimeSpan.FromSeconds(1);
                if (run.Claimed == options.Batch) continue;
                delay = DelayUntil(run.NextDueAt, time.GetUtcNow(), TimeSpan.FromSeconds(options.IdlePollSeconds));
            }
            catch (OperationCanceledException) when (ct.IsCancellationRequested)
            {
                break;
            }
            catch (Exception e)
            {
                log.LogError(e, "Outbox run failed; retrying in {Delay}", errorDelay);
                delay = errorDelay;
                errorDelay = TimeSpan.FromSeconds(Math.Min(errorDelay.TotalSeconds * 2, options.IdlePollSeconds));
            }

            try { await signal.WaitAsync(delay, ct); }
            catch (OperationCanceledException) { break; }
        }
    }

    public static TimeSpan DelayUntil(DateTimeOffset? nextDue, DateTimeOffset now, TimeSpan idle)
    {
        if (nextDue is not { } due) return idle;
        var wait = due - now;
        return wait < MinDelay ? MinDelay : wait > idle ? idle : wait;
    }
}
