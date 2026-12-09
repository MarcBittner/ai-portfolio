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
}

public sealed class Rig
{
    public required IOrderStore Store { get; init; }
    public required IErpLedger Ledger { get; init; }
    public required ErpFaults Faults { get; init; }
    public required ManualTime Time { get; init; }
    public required OutboxProcessor Processor { get; init; }
    public SyncOptions Options { get; init; } = new();

    public static async Task<Rig> Memory() => await Build(new MemoryStore(), null);

    public static async Task<Rig?> SqlServer()
    {
        if (Sql.Conn is null) return null;
        await DbBootstrap.Apply(Sql.Conn);
        return await Build(new SqlStore(Sql.Conn), null);
    }

    static async Task<Rig> Build(IOrderStore store, SyncOptions? options)
    {
        options ??= new SyncOptions();
        var faults = new ErpFaults();
        var ledger = new FaultInjectingLedger((IErpLedger)store, faults);
        var time = new ManualTime(new DateTimeOffset(2026, 12, 9, 12, 0, 0, TimeSpan.Zero));
        await store.Reset();
        return new Rig { Store = store, Ledger = ledger, Faults = faults, Time = time, Options = options, Processor = new OutboxProcessor(store, ledger, time, options) };
    }

    public Task<PlaceResult> Place(string key, params (string Sku, int Qty)[] lines) =>
        Store.PlaceOrder(key, new PlaceOrderRequest("cust-1", lines.Select(l => new OrderLineIn(l.Sku, l.Qty)).ToList()), Time.GetUtcNow());
}
