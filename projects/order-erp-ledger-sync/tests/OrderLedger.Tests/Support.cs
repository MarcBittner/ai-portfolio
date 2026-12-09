using Microsoft.Data.SqlClient;
using Microsoft.Extensions.Logging.Abstractions;
using OrderLedger.Api;

namespace OrderLedger.Tests;

public sealed class ManualTime(DateTimeOffset start) : TimeProvider
{
    DateTimeOffset now = start;
    public override DateTimeOffset GetUtcNow() => now;
    public void Advance(TimeSpan by) => now += by;
}

public static class Sql
{
    public static string? Conn => Environment.GetEnvironmentVariable("ORDERLEDGER_SQL");

    // One probe shared by all tests: an unreachable server fails the run in seconds, not 90 seconds per test.
    static readonly Lazy<Task> Reachable = new(Probe);

    public static Task EnsureReachable() => Reachable.Value;

    static async Task Probe()
    {
        var connectionString = new SqlConnectionStringBuilder(Conn) { ConnectTimeout = 3 }.ConnectionString;
        var deadline = DateTime.UtcNow.AddSeconds(30);
        while (true)
        {
            try
            {
                await using var c = new SqlConnection(connectionString);
                await c.OpenAsync();
                return;
            }
            catch (SqlException e)
            {
                if (DateTime.UtcNow >= deadline) throw new InvalidOperationException("SQL Server at ORDERLEDGER_SQL is not reachable", e);
                await Task.Delay(1000);
            }
        }
    }
}

public sealed class Rig
{
    public required IOrderStore Store { get; init; }
    public required IErpLedger Ledger { get; init; }
    public required IErpSandbox Sandbox { get; init; }
    public required ErpFaults Faults { get; init; }
    public required ManualTime Time { get; init; }
    public required OutboxProcessor Processor { get; init; }
    public SyncOptions Options { get; } = new();

    public LedgerRepair Repair => new(Store, Ledger, Time, Options, NullLogger<LedgerRepair>.Instance);

    public static Task<Rig> Memory(int orderCap = MemoryStore.DefaultOrderCap) => Build(new MemoryStore(orderCap));

    public static async Task<Rig?> SqlServer(int orderCap = MemoryStore.DefaultOrderCap)
    {
        if (Sql.Conn is null) return null;
        await Sql.EnsureReachable();
        await DbBootstrap.Apply(Sql.Conn);
        return await Build(new SqlStore(Sql.Conn, orderCap));
    }

    static async Task<Rig> Build<T>(T store) where T : IOrderStore, IErpLedger, IErpSandbox
    {
        var faults = new ErpFaults();
        var ledger = new FaultInjectingLedger(store, faults);
        var time = new ManualTime(new DateTimeOffset(2026, 12, 9, 12, 0, 0, TimeSpan.Zero));
        await store.Reset();
        return new Rig { Store = store, Ledger = ledger, Sandbox = store, Faults = faults, Time = time, Processor = new OutboxProcessor(store, ledger, time, new SyncOptions()) };
    }

    public OutboxProcessor ProcessorWith(IErpLedger ledger) => new(Store, ledger, Time, Options);

    public Task<PlaceResult> Place(string key, params (string Sku, int Qty)[] lines) =>
        Store.PlaceOrder(key, new PlaceOrderRequest("cust-1", lines.Select(l => new OrderLineIn(l.Sku, l.Qty)).ToList()), Time.GetUtcNow());

    public async Task<IReadOnlyList<OrderView>> Orders() => (await Store.Snapshot(50)).RecentOrders;

    public async Task<IReadOnlyList<Product>> Products() => (await Store.Snapshot(0)).Products;

    public async Task<ReconciliationReport> Reconcile()
    {
        var s = await Store.Snapshot(0);
        return Reconciler.Compute(s.OrderStates, s.Journals, Time.GetUtcNow(), 20);
    }
}
