using Packager;

var builder = WebApplication.CreateBuilder(args);
builder.Services.AddSingleton<Desk>();
builder.Services.AddSingleton(new HttpClient { Timeout = TimeSpan.FromSeconds(20) });
builder.Logging.SetMinimumLevel(LogLevel.Warning);
var app = builder.Build();
var port = Environment.GetEnvironmentVariable("PORT");
if (!string.IsNullOrEmpty(port)) app.Urls.Add($"http://0.0.0.0:{port}");

app.UseDefaultFiles();
app.UseStaticFiles();

app.MapGet("/health", () => Results.Ok(new { status = "ok" }));
app.MapGet("/api/queue", (Desk d) => d.Queue());
app.MapGet("/api/catalog", (Desk d) => new { apps = d.Store.Catalog, lessons = d.Store.Lessons });
app.MapGet("/api/releases/{id}/note", (string id) =>
    Data.Queue.FirstOrDefault(r => r.Id == id) is { } r ? Results.Text(r.Html, "text/plain") : Results.NotFound());

app.MapPost("/api/releases/{id}/package", async (string id, bool? model, Desk d, HttpClient http, IConfiguration config, CancellationToken ct) =>
{
    var release = Data.Queue.FirstOrDefault(r => r.Id == id);
    if (release is null) return Results.NotFound();
    IPlanner planner = model == true ? new ModelPlanner(http, config["LLM_GATEWAY_URL"] ?? "") : new RulePlanner();
    return Results.Ok(Views.Of(await d.Package(release, planner, ct)));
});

app.MapPost("/api/releases/{id}/approve", (string id, Approval a, Desk d) =>
{
    var run = d.Get(id);
    if (run is null || run.Status != "awaiting_approval") return Results.Conflict(new { error = "Only a package that passed the sandbox can be approved." });
    if (string.IsNullOrWhiteSpace(a.Name)) return Results.BadRequest(new { error = "Type your name to approve." });
    if (a.Target is not ("Intune" or "ConfigMgr" or "WSUS")) return Results.BadRequest(new { error = "Pick Intune, ConfigMgr or WSUS." });
    run.ApprovedBy = a.Name.Trim()[..Math.Min(a.Name.Trim().Length, 60)];
    run.PublishedTo = a.Target;
    run.Status = "published";
    run.Why = $"Approved by {run.ApprovedBy} for the {a.Target} test group (simulated, nothing is sent).";
    return Results.Ok(Views.Of(run));
});

app.MapGet("/api/releases/{id}/run", (string id, Desk d) => d.Get(id) is { } r ? Results.Ok(Views.Of(r)) : Results.NotFound());
app.MapPost("/api/reset", (Desk d) => { d.Reset(); return Results.Ok(); });
app.MapGet("/api/eval", () => Evaluation.Run());

app.Run();

public record Approval(string? Name, string? Target);
public partial class Program;
