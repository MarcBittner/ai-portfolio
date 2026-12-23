using System.Collections.Concurrent;
using System.Text.Json.Serialization;
using ResaleDesk.Api;

var builder = WebApplication.CreateBuilder(args);
builder.Services.ConfigureHttpJsonOptions(o => o.SerializerOptions.Converters.Add(new JsonStringEnumConverter()));
if (Environment.GetEnvironmentVariable("PORT") is { Length: > 0 } port)
    builder.WebHost.UseUrls($"http://0.0.0.0:{port}");

var app = builder.Build();
var visitors = new ConcurrentDictionary<string, Market>();

Market For(HttpContext ctx)
{
    var id = ctx.Request.Headers["X-Visitor"].ToString();
    if (id.Length is 0 or > 64) id = "shared";
    if (visitors.Count > 500) visitors.Clear();
    return visitors.GetOrAdd(id, _ => new Market(Seed.Inventory()));
}

object State(Market m, int hours) => new
{
    listings = m.Available(),
    rejected = m.Rejected,
    ticket = m.Mine,
    offers = m.Offers(hours),
    orders = m.Orders(),
    ledger = m.Ledger(),
    checks = m.Check()
};

app.UseDefaultFiles();
app.UseStaticFiles();
app.MapGet("/health", () => Results.Ok(new { status = "ok" }));
app.MapGet("/api/state", (HttpContext ctx, int? hours) => State(For(ctx), hours ?? 48));
app.MapPost("/api/checkout", (HttpContext ctx, BuyRequest req) =>
    req.IdempotencyKey is { Length: > 0 and <= 80 } ? Results.Ok(For(ctx).Buy(req)) : Results.BadRequest());
app.MapPost("/api/upgrade", (HttpContext ctx, UpgradeRequest req) =>
    req.IdempotencyKey is { Length: > 0 and <= 80 } ? Results.Ok(For(ctx).Upgrade(req)) : Results.BadRequest());
app.MapPost("/api/orders/{id}/reconcile", (HttpContext ctx, string id) =>
    For(ctx).Reconcile(id) is { } r ? Results.Ok(r) : Results.NotFound());
app.MapPost("/api/rush", (RushRequest req) => Rush.Run(req));
app.MapPost("/api/reset", (HttpContext ctx) =>
{
    var id = ctx.Request.Headers["X-Visitor"].ToString();
    visitors.TryRemove(id.Length is 0 or > 64 ? "shared" : id, out _);
    return Results.NoContent();
});
app.Run();

public partial class Program;
