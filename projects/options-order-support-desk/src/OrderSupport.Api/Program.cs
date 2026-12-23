using System.Text.Json;
using System.Text.Json.Serialization;
using OrderSupport.Api;

var builder = WebApplication.CreateBuilder(args);
builder.Services.ConfigureHttpJsonOptions(o =>
{
    o.SerializerOptions.Converters.Add(new JsonStringEnumConverter());
    o.SerializerOptions.PropertyNamingPolicy = JsonNamingPolicy.CamelCase;
});
var app = builder.Build();
app.UseDefaultFiles();
app.UseStaticFiles();

app.MapGet("/health", () => new { status = "ok" });
app.MapGet("/api/session", (string? fixes) => View.Of(Engine.Run(SampleSession.Value, Fixes.Parse(fixes))));
app.MapPost("/api/orders", IResult (Ticket ticket, string? fixes) =>
{
    var sample = SampleSession.Value;
    if (sample.Series.All(s => s.Id != ticket.Series)) return Results.UnprocessableEntity(new { detail = "Unknown series." });
    if (ticket.Qty is < 1 or > 10_000) return Results.UnprocessableEntity(new { detail = "Quantity must be 1 to 10000." });
    if (ticket.Price is not (> 0 and < 10_000)) return Results.UnprocessableEntity(new { detail = "Enter a price above zero." });
    if (!Enum.IsDefined(ticket.Side)) return Results.UnprocessableEntity(new { detail = "Side must be Buy or Sell." });
    var request = new OrderRequest(SampleSession.Now, "O-TICKET", "trader: you", ticket.Series, ticket.Side, ticket.Qty, ticket.Price);
    var result = Engine.Run(sample with { Orders = [.. sample.Orders, request] }, Fixes.Parse(fixes));
    return Results.Ok(View.Of(result.Orders.Single(o => o.Request.Id == "O-TICKET")));
});

app.Run();

public record Ticket(string Series, Side Side, int Qty, double? Price);

public static class View
{
    public static object Of(Order o) => new
    {
        id = o.Request.Id,
        time = Clock.Format(o.Request.At),
        source = o.Request.Source,
        series = o.Request.SeriesId,
        side = o.Request.Side,
        qty = o.Request.Qty,
        price = o.Price,
        sent = o.Sent,
        filled = o.Filled,
        trace = o.Trace.Select(s => new { time = Clock.Format(s.At), s.Stage, s.Status, s.Detail }),
    };

    public static object Of(Result r) => new
    {
        orders = r.Orders.Select(Of),
        r.Positions,
        r.Alerts,
        r.Totals,
    };
}

public partial class Program;
