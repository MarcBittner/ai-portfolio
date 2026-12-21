using SiteDesk;

var builder = WebApplication.CreateBuilder(args);
var app = builder.Build();

app.MapGet("/health", () => Results.Ok(new { status = "ok" }));

app.MapGet("/api/orders", () => new
{
    siteNow = Seed.SiteNow,
    assets = Seed.Assets,
    orders = Seed.Orders.Select(o => new
    {
        o.Id, o.AssetId, o.Zone, o.Trade, o.Priority, o.Summary, o.DueLocal, o.DependsOn,
        status = o.Status.ToString(),
        legacyOverdue = Overdue.Legacy(o, Seed.SiteNow),
        fixedOverdue = Overdue.Fixed(o, Seed.SiteNow),
    }),
    patch = Overdue.Patch,
});

app.MapPost("/api/agent", (AgentRequest req) =>
{
    if (string.IsNullOrWhiteSpace(req.Request) || req.Request.Length > 300)
        return Results.BadRequest(new { error = "request must be 1-300 characters" });
    return Results.Ok(new Agent(Seed.Orders, Seed.Assets, Seed.SiteNow).Run(req.Request));
});

app.UseDefaultFiles();
app.UseStaticFiles();
app.Run();

public sealed record AgentRequest(string Request);
public partial class Program;
