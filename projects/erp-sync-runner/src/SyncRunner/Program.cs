using Npgsql;
using SyncRunner;

var builder = WebApplication.CreateBuilder(args);
var url = Environment.GetEnvironmentVariable("DATABASE_URL")
    ?? throw new InvalidOperationException("Set DATABASE_URL to a PostgreSQL database.");
var pipelines = Pipeline.Load(Path.Combine(AppContext.BaseDirectory, "pipelines.json"));
builder.Services.AddSingleton(NpgsqlDataSource.Create(Store.ConnectionString(url)));
builder.Services.AddSingleton(pipelines);
builder.Services.AddSingleton<Delay>(wait => Task.Delay(wait));
builder.Services.AddSingleton<Store>();
builder.Services.AddSingleton<Engine>();
builder.Services.AddSingleton<Support>();
builder.WebHost.UseUrls($"http://0.0.0.0:{Environment.GetEnvironmentVariable("PORT") ?? "8080"}");

var app = builder.Build();
var store = app.Services.GetRequiredService<Store>();
var engine = app.Services.GetRequiredService<Engine>();
var support = app.Services.GetRequiredService<Support>();
// Visitors share one database, so writes run one at a time.
var gate = new SemaphoreSlim(1, 1);

async Task<IResult> Write(Func<Task<string>> change)
{
    await gate.WaitAsync();
    try { return Results.Ok(new { message = await change() }); }
    finally { gate.Release(); }
}

async Task<string> Seed()
{
    await store.Reset();
    foreach (var pipeline in pipelines) await engine.Run(pipeline.Id, "Schedule");
    return "Sample data reset.";
}

await Write(Seed);

app.Use(async (context, next) =>
{
    try { await next(context); }
    catch (Refused refused)
    {
        context.Response.StatusCode = 409;
        await context.Response.WriteAsJsonAsync(new { error = refused.Message });
    }
});
app.UseDefaultFiles();
app.UseStaticFiles();

app.MapGet("/health", () => new { status = "ok" });
app.MapGet("/api/pipelines", () => pipelines);
app.MapGet("/api/runs", () => store.Runs());
app.MapGet("/api/issues", () => store.OpenIssues());
app.MapGet("/api/audit", () => store.AuditLog());
app.MapGet("/api/catalog", () => store.Catalog());
app.MapGet("/api/quote", (string account, string sku, int quantity) => store.Quote(account, sku, quantity));
app.MapPost("/api/pipelines/{id}/run", (string id) => Write(async () => $"Run {await engine.Run(id, "Support")} finished."));
app.MapPost("/api/issues/{id:int}/replay", (int id, Replay replay) => Write(() => support.Fix(id, replay)));
app.MapPost("/api/issues/{id:int}/approve", (int id, Replay who) => Write(() => support.Decide(id, who.Role, true)));
app.MapPost("/api/issues/{id:int}/decline", (int id, Replay who) => Write(() => support.Decide(id, who.Role, false)));
app.MapPost("/api/reset", () => Write(Seed));

app.Run();

public partial class Program;
