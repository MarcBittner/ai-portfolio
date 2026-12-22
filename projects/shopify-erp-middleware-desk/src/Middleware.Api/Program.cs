using Middleware.Api;

var builder = WebApplication.CreateBuilder(args);
builder.WebHost.ConfigureKestrel(o => o.Limits.MaxRequestBodySize = 64 * 1024);
builder.Services.AddSingleton(new Desk(Environment.GetEnvironmentVariable("SHOPIFY_WEBHOOK_SECRET")));
var app = builder.Build();
app.UseDefaultFiles();
app.UseStaticFiles();

app.MapGet("/health", () => Results.Ok(new { status = "ok" }));

static object State(Desk d) => new
{
    orders = d.Pipeline.Orders.AsEnumerable().Reverse().Select(r => new
    {
        id = r.Order.Id,
        name = r.Order.Name,
        customer = r.Order.Customer,
        lines = string.Join(", ", r.Order.Line_Items.Select(l => $"{l.Quantity} x {l.Sku}")),
        status = r.Status,
        salesOrder = r.SalesOrder,
        cause = r.Cause,
        fix = r.Fix,
        missingSku = r.MissingSku,
        history = r.History.ToList(),
    }).ToList(),
    events = d.Pipeline.Events.AsEnumerable().Reverse().Take(6).ToList(),
    erpSalesOrders = d.Erp.SalesOrders.Count,
    stock = d.Stock.ToList(),
    calls = d.Shopify.Log.AsEnumerable().Reverse().Take(30).ToList(),
};

static async Task<IResult> Locked(Desk d, Func<Task<IResult?>> work)
{
    await d.Gate.WaitAsync();
    try { return await work() ?? Results.Ok(State(d)); }
    finally { d.Gate.Release(); }
}

app.MapGet("/api/state", (Desk d) => Locked(d, () => Task.FromResult<IResult?>(null)));

app.MapPost("/webhooks/orders/create", async (HttpRequest request, Desk d) =>
{
    using var buffer = new MemoryStream();
    await request.Body.CopyToAsync(buffer);
    return await Locked(d, () =>
    {
        var result = d.Pipeline.Orders.Count >= 40 ? (Intake?)null : d.Pipeline.Receive(buffer.ToArray(),
            request.Headers["X-Shopify-Hmac-Sha256"].FirstOrDefault(), request.Headers["X-Shopify-Webhook-Id"].FirstOrDefault());
        return Task.FromResult<IResult?>(result switch
        {
            null => Results.StatusCode(429),
            Intake.BadSignature => Results.Unauthorized(),
            Intake.BadPayload => Results.BadRequest(),
            _ => Results.Ok(new { result = result.ToString() }),
        });
    });
});

app.MapPost("/api/send/{scenario}", (string scenario, Desk d) => Locked(d, () =>
    Task.FromResult(d.Send(scenario) ? null : Results.BadRequest(new { detail = "cannot send that; press Reset sample data" }))));

app.MapPost("/api/orders/{id:long}/replay", (long id, Desk d) => Locked(d, () =>
{
    var record = d.Pipeline.Orders.FirstOrDefault(o => o.Order.Id == id);
    if (record is null) return Task.FromResult<IResult?>(Results.NotFound());
    d.Pipeline.Post(record);
    return Task.FromResult<IResult?>(null);
}));

app.MapPost("/api/map/{sku}", (string sku, Desk d) => Locked(d, () =>
{
    if (!d.Erp.Stock.ContainsKey(sku)) return Task.FromResult<IResult?>(Results.NotFound());
    d.Erp.Items.TryAdd(sku, $"900-{d.Erp.Items.Count:0000}");
    return Task.FromResult<IResult?>(null);
}));

app.MapPost("/api/stock/compare", (Desk d) => Locked(d, async () => { await d.CompareStockAsync(); return null; }));
app.MapPost("/api/stock/push", (Desk d) => Locked(d, async () => { await d.PushStockAsync(); return null; }));
app.MapPost("/api/reset", (Desk d) => Locked(d, () => { d.Reset(); return Task.FromResult<IResult?>(null); }));

app.Run();

public partial class Program;
