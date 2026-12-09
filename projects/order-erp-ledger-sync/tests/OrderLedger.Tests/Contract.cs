using OrderLedger.Api;
using Xunit;

namespace OrderLedger.Tests;

public abstract class StoreContract
{
    protected abstract Task<Rig?> Create();

    [Fact]
    public async Task Order_posts_one_balanced_journal_and_reconciles()
    {
        if (await Create() is not { } rig) return;
        var placed = await rig.Place("k1", ("TRAIL-BOOT-42", 2), ("WATER-BTL-1L", 1));
        Assert.False(placed.Duplicate);
        Assert.Equal(2 * 12900 + 1850, placed.Order.SubtotalCents);
        Assert.Equal(OrderMath.Tax(placed.Order.SubtotalCents), placed.Order.TaxCents);
        Assert.Equal("Pending", placed.Order.SyncStatus);

        Assert.Equal(1, await rig.Processor.RunOnce());
        var order = (await rig.Store.Order(placed.Order.Id))!;
        Assert.Equal("Posted", order.SyncStatus);
        Assert.StartsWith("JE-", order.ErpDocId);

        var entry = Assert.Single(await rig.Ledger.Entries());
        Assert.Equal(entry.Lines.Sum(l => l.DebitCents), entry.Lines.Sum(l => l.CreditCents));
        Assert.Equal(order.TotalCents, entry.Lines.Sum(l => l.DebitCents));

        var report = await rig.Store.Reconcile(rig.Time.GetUtcNow(), 20);
        Assert.Equal(1, report.Matched);
        Assert.Empty(report.Findings);
    }

    [Fact]
    public async Task Same_idempotency_key_returns_the_same_order_and_does_not_take_stock_twice()
    {
        if (await Create() is not { } rig) return;
        var a = await rig.Place("dup", ("HEADLAMP-350", 3));
        var b = await rig.Place("dup", ("HEADLAMP-350", 3));
        Assert.True(b.Duplicate);
        Assert.Equal(a.Order.Id, b.Order.Id);
        Assert.Single(await rig.Store.Orders(50));
        Assert.Equal(5, (await rig.Store.Products()).Single(p => p.Sku == "HEADLAMP-350").Stock);
    }

    [Fact]
    public async Task Reusing_a_key_with_a_different_request_is_rejected_and_takes_no_stock()
    {
        if (await Create() is not { } rig) return;
        await rig.Place("reuse", ("HEADLAMP-350", 1));
        var e = await Assert.ThrowsAsync<OrderRejectedException>(() => rig.Place("reuse", ("HEADLAMP-350", 2)));
        Assert.Equal("idempotency_key_reuse", e.Code);
        Assert.Equal(1, await rig.Store.OrderCount());
        Assert.Equal(7, (await rig.Store.Products()).Single(p => p.Sku == "HEADLAMP-350").Stock);
    }

    [Fact]
    public async Task A_late_failure_report_cannot_reopen_a_posted_order()
    {
        if (await Create() is not { } rig) return;
        var o = await rig.Place("late", ("MERINO-TEE-L", 1));
        await rig.Processor.RunOnce();
        await rig.Store.MarkFailed(o.Order.Id, "stale", rig.Time.GetUtcNow(), rig.Options.MaxAttempts, rig.Time.GetUtcNow());
        var after = (await rig.Store.Order(o.Order.Id))!;
        Assert.Equal("Posted", after.SyncStatus);
        Assert.Equal(0, after.Attempts);
    }

    [Fact]
    public async Task Negative_journal_amounts_are_refused()
    {
        if (await Create() is not { } rig) return;
        await Assert.ThrowsAnyAsync<Exception>(() => rig.Ledger.PostJournal("ORD-99", -100, 0, rig.Time.GetUtcNow()));
        Assert.Empty(await rig.Ledger.Entries());
    }

    [Fact]
    public async Task Concurrent_orders_never_oversell()
    {
        if (await Create() is not { } rig) return;
        var results = await Task.WhenAll(Enumerable.Range(0, 20).Select(async i =>
        {
            try { await rig.Place($"c{i}", ("HEADLAMP-350", 1)); return true; }
            catch (OrderRejectedException e) when (e.Code == "insufficient_stock") { return false; }
        }));
        Assert.Equal(8, results.Count(ok => ok));
        Assert.Equal(0, (await rig.Store.Products()).Single(p => p.Sku == "HEADLAMP-350").Stock);
    }

    [Fact]
    public async Task Concurrent_requests_with_one_key_create_one_order()
    {
        if (await Create() is not { } rig) return;
        var results = await Task.WhenAll(Enumerable.Range(0, 10).Select(_ => rig.Place("same", ("MERINO-TEE-L", 1))));
        Assert.Single(results.Select(r => r.Order.Id).Distinct());
        Assert.Equal(1, results.Count(r => !r.Duplicate));
        Assert.Equal(59, (await rig.Store.Products()).Single(p => p.Sku == "MERINO-TEE-L").Stock);
    }

    [Theory]
    [InlineData("NOPE", 1, "unknown_sku")]
    [InlineData("TRAIL-BOOT-42", 0, "invalid_lines")]
    [InlineData("TRAIL-BOOT-42", 41, "insufficient_stock")]
    public async Task Bad_orders_are_rejected_and_leave_stock_alone(string sku, int qty, string code)
    {
        if (await Create() is not { } rig) return;
        var e = await Assert.ThrowsAsync<OrderRejectedException>(() => rig.Place("bad", (sku, qty)));
        Assert.Equal(code, e.Code);
        Assert.Empty(await rig.Store.Orders(50));
        Assert.Equal(40, (await rig.Store.Products()).Single(p => p.Sku == "TRAIL-BOOT-42").Stock);
    }

    [Fact]
    public async Task Outage_retries_with_backoff_then_recovers_without_duplicates()
    {
        if (await Create() is not { } rig) return;
        var o = await rig.Place("o1", ("SHELL-JKT-M", 1));
        rig.Faults.SetOutage(true);

        Assert.Equal(0, await rig.Processor.RunOnce());
        var failed = (await rig.Store.Order(o.Order.Id))!;
        Assert.Equal("Pending", failed.SyncStatus);
        Assert.Equal(1, failed.Attempts);
        Assert.Contains("503", failed.LastError);

        Assert.Equal(0, await rig.Processor.RunOnce());
        Assert.Equal(1, (await rig.Store.Order(o.Order.Id))!.Attempts);

        rig.Faults.SetOutage(false);
        rig.Time.Advance(TimeSpan.FromSeconds(3));
        Assert.Equal(1, await rig.Processor.RunOnce());
        Assert.Equal("Posted", (await rig.Store.Order(o.Order.Id))!.SyncStatus);
        Assert.Single(await rig.Ledger.Entries());
    }

    [Fact]
    public async Task Lost_reply_is_retried_and_the_ledger_deduplicates_on_the_external_reference()
    {
        if (await Create() is not { } rig) return;
        var o = await rig.Place("o2", ("MERINO-TEE-L", 2));
        rig.Faults.LoseReplyNext(1);

        Assert.Equal(0, await rig.Processor.RunOnce());
        Assert.Single(await rig.Ledger.Entries());
        Assert.Equal("Pending", (await rig.Store.Order(o.Order.Id))!.SyncStatus);

        rig.Time.Advance(TimeSpan.FromSeconds(3));
        Assert.Equal(1, await rig.Processor.RunOnce());
        Assert.Single(await rig.Ledger.Entries());
        Assert.Equal("Posted", (await rig.Store.Order(o.Order.Id))!.SyncStatus);
    }

    [Fact]
    public async Task Repeated_failures_dead_letter_and_repair_requeues()
    {
        if (await Create() is not { } rig) return;
        var o = await rig.Place("o3", ("WATER-BTL-1L", 1));
        rig.Faults.SetOutage(true);
        for (var i = 0; i < rig.Options.MaxAttempts; i++)
        {
            await rig.Processor.RunOnce();
            rig.Time.Advance(TimeSpan.FromSeconds(60));
        }
        var dead = (await rig.Store.Order(o.Order.Id))!;
        Assert.Equal("DeadLetter", dead.SyncStatus);
        Assert.Equal(rig.Options.MaxAttempts, dead.Attempts);
        Assert.Contains((await rig.Store.Reconcile(rig.Time.GetUtcNow(), 20)).Findings, f => f.Kind == "Stuck");

        rig.Faults.SetOutage(false);
        Assert.Equal(1, await rig.Store.Requeue(o.Order.Id, rig.Time.GetUtcNow()));
        Assert.Equal(1, await rig.Processor.RunOnce());
        Assert.Empty((await rig.Store.Reconcile(rig.Time.GetUtcNow(), 20)).Findings);
    }

    [Fact]
    public async Task Reconciliation_finds_missing_and_mismatched_journals_and_repair_fixes_them()
    {
        if (await Create() is not { } rig) return;
        var a = await rig.Place("r1", ("TRAIL-BOOT-42", 1));
        var b = await rig.Place("r2", ("SHELL-JKT-M", 1));
        await rig.Processor.RunOnce();

        await rig.Ledger.Remove(a.Order.ExternalRef);
        await rig.Ledger.Tamper(b.Order.ExternalRef, 500);
        var report = await rig.Store.Reconcile(rig.Time.GetUtcNow(), 20);
        Assert.Contains(report.Findings, f => f.Kind == "MissingInErp" && f.OrderId == a.Order.Id);
        Assert.Contains(report.Findings, f => f.Kind == "AmountMismatch" && f.OrderId == b.Order.Id);

        await rig.Ledger.Remove(b.Order.ExternalRef);
        await rig.Store.Requeue(a.Order.Id, rig.Time.GetUtcNow());
        await rig.Store.Requeue(b.Order.Id, rig.Time.GetUtcNow());
        await rig.Processor.RunOnce();
        var fixedReport = await rig.Store.Reconcile(rig.Time.GetUtcNow(), 20);
        Assert.Empty(fixedReport.Findings);
        Assert.Equal(2, fixedReport.Matched);
    }
}

public class MemoryStoreContract : StoreContract
{
    protected override async Task<Rig?> Create() => await Rig.Memory();
}

[Collection("sql")]
public class SqlServerStoreContract : StoreContract
{
    protected override Task<Rig?> Create() => Rig.SqlServer();
}

[CollectionDefinition("sql", DisableParallelization = true)]
public class SqlCollection;
