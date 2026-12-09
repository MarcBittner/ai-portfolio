using System.Threading.RateLimiting;
using Microsoft.AspNetCore.HttpOverrides;
using OrderLedger.Api;

var builder = WebApplication.CreateBuilder(args);

var kind = builder.Configuration["Store:Kind"] ?? "memory";
builder.Services.AddSingleton(TimeProvider.System);
builder.Services.AddSingleton(new SyncOptions(
    BackoffBaseSeconds: builder.Configuration.GetValue("Sync:BackoffBaseSeconds", 2.0),
    StaleSeconds: builder.Configuration.GetValue("Sync:StaleSeconds", 20)));
builder.Services.AddSingleton<ErpFaults>();

if (kind == "sqlserver")
{
    var conn = builder.Configuration.GetConnectionString("Sql") ?? throw new InvalidOperationException("ConnectionStrings:Sql is required for Store:Kind=sqlserver");
    builder.Services.AddSingleton(new SqlStore(conn));
    builder.Services.AddSingleton<IOrderStore>(sp => sp.GetRequiredService<SqlStore>());
    builder.Services.AddSingleton<IErpLedger>(sp => new FaultInjectingLedger(sp.GetRequiredService<SqlStore>(), sp.GetRequiredService<ErpFaults>()));
}
else
{
    builder.Services.AddSingleton<MemoryStore>();
    builder.Services.AddSingleton<IOrderStore>(sp => sp.GetRequiredService<MemoryStore>());
    builder.Services.AddSingleton<IErpLedger>(sp => new FaultInjectingLedger(sp.GetRequiredService<MemoryStore>(), sp.GetRequiredService<ErpFaults>()));
}

var webhookSecret = builder.Configuration["Shopify:WebhookSecret"];
builder.Services.AddSingleton(new ShopifyOptions { WebhookSecret = webhookSecret ?? new ShopifyOptions().WebhookSecret });
builder.Services.AddProblemDetails();
builder.Services.AddRateLimiter(o =>
{
    o.RejectionStatusCode = StatusCodes.Status429TooManyRequests;
    var perMinute = builder.Configuration.GetValue("RateLimit:PerMinute", 120);
    o.GlobalLimiter = PartitionedRateLimiter.Create<HttpContext, string>(ctx =>
        ctx.Request.Method == HttpMethods.Post
            ? RateLimitPartition.GetFixedWindowLimiter(ctx.Connection.RemoteIpAddress?.ToString() ?? "unknown",
                _ => new FixedWindowRateLimiterOptions { PermitLimit = perMinute, Window = TimeSpan.FromMinutes(1), QueueLimit = 0 })
            : RateLimitPartition.GetNoLimiter("read"));
});
builder.Services.AddSingleton<ShopifyIntake>();
builder.Services.AddSingleton<SampleWebhooks>();
builder.Services.AddSingleton(GlAccountMap.Default());
builder.Services.AddSingleton<OutboxProcessor>();
builder.Services.AddHostedService<SyncWorker>();

var app = builder.Build();

if (webhookSecret is null)
    app.Logger.LogWarning("Shopify:WebhookSecret is not set; using the public demo secret. Set it before exposing real webhooks.");

if (app.Configuration.GetValue("Proxy:Trusted", false))
{
    var fwd = new ForwardedHeadersOptions { ForwardedHeaders = ForwardedHeaders.XForwardedFor | ForwardedHeaders.XForwardedProto };
    fwd.KnownNetworks.Clear();
    fwd.KnownProxies.Clear();
    app.UseForwardedHeaders(fwd);
}

app.UseExceptionHandler();
app.Use(async (ctx, next) =>
{
    var h = ctx.Response.Headers;
    h["X-Content-Type-Options"] = "nosniff";
    h["X-Frame-Options"] = "DENY";
    h["Referrer-Policy"] = "no-referrer";
    h["Content-Security-Policy"] = "default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'";
    if (ctx.Request.Path.StartsWithSegments("/api")) h["Cache-Control"] = "no-store";
    await next();
});
app.UseRateLimiter();

if (kind == "sqlserver") await DbBootstrap.Apply(app.Services.GetRequiredService<SqlStore>().ConnectionString);

var store = app.Services.GetRequiredService<IOrderStore>();
var ledger = app.Services.GetRequiredService<IErpLedger>();
var faults = app.Services.GetRequiredService<ErpFaults>();
var processor = app.Services.GetRequiredService<OutboxProcessor>();
var time = app.Services.GetRequiredService<TimeProvider>();
var options = app.Services.GetRequiredService<SyncOptions>();
const int OrderCap = ShopifyIntake.OrderCap;

app.UseDefaultFiles();
app.UseStaticFiles();

app.MapGet("/health", () => Results.Ok(new { status = "ok", store = store.Kind }));

app.MapGet("/api/status", async () =>
{
    var f = faults.State;
    return Results.Ok(new
    {
        store = store.Kind,
        outbox = await store.Summary(),
        erp = new { outage = f.Outage, failNext = f.FailNext, loseReplyNext = f.LoseReplyNext },
        taxBasisPoints = OrderMath.TaxBasisPoints,
    });
});

app.MapGet("/api/products", async () => Results.Ok(await store.Products()));

app.MapGet("/api/orders", async () => Results.Ok(await store.Orders(50)));

app.MapGet("/api/orders/{id:long}", async (long id) => await store.Order(id) is { } o ? Results.Ok(o) : Results.NotFound());

app.MapPost("/api/orders", async (HttpRequest http, PlaceOrderRequest body) =>
{
    var key = http.Headers["Idempotency-Key"].ToString();
    if (string.IsNullOrWhiteSpace(key) || key.Length > 64)
        return Results.Problem("Idempotency-Key header (1-64 chars) is required", statusCode: 400);
    if (string.IsNullOrWhiteSpace(body.CustomerRef) || body.CustomerRef.Length > 40 || body.Lines is not { Count: >= 1 and <= 20 }
        || body.Lines.Any(l => l is null || string.IsNullOrWhiteSpace(l.Sku) || l.Sku.Length > 40))
        return Results.Problem("customerRef and 1-20 lines, each with a sku, are required", statusCode: 400);
    if (await store.OrderCount() >= OrderCap)
        return Results.Problem("Demo cap reached: press Reset demo data", statusCode: 429);
    try
    {
        var r = await store.PlaceOrder(key, body, time.GetUtcNow());
        return Results.Json(new { order = r.Order, duplicate = r.Duplicate }, statusCode: r.Duplicate ? 200 : 201);
    }
    catch (OrderRejectedException e)
    {
        return Results.Json(new { code = e.Code, message = e.Message }, statusCode: 409);
    }
});

app.MapPost("/api/webhooks/shopify/orders-create", async (HttpRequest http, ShopifyIntake intake) =>
{
    if (http.ContentLength > ShopifyIntake.MaxBodyBytes)
        return Results.Json(new { code = "too_large", message = "Body exceeds the webhook size limit" }, statusCode: 413);
    using var ms = new MemoryStream();
    var buffer = new byte[8192];
    int read;
    while ((read = await http.Body.ReadAsync(buffer)) > 0)
    {
        if (ms.Length + read > ShopifyIntake.MaxBodyBytes)
            return Results.Json(new { code = "too_large", message = "Body exceeds the webhook size limit" }, statusCode: 413);
        ms.Write(buffer, 0, read);
    }
    var o = await intake.Handle(ms.ToArray(), http.Headers[ShopifyIntake.SignatureHeader].ToString());
    return Results.Json(o.Body, statusCode: o.Status);
});

app.MapPost("/api/webhooks/shopify/sample", async (string? mode, SampleWebhooks samples) =>
    Results.Ok(await samples.Send(mode is "replay" or "bad-signature" ? mode : "new")));

async Task<F0911Batch> JdeBatch() => JdeF0911.Build(
    (await ledger.Entries()).Select(e => (e.DocId, e.ExternalRef, e.PostedAt.UtcDateTime, (IReadOnlyList<JournalLine>)e.Lines)),
    app.Services.GetRequiredService<GlAccountMap>(),
    "B" + time.GetUtcNow().ToString("yyMMdd"));

app.MapGet("/api/jde/f0911", async () => Results.Ok(await JdeBatch()));
app.MapGet("/api/jde/f0911.csv", async () => Results.Text(JdeF0911.ToCsv(await JdeBatch()), "text/csv"));

app.MapGet("/api/ledger", async () => Results.Ok(await ledger.Entries()));

app.MapGet("/api/reconciliation", async () => Results.Ok(await store.Reconcile(time.GetUtcNow(), options.StaleSeconds)));

app.MapPost("/api/reconciliation/repair", async () =>
{
    var report = await store.Reconcile(time.GetUtcNow(), options.StaleSeconds);
    var repaired = 0;
    foreach (var f in report.Findings.Where(f => f.Kind is "MissingInErp" or "AmountMismatch" or "Stuck" && f.OrderId is not null))
    {
        if (f.Kind == "AmountMismatch") await ledger.Remove(f.ExternalRef);
        repaired += await store.Requeue(f.OrderId!.Value, time.GetUtcNow());
    }
    return Results.Ok(new { requeued = repaired });
});

app.MapPost("/api/sync/run", async () => Results.Ok(new { posted = await processor.RunOnce() }));

app.MapPost("/api/erp/outage", (ErpOutageRequest r) => { faults.SetOutage(r.On); return Results.Ok(faults.State); });
app.MapPost("/api/erp/fail-next", (CountRequest r) => { faults.FailNext(Math.Clamp(r.Count, 0, 20)); return Results.Ok(faults.State); });
app.MapPost("/api/erp/lose-reply", (CountRequest r) => { faults.LoseReplyNext(Math.Clamp(r.Count, 0, 20)); return Results.Ok(faults.State); });

app.MapPost("/api/erp/drift", async (DriftRequest r) =>
{
    var entries = await ledger.Entries();
    var target = entries.OrderBy(e => e.DocId, StringComparer.Ordinal).LastOrDefault();
    if (target is null) return Results.Json(new { message = "No journals in the ERP yet" }, statusCode: 409);
    if (r.Kind == "delete") await ledger.Remove(target.ExternalRef);
    else await ledger.Tamper(target.ExternalRef, 500);
    return Results.Ok(new { externalRef = target.ExternalRef, kind = r.Kind });
});

app.MapPost("/api/demo/reset", async () =>
{
    faults.SetOutage(false);
    faults.FailNext(0);
    faults.LoseReplyNext(0);
    await store.Reset();
    return Results.Ok();
});

app.MapFallbackToFile("index.html");

app.Run();

public record ErpOutageRequest(bool On);
public record CountRequest(int Count);
public record DriftRequest(string Kind);

public partial class Program;
