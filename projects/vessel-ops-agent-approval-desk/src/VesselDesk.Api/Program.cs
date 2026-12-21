using System.Text.Json;
using VesselDesk;

var builder = WebApplication.CreateBuilder(args);
var app = builder.Build();
var store = new Store();
var agent = new Agent(store);

app.MapGet("/health", () => Results.Ok(new { status = "ok" }));

app.MapGet("/api/state", () =>
{
    lock (store.Gate)
    {
        return new
        {
            today = Store.Today.ToString("yyyy-MM-dd"),
            users = Store.Users,
            tools = Tools.Defs,
            orders = store.Orders.Select(o => new { o.Id, o.Vessel, o.Equipment, o.Title, due = o.Due.ToString("yyyy-MM-dd"), status = o.Status.ToString() }),
            certs = store.Certs.Select(c => new { c.Id, c.Vessel, c.Name, expires = c.Expires.ToString("yyyy-MM-dd") }),
            approvals = store.Approvals,
            audit = store.Audit,
        };
    }
});

app.MapPost("/api/agent", (AgentRequest req) =>
{
    var user = Store.FindUser(req.User);
    if (user is null) return Results.BadRequest(new { error = "unknown user" });
    if (string.IsNullOrWhiteSpace(req.Message) || req.Message.Length > 300)
        return Results.BadRequest(new { error = "message must be 1-300 characters" });
    lock (store.Gate) return Results.Ok(agent.Run(user, req.Message, req.Offline));
});

app.MapPost("/api/approvals/{id}/{decision}", (string id, string decision, DecisionRequest req) =>
{
    var user = Store.FindUser(req.User);
    if (user is null || decision is not ("approve" or "reject")) return Results.BadRequest(new { error = "unknown user or decision" });
    lock (store.Gate)
    {
        var (outcome, message) = store.Decide(id, user, decision == "approve");
        return Results.Ok(new { outcome, message });
    }
});

app.MapPost("/api/reset", () =>
{
    lock (store.Gate)
    {
        store.Reset();
        return Results.Ok(new { status = "reset" });
    }
});

app.MapGet("/api/evals", () =>
{
    var results = Evals.Run();
    return new { passRate = Evals.PassRate(results), results };
});

app.MapGet("/api/release", (string? slip) => Release.Plan(slip, Evals.PassRate(Evals.Run())));

app.MapPost("/mcp", (HttpRequest http, JsonElement body) =>
{
    var user = Store.FindUser(http.Headers["X-Demo-User"].FirstOrDefault() ?? "ben");
    if (user is null) return Results.BadRequest(new { error = "unknown X-Demo-User" });
    lock (store.Gate) return Results.Ok(Mcp.Handle(store, user, body));
});

app.UseDefaultFiles();
app.UseStaticFiles();
app.Run();

public sealed record AgentRequest(string User, string Message, bool Offline = false);
public sealed record DecisionRequest(string User);
public partial class Program;
