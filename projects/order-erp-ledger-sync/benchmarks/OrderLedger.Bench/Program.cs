using System.Text;
using BenchmarkDotNet.Attributes;
using BenchmarkDotNet.Running;
using OrderLedger.Api;
using OrderLedger.Contracts;

BenchmarkSwitcher.FromAssembly(typeof(Bench).Assembly).Run(args);

[MemoryDiagnoser]
public class Bench
{
    readonly byte[] body = Encoding.UTF8.GetBytes("""{"id":1,"customer":{"id":2},"line_items":[{"sku":"WATER-BTL-1L","quantity":2,"price":"18.50"},{"sku":"TRAIL-BOOT-42","quantity":1,"price":"129.00"}]}""");
    string signature = "";
    readonly GlAccountMap map = GlAccountMap.Default();
    (string, string, DateTime, IReadOnlyList<JournalLine>)[] journals = [];

    [GlobalSetup]
    public void Setup()
    {
        signature = WebhookSignature.Sign("demo-shopify-webhook-secret", body);
        journals = Enumerable.Range(1, 1000)
            .Select(i => ("DOC-" + i, OrderMath.ExternalRef(i), DateTime.UtcNow, (IReadOnlyList<JournalLine>)OrderMath.Journal(1000 + i, OrderMath.Tax(1000 + i))))
            .ToArray();
    }

    [Benchmark] public long Tax() => OrderMath.Tax(123_456);

    [Benchmark] public bool VerifyWebhookSignature() => WebhookSignature.Verify("demo-shopify-webhook-secret", body, signature);

    [Benchmark] public F0911Batch BuildF0911Batch_1000_journals() => JdeF0911.Build(journals, map, "B261209");

    [Benchmark]
    public async Task<int> PlaceOrderAndPost_InMemory()
    {
        var store = new MemoryStore();
        var faults = new ErpFaults();
        var ledger = new FaultInjectingLedger(store, faults);
        using var proc = new OutboxProcessor(store, ledger, TimeProvider.System, new SyncOptions());
        for (var i = 0; i < 20; i++)
            await store.PlaceOrder("k" + i, new PlaceOrderRequest("c", [new OrderLineIn("WATER-BTL-1L", 1)]), DateTimeOffset.UtcNow);
        return await proc.RunOnce();
    }
}
