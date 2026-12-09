using System.Data;
using System.Text.Json;
using Microsoft.Data.SqlClient;

namespace OrderLedger.Api;

/// <summary>SQL Server store. All access is through stored procedures, so the app login needs EXECUTE only.</summary>
public sealed class SqlStore(string connectionString, int orderCap = MemoryStore.DefaultOrderCap) : IOrderStore, IErpLedger, IErpSandbox
{
    const int FirstBusinessError = 50001;
    const int LastBusinessError = 50004;
    const int DemoCapError = 50008;
    const int CommandTimeoutSeconds = 15;

    static readonly JsonSerializerOptions Json = new(JsonSerializerDefaults.Web);

    // Retries deadlock victims and dropped connections. Safe because every procedure is idempotent.
    static readonly SqlRetryLogicBaseProvider Retry = SqlConfigurableRetryFactory.CreateExponentialRetryProvider(new SqlRetryLogicOption
    {
        NumberOfTries = 4,
        DeltaTime = TimeSpan.FromMilliseconds(200),
        MaxTimeInterval = TimeSpan.FromSeconds(3),
    });

    public string Kind => "sqlserver";

    async Task<SqlConnection> Open(CancellationToken ct)
    {
        var c = new SqlConnection(connectionString) { RetryLogicProvider = Retry };
        try
        {
            await c.OpenAsync(ct);
            return c;
        }
        catch
        {
            await c.DisposeAsync();
            throw;
        }
    }

    static SqlCommand Proc(SqlConnection c, string name, params SqlParameter[] parameters)
    {
        var cmd = new SqlCommand(name, c) { CommandType = CommandType.StoredProcedure, CommandTimeout = CommandTimeoutSeconds, RetryLogicProvider = Retry };
        cmd.Parameters.AddRange(parameters);
        return cmd;
    }

    static SqlParameter BigInt(string name, long value) => new(name, SqlDbType.BigInt) { Value = value };
    static SqlParameter Int(string name, int value) => new(name, SqlDbType.Int) { Value = value };
    static SqlParameter Time(string name, DateTimeOffset value) => new(name, SqlDbType.DateTimeOffset) { Value = value, Scale = 3 };
    static SqlParameter NVarChar(string name, int size, string value) => new(name, SqlDbType.NVarChar, size) { Value = value };
    static SqlParameter VarChar(string name, int size, string value) => new(name, SqlDbType.VarChar, size) { Value = value };
    static SqlParameter ExternalRef(string value) => VarChar("@ExternalRef", 40, value);
    static string CatalogJson => JsonSerializer.Serialize(Catalog.Seed, Json);

    async Task Execute(string proc, CancellationToken ct, params SqlParameter[] parameters)
    {
        await using var c = await Open(ct);
        await using var cmd = Proc(c, proc, parameters);
        await cmd.ExecuteNonQueryAsync(ct);
    }

    internal static async Task SeedCatalogIfEmpty(SqlConnection c, CancellationToken ct)
    {
        await using var cmd = Proc(c, "dbo.usp_SeedProductsIfEmpty", NVarChar("@Json", -1, CatalogJson));
        await cmd.ExecuteNonQueryAsync(ct);
    }

    public async Task<PlaceResult> PlaceOrder(string idempotencyKey, PlaceOrderRequest request, DateTimeOffset now, CancellationToken ct = default)
    {
        var lines = JsonSerializer.Serialize(request.Lines, Json);
        try
        {
            await using var c = await Open(ct);
            await using var cmd = Proc(c, "dbo.usp_PlaceOrder",
                NVarChar("@IdempotencyKey", OrderRules.MaxKeyLength, idempotencyKey),
                NVarChar("@CustomerRef", OrderRules.MaxCustomerRefLength, request.CustomerRef),
                Time("@Now", now),
                NVarChar("@LinesJson", -1, lines),
                Int("@OrderCap", orderCap));
            await using var r = await cmd.ExecuteReaderAsync(ct);
            await r.ReadAsync(ct);
            var duplicate = r.GetBoolean(1);
            await r.NextResultAsync(ct);
            var heads = await ReadOrders(r, ct);
            return new PlaceResult(heads.Single(), duplicate);
        }
        catch (SqlException e) when (e.Number is >= FirstBusinessError and <= LastBusinessError or DemoCapError)
        {
            var parts = e.Message.Split('|', 2);
            throw new OrderRejectedException(parts[0], parts.Length > 1 ? parts[1] : parts[0]);
        }
    }

    /// <summary>Reads an order-header result set followed by its order-line result set.</summary>
    static async Task<List<OrderView>> ReadOrders(SqlDataReader r, CancellationToken ct)
    {
        var heads = new List<OrderView>();
        while (await r.ReadAsync(ct))
        {
            var id = r.GetInt64(0);
            var sub = r.GetInt64(2);
            var tax = r.GetInt64(3);
            heads.Add(new OrderView(id, OrderMath.ExternalRef(id), r.GetString(1), sub, tax, sub + tax, r.GetDateTimeOffset(4),
                r.GetString(5), r.GetInt32(6), r.IsDBNull(7) ? null : r.GetString(7), r.IsDBNull(8) ? null : r.GetString(8), []));
        }
        var byId = heads.ToDictionary(h => h.Id);
        await r.NextResultAsync(ct);
        while (await r.ReadAsync(ct))
            if (byId.TryGetValue(r.GetInt64(0), out var order))
                order.Lines.Add(new OrderLineView(r.GetString(1), r.GetInt32(2), r.GetInt64(3)));
        return heads;
    }

    static async Task<List<JournalEntry>> ReadJournals(SqlDataReader r, CancellationToken ct)
    {
        var journals = new List<JournalEntry>();
        while (await r.ReadAsync(ct))
        {
            var doc = r.GetString(0);
            if (journals.Count == 0 || journals[^1].DocId != doc)
                journals.Add(new JournalEntry(doc, r.GetString(1), r.GetDateTimeOffset(2), r.GetString(3), []));
            journals[^1].Lines.Add(new JournalLine(r.GetString(4), r.GetInt64(5), r.GetInt64(6)));
        }
        return journals;
    }

    public async Task<OrderView?> Order(long id, CancellationToken ct = default)
    {
        await using var c = await Open(ct);
        await using var cmd = Proc(c, "dbo.usp_GetOrder", BigInt("@OrderId", id));
        await using var r = await cmd.ExecuteReaderAsync(ct);
        return (await ReadOrders(r, ct)).SingleOrDefault();
    }

    public async Task<StoreSnapshot> Snapshot(int recentOrders, CancellationToken ct = default)
    {
        await using var c = await Open(ct);
        await using var cmd = Proc(c, "dbo.usp_Snapshot", Int("@RecentOrders", recentOrders));
        await using var r = await cmd.ExecuteReaderAsync(ct);

        var products = new List<Product>();
        while (await r.ReadAsync(ct)) products.Add(new Product(r.GetString(0), r.GetString(1), r.GetInt64(2), r.GetInt32(3)));

        await r.NextResultAsync(ct);
        var states = new List<OrderState>();
        while (await r.ReadAsync(ct)) states.Add(new OrderState(r.GetInt64(0), r.GetInt64(1), r.GetString(2), r.GetDateTimeOffset(3)));

        await r.NextResultAsync(ct);
        var recent = await ReadOrders(r, ct);

        await r.NextResultAsync(ct);
        return new StoreSnapshot(products, recent, states, await ReadJournals(r, ct));
    }

    public async Task<Claim> ClaimDue(int batch, DateTimeOffset now, int lockSeconds, CancellationToken ct = default)
    {
        await using var c = await Open(ct);
        await using var cmd = Proc(c, "dbo.usp_ClaimDue", Int("@Batch", batch), Time("@Now", now), Int("@LockSeconds", lockSeconds));
        await using var r = await cmd.ExecuteReaderAsync(ct);
        var items = new List<OutboxItem>();
        while (await r.ReadAsync(ct))
        {
            var id = r.GetInt64(0);
            items.Add(new OutboxItem(id, OrderMath.ExternalRef(id), r.GetInt64(1), r.GetInt64(2), r.GetInt32(3)));
        }
        await r.NextResultAsync(ct);
        await r.ReadAsync(ct);
        return new Claim(items, r.IsDBNull(0) ? null : r.GetDateTimeOffset(0));
    }

    public Task MarkPosted(long orderId, string erpDocId, DateTimeOffset now, CancellationToken ct = default) =>
        Execute("dbo.usp_MarkPosted", ct, BigInt("@OrderId", orderId), VarChar("@ErpDocId", 20, erpDocId), Time("@Now", now));

    public Task MarkFailed(long orderId, int attemptsSoFar, string error, DateTimeOffset nextAttemptAt, int maxAttempts, DateTimeOffset now, CancellationToken ct = default) =>
        Execute("dbo.usp_MarkFailed", ct, BigInt("@OrderId", orderId), Int("@AttemptsSoFar", attemptsSoFar), NVarChar("@Error", -1, error),
            Time("@NextAttemptAt", nextAttemptAt), Int("@MaxAttempts", maxAttempts), Time("@Now", now));

    public async Task<int> Requeue(long orderId, DateTimeOffset now, CancellationToken ct = default)
    {
        await using var c = await Open(ct);
        await using var cmd = Proc(c, "dbo.usp_Requeue", BigInt("@OrderId", orderId), Time("@Now", now));
        return (int)(await cmd.ExecuteScalarAsync(ct))!;
    }

    public Task Reset(CancellationToken ct = default) => Execute("dbo.usp_Reset", ct, NVarChar("@CatalogJson", -1, CatalogJson));

    public async Task<PostResult> PostJournal(string externalRef, long subtotalCents, long taxCents, DateTimeOffset now, CancellationToken ct = default)
    {
        await using var c = await Open(ct);
        await using var cmd = Proc(c, "dbo.usp_PostJournal", ExternalRef(externalRef), BigInt("@SubtotalCents", subtotalCents), BigInt("@TaxCents", taxCents), Time("@Now", now));
        await using var r = await cmd.ExecuteReaderAsync(ct);
        await r.ReadAsync(ct);
        return new PostResult(r.GetString(0), r.GetBoolean(1));
    }

    public async Task<PostResult?> PostAdjustment(string externalRef, long subtotalCents, long taxCents, DateTimeOffset now, CancellationToken ct = default)
    {
        await using var c = await Open(ct);
        await using var cmd = Proc(c, "dbo.usp_PostAdjustment", ExternalRef(externalRef), BigInt("@SubtotalCents", subtotalCents), BigInt("@TaxCents", taxCents), Time("@Now", now));
        return await cmd.ExecuteScalarAsync(ct) is string doc ? new PostResult(doc, false) : null;
    }

    public async Task<IReadOnlyList<JournalEntry>> Entries(CancellationToken ct = default)
    {
        await using var c = await Open(ct);
        await using var cmd = Proc(c, "dbo.usp_Journals");
        await using var r = await cmd.ExecuteReaderAsync(ct);
        return await ReadJournals(r, ct);
    }

    public Task Remove(string externalRef, CancellationToken ct = default) => Execute("dbo.usp_DemoRemoveJournals", ct, ExternalRef(externalRef));

    public Task Tamper(string externalRef, long deltaCents, CancellationToken ct = default) =>
        Execute("dbo.usp_DemoTamperJournal", ct, ExternalRef(externalRef), BigInt("@DeltaCents", deltaCents));
}
