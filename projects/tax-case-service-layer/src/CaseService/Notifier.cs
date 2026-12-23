namespace CaseService;

// Delivers queued notifications. The row is written in the same transaction as the change that caused it.
public sealed class Notifier(Store store, IConfiguration config, ILogger<Notifier> log) : BackgroundService
{
    public const int MaxAttempts = 4;
    private readonly int _backoffMs = config.GetValue("BackoffMs", 200);

    protected override async Task ExecuteAsync(CancellationToken stop)
    {
        while (!stop.IsCancellationRequested)
        {
            try { DeliverDue(); }
            catch (Exception e) { log.LogError(e, "Notification delivery pass failed"); }
            await Task.Delay(Math.Max(20, _backoffMs / 2), stop);
        }
    }

    private void DeliverDue()
    {
        using var db = store.Open();
        // The demo is shared and public: start over before it grows without bound.
        if ((long)Store.Query(db, null, "SELECT COUNT(*) AS n FROM audit")[0]["n"]! > 2000) store.Seed();
        var now = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds();
        foreach (var row in Store.Query(db, null, "SELECT * FROM outbox WHERE status='pending' AND next_at<=$0", now))
        {
            var id = (long)row["id"]!;
            var attempts = (long)row["attempts"]! + 1;
            if ((long)row["failures_left"]! == 0)
                Store.Exec(db, null, "UPDATE outbox SET status='delivered', attempts=$1, last_error=NULL WHERE id=$0", id, attempts);
            else
                Store.Exec(db, null, "UPDATE outbox SET status=$1, attempts=$2, failures_left=failures_left-1, next_at=$3, last_error='provider returned 503' WHERE id=$0",
                    id, attempts >= MaxAttempts ? "dead" : "pending", attempts, now + _backoffMs * 5 * (1L << (int)(attempts - 1)));
        }
    }
}
