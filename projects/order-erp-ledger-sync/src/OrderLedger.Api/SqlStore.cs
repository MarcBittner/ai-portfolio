using System.Data;
using System.Reflection;
using System.Text.Json;
using Microsoft.Data.SqlClient;

namespace OrderLedger.Api;

public static class DbBootstrap
{
    public static async Task Apply(string connectionString)
    {
        var deadline = DateTime.UtcNow.AddSeconds(90);
        while (true)
        {
            try
            {
                await using var probe = new SqlConnection(connectionString);
                await probe.OpenAsync();
                break;
            }
            catch (SqlException) when (DateTime.UtcNow < deadline)
            {
                await Task.Delay(2000);
            }
        }

        var asm = Assembly.GetExecutingAssembly();
        foreach (var name in asm.GetManifestResourceNames().Where(n => n.EndsWith(".sql", StringComparison.Ordinal)).OrderBy(n => n, StringComparer.Ordinal))
        {
            using var reader = new StreamReader(asm.GetManifestResourceStream(name)!);
            var script = await reader.ReadToEndAsync();
            await using var conn = new SqlConnection(connectionString);
            await conn.OpenAsync();
            foreach (var batch in System.Text.RegularExpressions.Regex.Split(script, @"^\s*GO\s*$", System.Text.RegularExpressions.RegexOptions.Multiline | System.Text.RegularExpressions.RegexOptions.IgnoreCase))
            {
                if (string.IsNullOrWhiteSpace(batch)) continue;
                await using var cmd = new SqlCommand(batch, conn);
                await cmd.ExecuteNonQueryAsync();
            }
        }

        await using var c = new SqlConnection(connectionString);
        await c.OpenAsync();
        await using var count = new SqlCommand("SELECT COUNT(*) FROM dbo.Products", c);
        if ((int)(await count.ExecuteScalarAsync())! == 0) await SqlStore.SeedCatalog(c);
    }
}

public sealed class SqlStore(string connectionString) : IOrderStore, IErpLedger
{
    const int DeadlockVictim = 1205;
    static readonly JsonSerializerOptions Json = new(JsonSerializerDefaults.Web);

    public string ConnectionString { get; } = connectionString;
    public string Kind => "sqlserver";

    async Task<SqlConnection> Open()
    {
        var c = new SqlConnection(ConnectionString);
        await c.OpenAsync();
        return c;
    }

    static SqlCommand Proc(SqlConnection c, string name, params (string, object?)[] args)
    {
        var cmd = new SqlCommand(name, c) { CommandType = CommandType.StoredProcedure };
        foreach (var (n, v) in args) cmd.Parameters.AddWithValue(n, v ?? DBNull.Value);
        return cmd;
    }

    public static async Task SeedCatalog(SqlConnection c)
    {
        var json = JsonSerializer.Serialize(Catalog.Seed, Json);
        await using var cmd = Proc(c, "dbo.usp_SeedProducts", ("@Json", json));
        await cmd.ExecuteNonQueryAsync();
    }

    public async Task<IReadOnlyList<Product>> Products()
    {
        await using var c = await Open();
        await using var cmd = new SqlCommand("SELECT Sku, Name, PriceCents, Stock FROM dbo.Products ORDER BY Sku COLLATE Latin1_General_BIN2", c);
        await using var r = await cmd.ExecuteReaderAsync();
        var list = new List<Product>();
        while (await r.ReadAsync()) list.Add(new Product(r.GetString(0), r.GetString(1), r.GetInt64(2), r.GetInt32(3)));
        return list;
    }

    public async Task<PlaceResult> PlaceOrder(string idempotencyKey, PlaceOrderRequest request, DateTimeOffset now)
    {
        var lines = JsonSerializer.Serialize(request.Lines.Select(l => new { sku = l.Sku, qty = l.Qty }), Json);
        long id;
        bool duplicate;
        try
        {
            for (var attempt = 1; ; attempt++)
            {
                try
                {
                    await using var c = await Open();
                    await using var cmd = Proc(c, "dbo.usp_PlaceOrder", ("@IdempotencyKey", idempotencyKey), ("@CustomerRef", request.CustomerRef), ("@Now", now), ("@LinesJson", lines));
                    await using var r = await cmd.ExecuteReaderAsync();
                    await r.ReadAsync();
                    id = r.GetInt64(0);
                    duplicate = r.GetBoolean(1);
                    break;
                }
                catch (SqlException e) when (e.Number == DeadlockVictim && attempt < 3) { }
            }
        }
        catch (SqlException e) when (e.Number is >= 50001 and <= 50004)
        {
            var parts = e.Message.Split('|', 2);
            throw new OrderRejectedException(parts[0], parts.Length > 1 ? parts[1] : e.Message);
        }
        return new PlaceResult((await Order(id))!, duplicate);
    }

    async Task<List<OrderView>> LoadOrders(string where, string top, Action<SqlCommand> bind)
    {
        await using var c = await Open();
        await using var cmd = new SqlCommand($@"
SELECT {top} o.Id, o.CustomerRef, o.SubtotalCents, o.TaxCents, o.CreatedAt, b.Status, b.Attempts, b.LastError, b.ErpDocId
FROM dbo.Orders o JOIN dbo.Outbox b ON b.OrderId = o.Id {where} ORDER BY o.Id DESC", c);
        bind(cmd);
        var heads = new List<(long Id, string Cust, long Sub, long Tax, DateTimeOffset At, string St, int Att, string? Err, string? Doc)>();
        await using (var r = await cmd.ExecuteReaderAsync())
            while (await r.ReadAsync())
                heads.Add((r.GetInt64(0), r.GetString(1), r.GetInt64(2), r.GetInt64(3), r.GetDateTimeOffset(4), r.GetString(5), r.GetInt32(6),
                    r.IsDBNull(7) ? null : r.GetString(7), r.IsDBNull(8) ? null : r.GetString(8)));
        if (heads.Count == 0) return [];

        var min = heads.Min(h => h.Id);
        var max = heads.Max(h => h.Id);
        var lines = new Dictionary<long, List<OrderLineView>>();
        await using (var lc = new SqlCommand("SELECT OrderId, Sku, Qty, UnitPriceCents FROM dbo.OrderLines WHERE OrderId BETWEEN @a AND @b ORDER BY OrderId, LineSeq", c))
        {
            lc.Parameters.AddWithValue("@a", min);
            lc.Parameters.AddWithValue("@b", max);
            await using var r = await lc.ExecuteReaderAsync();
            while (await r.ReadAsync())
            {
                var oid = r.GetInt64(0);
                if (!lines.TryGetValue(oid, out var l)) lines[oid] = l = [];
                l.Add(new OrderLineView(r.GetString(1), r.GetInt32(2), r.GetInt64(3)));
            }
        }
        return heads.Select(h => new OrderView(h.Id, OrderMath.ExternalRef(h.Id), h.Cust, h.Sub, h.Tax, h.Sub + h.Tax, h.At, h.St, h.Att, h.Err, h.Doc,
            lines.GetValueOrDefault(h.Id) ?? [])).ToList();
    }

    public async Task<IReadOnlyList<OrderView>> Orders(int top) =>
        await LoadOrders("", $"TOP ({Math.Clamp(top, 1, 1000)})", _ => { });

    public async Task<int> OrderCount()
    {
        await using var c = await Open();
        await using var cmd = new SqlCommand("SELECT COUNT(*) FROM dbo.Orders", c);
        return (int)(await cmd.ExecuteScalarAsync())!;
    }

    public async Task<OrderView?> Order(long id) =>
        (await LoadOrders("WHERE o.Id = @id", "", c => c.Parameters.AddWithValue("@id", id))).FirstOrDefault();

    public async Task<IReadOnlyList<OutboxItem>> ClaimDue(int batch, DateTimeOffset now, int lockSeconds)
    {
        await using var c = await Open();
        await using var cmd = Proc(c, "dbo.usp_ClaimDue", ("@Batch", batch), ("@Now", now), ("@LockSeconds", lockSeconds));
        await using var r = await cmd.ExecuteReaderAsync();
        var items = new List<OutboxItem>();
        while (await r.ReadAsync())
        {
            var id = r.GetInt64(0);
            var sub = r.GetInt64(2);
            var tax = r.GetInt64(3);
            items.Add(new OutboxItem(id, OrderMath.ExternalRef(id), r.GetString(1), sub, tax, sub + tax, r.GetInt32(4)));
        }
        return items;
    }

    public async Task MarkPosted(long orderId, string erpDocId, DateTimeOffset now)
    {
        await using var c = await Open();
        await using var cmd = Proc(c, "dbo.usp_MarkPosted", ("@OrderId", orderId), ("@ErpDocId", erpDocId), ("@Now", now));
        await cmd.ExecuteNonQueryAsync();
    }

    public async Task MarkFailed(long orderId, string error, DateTimeOffset nextAttemptAt, int maxAttempts, DateTimeOffset now)
    {
        await using var c = await Open();
        await using var cmd = Proc(c, "dbo.usp_MarkFailed", ("@OrderId", orderId), ("@Error", error), ("@NextAttemptAt", nextAttemptAt), ("@MaxAttempts", maxAttempts), ("@Now", now));
        await cmd.ExecuteNonQueryAsync();
    }

    public async Task<int> Requeue(long? orderId, DateTimeOffset now)
    {
        await using var c = await Open();
        await using var cmd = Proc(c, "dbo.usp_Requeue", ("@OrderId", orderId), ("@Now", now));
        return (int)(await cmd.ExecuteScalarAsync())!;
    }

    public async Task<OutboxSummary> Summary()
    {
        await using var c = await Open();
        await using var cmd = new SqlCommand("SELECT Status, COUNT(*) FROM dbo.Outbox GROUP BY Status", c);
        await using var r = await cmd.ExecuteReaderAsync();
        var d = new Dictionary<string, int>();
        while (await r.ReadAsync()) d[r.GetString(0)] = r.GetInt32(1);
        return new OutboxSummary(d.GetValueOrDefault("Pending"), d.GetValueOrDefault("InFlight"), d.GetValueOrDefault("Posted"), d.GetValueOrDefault("DeadLetter"));
    }

    public async Task<ReconciliationReport> Reconcile(DateTimeOffset now, int staleSeconds)
    {
        var rows = new List<(long OrderId, long TotalCents, string SyncStatus, DateTimeOffset CreatedAt)>();
        await using (var c = await Open())
        await using (var cmd = new SqlCommand("SELECT o.Id, o.SubtotalCents + o.TaxCents, b.Status, o.CreatedAt FROM dbo.Orders o JOIN dbo.Outbox b ON b.OrderId = o.Id", c))
        await using (var r = await cmd.ExecuteReaderAsync())
            while (await r.ReadAsync()) rows.Add((r.GetInt64(0), r.GetInt64(1), r.GetString(2), r.GetDateTimeOffset(3)));
        return Reconciler.Compute(rows, (await Entries()).ToList(), now, staleSeconds);
    }

    public async Task Reset()
    {
        await using var c = await Open();
        await using var cmd = Proc(c, "dbo.usp_Reset", ("@CatalogJson", JsonSerializer.Serialize(Catalog.Seed, Json)));
        await cmd.ExecuteNonQueryAsync();
    }

    public async Task<PostResult> PostJournal(string externalRef, long subtotalCents, long taxCents, DateTimeOffset now)
    {
        await using var c = await Open();
        await using var cmd = Proc(c, "dbo.usp_PostJournal", ("@ExternalRef", externalRef), ("@SubtotalCents", subtotalCents), ("@TaxCents", taxCents), ("@Now", now));
        await using var r = await cmd.ExecuteReaderAsync();
        await r.ReadAsync();
        return new PostResult(r.GetString(0), r.GetBoolean(1));
    }

    public async Task<IReadOnlyList<JournalEntry>> Entries()
    {
        await using var c = await Open();
        await using var cmd = new SqlCommand(@"
SELECT j.DocId, j.ExternalRef, j.PostedAt, l.Account, l.DebitCents, l.CreditCents
FROM dbo.ErpJournal j JOIN dbo.ErpJournalLines l ON l.DocId = j.DocId
ORDER BY j.DocId, l.LineSeq", c);
        await using var r = await cmd.ExecuteReaderAsync();
        var map = new Dictionary<string, JournalEntry>();
        while (await r.ReadAsync())
        {
            var doc = r.GetString(0);
            if (!map.TryGetValue(doc, out var e)) map[doc] = e = new JournalEntry(doc, r.GetString(1), r.GetDateTimeOffset(2), []);
            e.Lines.Add(new JournalLine(r.GetString(3), r.GetInt64(4), r.GetInt64(5)));
        }
        return map.Values.ToList();
    }

    public async Task Remove(string externalRef)
    {
        await using var c = await Open();
        await using var cmd = new SqlCommand(@"
SET XACT_ABORT ON; BEGIN TRAN;
DECLARE @d varchar(20) = (SELECT DocId FROM dbo.ErpJournal WHERE ExternalRef = @x);
DELETE FROM dbo.ErpJournalLines WHERE DocId = @d;
DELETE FROM dbo.ErpJournal WHERE DocId = @d;
COMMIT;", c);
        cmd.Parameters.Add("@x", SqlDbType.VarChar, 40).Value = externalRef;
        await cmd.ExecuteNonQueryAsync();
    }

    public async Task Tamper(string externalRef, long deltaCents)
    {
        await using var c = await Open();
        await using var cmd = new SqlCommand(@"
UPDATE l SET DebitCents = CASE WHEN l.Account = '1200' THEN l.DebitCents + @d ELSE l.DebitCents END,
             CreditCents = CASE WHEN l.Account = '4000' THEN l.CreditCents + @d ELSE l.CreditCents END
FROM dbo.ErpJournalLines l JOIN dbo.ErpJournal j ON j.DocId = l.DocId WHERE j.ExternalRef = @x", c);
        cmd.Parameters.Add("@x", SqlDbType.VarChar, 40).Value = externalRef;
        cmd.Parameters.Add("@d", SqlDbType.BigInt).Value = deltaCents;
        await cmd.ExecuteNonQueryAsync();
    }
}
