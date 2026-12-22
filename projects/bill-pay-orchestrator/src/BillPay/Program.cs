using System.Text.Json;
using System.Text.Json.Serialization;
using Microsoft.AspNetCore.Http.Json;
using Microsoft.Extensions.Options;
using BillPay;

var builder = WebApplication.CreateBuilder(args);
var port = Environment.GetEnvironmentVariable("PORT") ?? "8080";
builder.WebHost.UseUrls($"http://0.0.0.0:{port}");
builder.WebHost.ConfigureKestrel(o => o.Limits.MaxRequestBodySize = 4096);
builder.Services.ConfigureHttpJsonOptions(o => o.SerializerOptions.Converters.Add(new JsonStringEnumConverter()));

var app = builder.Build();
var engine = new Engine();
var loadGate = new SemaphoreSlim(1);

app.UseDefaultFiles();
app.UseStaticFiles();

app.MapGet("/health", () => new { status = "ok" });

var json = app.Services.GetRequiredService<IOptions<JsonOptions>>().Value.SerializerOptions;

// Serialised inside the engine lock so a payment cannot change mid-write.
app.MapGet("/api/state", () => Results.Text(engine.Read(all => JsonSerializer.Serialize(new
{
    bills = engine.Bills,
    products = engine.Products,
    providers = engine.Providers.Select(p => new { p.Name, p.Markets, p.Rails, p.Fee, p.Health, p.CircuitOpen }),
    payments = all.OrderByDescending(p => p.Id),
    balances = engine.Ledger.Balances(),
    reconciliation = engine.Reconcile(),
}, json)), "application/json"));

app.MapPost("/api/pay", (PayRequest r) =>
{
    var bill = engine.Bills.FirstOrDefault(b => b.Id == r.BillId);
    if (bill is null || engine.Products.All(p => p.Id != r.Product))
        return Results.NotFound(new { error = "Unknown bill or product." });
    return Results.Ok(engine.Pay(bill, r.Product, r.Rail, r.Approved));
});

app.MapPost("/api/payments/{id}/check", (string id) =>
    engine.CheckStatus(id) is { } p ? Results.Ok(p) : Results.NotFound());

app.MapPost("/api/providers/{name}/{health}", (string name, Health health) =>
{
    if (!Enum.IsDefined(health) || engine.Providers.All(p => p.Name != name)) return Results.NotFound();
    engine.SetHealth(name, health);
    return Results.Ok();
});

app.MapPost("/api/products", (NewProduct r) =>
{
    string[] markets = ["NZ", "AU", "US", "GB"];
    var name = r.Name?.Trim() ?? "";
    if (name.Length is < 3 or > 30 || r.Markets is not { Length: > 0 } || r.Markets.Except(markets).Any()
        || r.ReviewAt is < 1 or > 100 || r.BlockAt < r.ReviewAt || r.BlockAt > 100)
        return Results.BadRequest(new { error = "Name 3 to 30 characters, at least one market, review score from 1 and no higher than the block score (100 max)." });
    return engine.AddProduct(name, r.Markets, r.ReviewAt, r.BlockAt) is { } product
        ? Results.Ok(product)
        : Results.BadRequest(new { error = "Six products at most. Press Reset to start over." });
});

app.MapPost("/api/load", async () =>
{
    if (!await loadGate.WaitAsync(0)) return Results.StatusCode(429);
    try { return Results.Ok(await Task.Run(() => LoadRun.Run(5000))); }
    finally { loadGate.Release(); }
});

app.MapPost("/api/reset", () =>
{
    engine = new Engine();
    return Results.Ok();
});

app.Run();

public sealed record PayRequest(string BillId, string Product, string Rail, bool Approved);
public sealed record NewProduct(string? Name, string[]? Markets, int ReviewAt, int BlockAt);
public partial class Program;
