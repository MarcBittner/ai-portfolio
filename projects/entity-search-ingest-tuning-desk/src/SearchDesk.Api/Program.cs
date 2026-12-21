using SearchDesk;

var builder = WebApplication.CreateBuilder(args);
var app = builder.Build();
var engine = new Engine();
var benchLock = new object();

app.MapGet("/health", () => Results.Ok(new { status = "ok", rows = engine.AliveCount }));

app.MapGet("/api/search", (string? q, string? mode) =>
{
    if (string.IsNullOrWhiteSpace(q) || q.Length > 100)
        return Results.BadRequest(new { error = "q must be 1-100 characters" });
    if (mode is not (null or "scan" or "index"))
        return Results.BadRequest(new { error = "mode must be scan or index" });
    return Results.Ok(engine.Search(q, mode ?? "index"));
});

app.MapPost("/api/ingest", (RawRecord[] batch) =>
{
    try { return Results.Ok(engine.Ingest(batch)); }
    catch (ArgumentException e) { return Results.BadRequest(new { error = e.Message }); }
});

app.MapPost("/api/ingest/sample", () =>
{
    try { return Results.Ok(engine.IngestSample()); }
    catch (ArgumentException e) { return Results.BadRequest(new { error = e.Message }); }
});

app.MapPost("/api/bench", () =>
{
    if (!Monitor.TryEnter(benchLock)) return Results.StatusCode(429);
    try { return Results.Ok(new { alive = engine.AliveCount, rows = Bench.Run(engine) }); }
    finally { Monitor.Exit(benchLock); }
});

app.MapGet("/api/profile", () => engine.Profile());

app.UseDefaultFiles();
app.UseStaticFiles();
app.Run();

public partial class Program;
