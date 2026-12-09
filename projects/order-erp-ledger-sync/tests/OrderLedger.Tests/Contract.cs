using OrderLedger.Api;
using Xunit;

namespace OrderLedger.Tests;

public abstract class StoreContract
{
    protected abstract Task<Rig?> Create(int orderCap = MemoryStore.DefaultOrderCap);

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

        var report = await rig.Reconcile();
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
        Assert.Single(await rig.Orders());
        Assert.Equal(5, (await rig.Products()).Single(p => p.Sku == "HEADLAMP-350").Stock);
    }

    [Fact]
    public async Task Reusing_a_key_with_a_different_request_is_rejected_and_takes_no_stock()
    {
        if (await Create() is not { } rig) return;
        await rig.Place("reuse", ("HEADLAMP-350", 1));
        var e = await Assert.ThrowsAsync<OrderRejectedException>(() => rig.Place("reuse", ("HEADLAMP-350", 2)));
        Assert.Equal("idempotency_key_reuse", e.Code);
        Assert.Equal(1, (await rig.Orders()).Count);
        Assert.Equal(7, (await rig.Products()).Single(p => p.Sku == "HEADLAMP-350").Stock);
    }

    [Fact]
    public async Task A_late_failure_report_cannot_reopen_a_posted_order()
    {
        if (await Create() is not { } rig) return;
        var o = await rig.Place("late", ("MERINO-TEE-L", 1));
        await rig.Processor.RunOnce();
        await rig.Store.MarkFailed(o.Order.Id, 0, "stale", rig.Time.GetUtcNow(), rig.Options.MaxAttempts, rig.Time.GetUtcNow());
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
        Assert.Equal(0, (await rig.Products()).Single(p => p.Sku == "HEADLAMP-350").Stock);
    }

    [Fact]
    public async Task Concurrent_requests_with_one_key_create_one_order()
    {
        if (await Create() is not { } rig) return;
        var results = await Task.WhenAll(Enumerable.Range(0, 10).Select(_ => rig.Place("same", ("MERINO-TEE-L", 1))));
        Assert.Single(results.Select(r => r.Order.Id).Distinct());
        Assert.Equal(1, results.Count(r => !r.Duplicate));
        Assert.Equal(59, (await rig.Products()).Single(p => p.Sku == "MERINO-TEE-L").Stock);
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
        Assert.Empty(await rig.Orders());
        Assert.Equal(40, (await rig.Products()).Single(p => p.Sku == "TRAIL-BOOT-42").Stock);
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
        Assert.Contains((await rig.Reconcile()).Findings, f => f.Kind == "Stuck");

        rig.Faults.SetOutage(false);
        Assert.Equal(1, await rig.Store.Requeue(o.Order.Id, rig.Time.GetUtcNow()));
        Assert.Equal(1, await rig.Processor.RunOnce());
        Assert.Empty((await rig.Reconcile()).Findings);
    }

    [Fact]
    public async Task Reconciliation_finds_missing_and_mismatched_journals_and_repair_fixes_them()
    {
        if (await Create() is not { } rig) return;
        var a = await rig.Place("r1", ("TRAIL-BOOT-42", 1));
        var b = await rig.Place("r2", ("SHELL-JKT-M", 1));
        await rig.Processor.RunOnce();

        await rig.Sandbox.Remove(a.Order.ExternalRef);
        await rig.Sandbox.Tamper(b.Order.ExternalRef, 500);
        var report = await rig.Reconcile();
        Assert.Contains(report.Findings, f => f.Kind == "MissingInErp" && f.OrderId == a.Order.Id);
        Assert.Contains(report.Findings, f => f.Kind == "AmountMismatch" && f.OrderId == b.Order.Id);

        await rig.Sandbox.Remove(b.Order.ExternalRef);
        await rig.Store.Requeue(a.Order.Id, rig.Time.GetUtcNow());
        await rig.Store.Requeue(b.Order.Id, rig.Time.GetUtcNow());
        await rig.Processor.RunOnce();
        var fixedReport = await rig.Reconcile();
        Assert.Empty(fixedReport.Findings);
        Assert.Equal(2, fixedReport.Matched);
    }

    [Fact]
    public async Task Repair_posts_an_adjusting_entry_and_leaves_the_posted_journal_in_place()
    {
        if (await Create() is not { } rig) return;
        var o = await rig.Place("adj", ("TRAIL-BOOT-42", 1));
        await rig.Processor.RunOnce();
        await rig.Sandbox.Tamper(o.Order.ExternalRef, 500);
        var wrong = Assert.Single(await rig.Ledger.Entries());

        Assert.Equal(new RepairResult(0, 1), await rig.Repair.Run());

        var entries = await rig.Ledger.Entries();
        Assert.Equal(2, entries.Count);
        Assert.Equal(wrong.Lines, entries[0].Lines);
        Assert.Equal(EntryTypes.Adjustment, entries[1].EntryType);
        Assert.Equal(new[] { new JournalLine("1200", 0, 500), new JournalLine("4000", 500, 0) }, entries[1].Lines);
        var report = await rig.Reconcile();
        Assert.Empty(report.Findings);
        Assert.Equal(o.Order.TotalCents, report.ErpReceivableCents);
        Assert.Equal(new RepairResult(0, 0), await rig.Repair.Run());
        Assert.Null(await rig.Ledger.PostAdjustment(o.Order.ExternalRef, o.Order.SubtotalCents, o.Order.TaxCents, rig.Time.GetUtcNow()));
    }

    [Fact]
    public async Task Repair_requeues_a_journal_the_erp_lost()
    {
        if (await Create() is not { } rig) return;
        var o = await rig.Place("lost", ("TRAIL-BOOT-42", 1));
        await rig.Processor.RunOnce();
        await rig.Sandbox.Remove(o.Order.ExternalRef);

        Assert.Equal(new RepairResult(1, 0), await rig.Repair.Run());
        await rig.Processor.RunOnce();
        Assert.Empty((await rig.Reconcile()).Findings);
    }

    [Fact]
    public async Task Idempotency_keys_are_compared_exactly()
    {
        if (await Create() is not { } rig) return;
        var lower = await rig.Place("case-key", ("MERINO-TEE-L", 1));
        var upper = await rig.Place("CASE-KEY", ("MERINO-TEE-L", 1));
        Assert.False(upper.Duplicate);
        Assert.NotEqual(lower.Order.Id, upper.Order.Id);
    }

    [Fact]
    public async Task Order_lines_keep_the_catalog_spelling_of_a_sku()
    {
        if (await Create() is not { } rig) return;
        var o = await rig.Place("sku-case", ("merino-tee-l", 1));
        Assert.Equal("MERINO-TEE-L", Assert.Single(o.Order.Lines).Sku);
    }

    [Fact]
    public async Task Ids_start_at_one_after_a_reset()
    {
        if (await Create() is not { } rig) return;
        await rig.Place("a", ("MERINO-TEE-L", 1));
        await rig.Store.Reset();
        await rig.Store.Reset();
        Assert.Equal(1, (await rig.Place("a", ("MERINO-TEE-L", 1))).Order.Id);
    }

    [Fact]
    public async Task The_order_cap_refuses_new_orders_but_still_answers_a_replay()
    {
        if (await Create(orderCap: 1) is not { } rig) return;
        await rig.Place("first", ("MERINO-TEE-L", 1));
        var e = await Assert.ThrowsAsync<OrderRejectedException>(() => rig.Place("second", ("MERINO-TEE-L", 1)));
        Assert.Equal(OrderRejectedException.DemoCap, e.Code);
        Assert.True((await rig.Place("first", ("MERINO-TEE-L", 1))).Duplicate);
    }

    [Fact]
    public async Task An_unexpected_ledger_error_counts_as_an_attempt_and_dead_letters_without_leaking_details()
    {
        if (await Create() is not { } rig) return;
        var o = await rig.Place("poison", ("WATER-BTL-1L", 1));
        var broken = rig.ProcessorWith(new BrokenLedger());
        for (var i = 0; i < rig.Options.MaxAttempts; i++)
        {
            await broken.RunOnce();
            rig.Time.Advance(TimeSpan.FromSeconds(60));
        }
        var dead = (await rig.Store.Order(o.Order.Id))!;
        Assert.Equal("DeadLetter", dead.SyncStatus);
        Assert.DoesNotContain("secret", dead.LastError);
    }

    [Fact]
    public async Task A_repeated_failure_report_counts_once()
    {
        if (await Create() is not { } rig) return;
        var o = await rig.Place("twice", ("WATER-BTL-1L", 1));
        var now = rig.Time.GetUtcNow();
        await rig.Store.ClaimDue(10, now, 30);
        await rig.Store.MarkFailed(o.Order.Id, 0, "x", now, 5, now);
        await rig.Store.MarkFailed(o.Order.Id, 0, "x", now, 5, now);
        Assert.Equal(1, (await rig.Store.Order(o.Order.Id))!.Attempts);
    }

    [Fact]
    public async Task A_claim_reports_when_the_next_row_falls_due()
    {
        if (await Create() is not { } rig) return;
        var now = rig.Time.GetUtcNow();
        Assert.Null((await rig.Store.ClaimDue(10, now, 30)).NextDueAt);
        await rig.Place("n1", ("WATER-BTL-1L", 1));
        await rig.Place("n2", ("WATER-BTL-1L", 1));

        var first = await rig.Store.ClaimDue(1, now, 30);
        Assert.Single(first.Items);
        Assert.Equal(now, first.NextDueAt);
        var second = await rig.Store.ClaimDue(1, now, 30);
        Assert.Equal(now.AddSeconds(30), second.NextDueAt);
    }
}

sealed class BrokenLedger : IErpLedger
{
    public Task<PostResult> PostJournal(string externalRef, long subtotalCents, long taxCents, DateTimeOffset now, CancellationToken ct = default) =>
        throw new InvalidOperationException("secret connection detail");
    public Task<PostResult?> PostAdjustment(string externalRef, long subtotalCents, long taxCents, DateTimeOffset now, CancellationToken ct = default) =>
        throw new NotSupportedException();
    public Task<IReadOnlyList<JournalEntry>> Entries(CancellationToken ct = default) => throw new NotSupportedException();
}

public class MemoryStoreContract : StoreContract
{
    protected override async Task<Rig?> Create(int orderCap) => await Rig.Memory(orderCap);
}

[Collection("sql")]
public class SqlServerStoreContract : StoreContract
{
    protected override Task<Rig?> Create(int orderCap) => Rig.SqlServer(orderCap);
}

[CollectionDefinition("sql", DisableParallelization = true)]
public class SqlCollection;
