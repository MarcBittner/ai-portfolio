using System.Net;
using System.Net.Http.Json;
using System.Text;
using System.Text.Json;
using Microsoft.AspNetCore.Hosting;
using Microsoft.AspNetCore.Mvc.Testing;
using Microsoft.Extensions.DependencyInjection;
using OrderLedger.Api;
using Xunit;

namespace OrderLedger.Tests;

public class ApiHardeningTests(WebApplicationFactory<Program> factory) : IClassFixture<WebApplicationFactory<Program>>
{
    static HttpRequestMessage Order(string key, string sku = "WATER-BTL-1L", int qty = 1)
    {
        var req = new HttpRequestMessage(HttpMethod.Post, "/api/orders")
        {
            Content = JsonContent.Create(new { customerRef = "c", lines = new[] { new { sku, qty } } }),
        };
        req.Headers.Add("Idempotency-Key", key);
        return req;
    }

    static HttpRequestMessage Hook(string json)
    {
        var bytes = Encoding.UTF8.GetBytes(json);
        var req = new HttpRequestMessage(HttpMethod.Post, "/api/webhooks/shopify/orders-create") { Content = new ByteArrayContent(bytes) };
        req.Headers.Add("X-Shopify-Hmac-Sha256", WebhookSignature.Sign(ShopifyOptions.PublicDemoSecret, bytes));
        return req;
    }

    [Theory]
    [InlineData("shopify-123", "WATER-BTL-1L", 1)]
    [InlineData("SHOPIFY-123", "WATER-BTL-1L", 1)]
    [InlineData("big-qty", "WATER-BTL-1L", 2_000_000_000)]
    [InlineData("zero-qty", "WATER-BTL-1L", 0)]
    [InlineData("long-sku", "A-SKU-THAT-IS-MUCH-LONGER-THAN-THE-FORTY-CHARACTERS-ALLOWED", 1)]
    public async Task Reserved_keys_and_out_of_range_lines_are_400(string key, string sku, int qty) =>
        Assert.Equal(HttpStatusCode.BadRequest, (await factory.CreateClient().SendAsync(Order(key, sku, qty))).StatusCode);

    [Theory]
    [InlineData("""{"id":71,"line_items":[null]}""")]
    [InlineData("""{"id":72,"line_items":[{"sku":"A-SKU-THAT-IS-MUCH-LONGER-THAN-THE-FORTY-CHARACTERS-ALLOWED","quantity":1}]}""")]
    [InlineData("""{"id":73,"line_items":[{"sku":"WATER-BTL-1L","quantity":2000000000}]}""")]
    public async Task Hostile_webhook_lines_are_422_not_500(string json) =>
        Assert.Equal(HttpStatusCode.UnprocessableEntity, (await factory.CreateClient().SendAsync(Hook(json))).StatusCode);

    [Fact]
    public async Task Https_responses_carry_hsts_and_a_strict_content_security_policy()
    {
        var http = factory.CreateClient(new WebApplicationFactoryClientOptions { BaseAddress = new Uri("https://shop.example") });
        var r = await http.GetAsync("/api/status");
        Assert.Equal("max-age=31536000", r.Headers.GetValues("Strict-Transport-Security").Single());
        var csp = r.Headers.GetValues("Content-Security-Policy").Single();
        Assert.Contains("object-src 'none'", csp);
        Assert.DoesNotContain("unsafe-inline", csp);
        Assert.True(r.Headers.Contains("Permissions-Policy"));
    }

    [Fact]
    public async Task Unknown_drift_kind_is_400()
    {
        var r = await factory.CreateClient().PostAsJsonAsync("/api/erp/drift", new { kind = "drop-tables" });
        Assert.Equal(HttpStatusCode.BadRequest, r.StatusCode);
    }

    [Fact]
    public async Task Dashboard_shows_a_write_immediately()
    {
        var http = factory.CreateClient();
        await http.PostAsync("/api/demo/reset", null);
        var before = await http.GetFromJsonAsync<JsonElement>("/api/dashboard");
        Assert.Equal(0, before.GetProperty("orders").GetArrayLength());
        await http.SendAsync(Order("dash-1"));
        var after = await http.GetFromJsonAsync<JsonElement>("/api/dashboard");
        Assert.Equal(1, after.GetProperty("orders").GetArrayLength());
        Assert.True(after.GetProperty("status").GetProperty("demo").GetBoolean());
    }

    [Fact]
    public async Task F0911_json_uses_the_property_names_the_web_app_reads()
    {
        var http = factory.CreateClient();
        await http.PostAsync("/api/demo/reset", null);
        await http.SendAsync(Order("jde-names"));
        await http.PostAsync("/api/sync/run", null);
        var row = (await http.GetFromJsonAsync<JsonElement>("/api/jde/f0911")).GetProperty("rows")[0];
        var models = await File.ReadAllTextAsync(Path.Combine(RepoRoot(), "web", "src", "app", "models.ts"));
        var declared = System.Text.RegularExpressions.Regex.Match(models, @"interface F0911Row \{([^}]*)\}").Groups[1].Value;
        var names = System.Text.RegularExpressions.Regex.Matches(declared, @"(\w+):").Select(m => m.Groups[1].Value).ToList();
        Assert.NotEmpty(names);
        Assert.All(names, n => Assert.True(row.TryGetProperty(n, out _), n));
    }

    static string RepoRoot()
    {
        var dir = new DirectoryInfo(AppContext.BaseDirectory);
        while (dir is not null && !Directory.Exists(Path.Combine(dir.FullName, "web"))) dir = dir.Parent;
        return dir!.FullName;
    }

    [Fact]
    public async Task Reads_are_rate_limited_per_client()
    {
        using var limited = factory.WithWebHostBuilder(b => b.UseSetting("RateLimit:ReadsPerMinute", "2"));
        var http = limited.CreateClient();
        await http.GetAsync("/api/status");
        await http.GetAsync("/api/status");
        Assert.Equal(HttpStatusCode.TooManyRequests, (await http.GetAsync("/api/status")).StatusCode);
    }

    [Theory]
    [InlineData("/api/demo/reset")]
    [InlineData("/api/erp/drift")]
    [InlineData("/api/erp/outage")]
    [InlineData("/api/sync/run")]
    [InlineData("/api/reconciliation/repair")]
    [InlineData("/api/webhooks/shopify/sample")]
    public async Task Demo_controls_do_not_exist_when_the_demo_is_off(string path)
    {
        using var production = factory.WithWebHostBuilder(b => b.UseSetting("Demo:Enabled", "false"));
        var r = await production.CreateClient().PostAsJsonAsync(path, new { });
        Assert.Contains(r.StatusCode, new[] { HttpStatusCode.NotFound, HttpStatusCode.MethodNotAllowed });
    }

    [Fact]
    public async Task Without_a_configured_secret_a_production_app_refuses_the_public_demo_signature()
    {
        using var production = factory.WithWebHostBuilder(b => b.UseSetting("Demo:Enabled", "false"));
        var r = await production.CreateClient().SendAsync(Hook("""{"id":74,"line_items":[{"sku":"WATER-BTL-1L","quantity":1}]}"""));
        Assert.Equal(HttpStatusCode.ServiceUnavailable, r.StatusCode);
    }
}

public class DatabaseLoadTests
{
    sealed class CountingStore(MemoryStore inner) : IOrderStore
    {
        public int Claims;
        public int Snapshots;
        public string Kind => inner.Kind;
        public Task<PlaceResult> PlaceOrder(string k, PlaceOrderRequest r, DateTimeOffset now, CancellationToken ct = default) => inner.PlaceOrder(k, r, now, ct);
        public Task<OrderView?> Order(long id, CancellationToken ct = default) => inner.Order(id, ct);
        public Task<StoreSnapshot> Snapshot(int recent, CancellationToken ct = default) { Interlocked.Increment(ref Snapshots); return inner.Snapshot(recent, ct); }
        public Task<Claim> ClaimDue(int batch, DateTimeOffset now, int lockSeconds, CancellationToken ct = default) { Interlocked.Increment(ref Claims); return inner.ClaimDue(batch, now, lockSeconds, ct); }
        public Task MarkPosted(long id, string doc, DateTimeOffset now, CancellationToken ct = default) => inner.MarkPosted(id, doc, now, ct);
        public Task MarkFailed(long id, int attempts, string error, DateTimeOffset next, int max, DateTimeOffset now, CancellationToken ct = default) => inner.MarkFailed(id, attempts, error, next, max, now, ct);
        public Task<int> Requeue(long id, DateTimeOffset now, CancellationToken ct = default) => inner.Requeue(id, now, ct);
        public Task Reset(CancellationToken ct = default) => inner.Reset(ct);
    }

    static async Task Until(Func<bool> condition)
    {
        var deadline = DateTime.UtcNow.AddSeconds(5);
        while (!condition())
        {
            Assert.True(DateTime.UtcNow < deadline, "condition not reached in 5 s");
            await Task.Delay(10);
        }
    }

    [Fact]
    public async Task An_idle_worker_stops_querying_and_wakes_as_soon_as_an_order_arrives()
    {
        var memory = new MemoryStore();
        var store = new CountingStore(memory);
        using var signal = new OutboxSignal();
        using var cache = new DashboardCache(store, TimeProvider.System);
        var options = new SyncOptions();
        using var processor = new OutboxProcessor(store, memory, TimeProvider.System, options);
        using var worker = new SyncWorker(processor, signal, cache, TimeProvider.System, options, Microsoft.Extensions.Logging.Abstractions.NullLogger<SyncWorker>.Instance);
        await worker.StartAsync(default);
        await Until(() => store.Claims == 1);
        await Task.Delay(1500);
        Assert.Equal(1, store.Claims);

        await store.PlaceOrder("wake", new PlaceOrderRequest("c", [new OrderLineIn("WATER-BTL-1L", 1)]), DateTimeOffset.UtcNow);
        signal.Wake();
        await Until(() => memory.Order(1).Result!.SyncStatus == "Posted");
        await worker.StopAsync(default);
    }

    [Theory]
    [InlineData(null, 60)]
    [InlineData(4.0, 4)]
    [InlineData(-5.0, 0.25)]
    [InlineData(600.0, 60)]
    public void The_worker_sleeps_until_the_next_row_is_due_within_bounds(double? dueInSeconds, double expectedSeconds)
    {
        var now = new DateTimeOffset(2026, 12, 9, 12, 0, 0, TimeSpan.Zero);
        var delay = SyncWorker.DelayUntil(dueInSeconds is { } s ? now.AddSeconds(s) : null, now, TimeSpan.FromSeconds(60));
        Assert.Equal(TimeSpan.FromSeconds(expectedSeconds), delay);
    }

    [Fact]
    public async Task Many_readers_share_one_database_load_until_a_write_or_expiry()
    {
        var store = new CountingStore(new MemoryStore());
        var time = new ManualTime(new DateTimeOffset(2026, 12, 9, 12, 0, 0, TimeSpan.Zero));
        using var cache = new DashboardCache(store, time);
        await Task.WhenAll(Enumerable.Range(0, 50).Select(_ => cache.Get()));
        Assert.Equal(1, store.Snapshots);
        cache.Invalidate();
        await cache.Get();
        Assert.Equal(2, store.Snapshots);
        time.Advance(TimeSpan.FromSeconds(6));
        await cache.Get();
        Assert.Equal(3, store.Snapshots);
    }
}
