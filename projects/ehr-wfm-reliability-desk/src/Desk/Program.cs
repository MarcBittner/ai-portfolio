using Desk.Data;
using Npgsql;

var builder = WebApplication.CreateBuilder(args);
var url = Environment.GetEnvironmentVariable("DATABASE_URL")
    ?? throw new InvalidOperationException("Set DATABASE_URL to a PostgreSQL database.");
builder.Services.AddSingleton(NpgsqlDataSource.Create(Store.ConnectionString(url)));
builder.Services.AddSingleton<Store>();
builder.WebHost.UseUrls($"http://0.0.0.0:{Environment.GetEnvironmentVariable("PORT") ?? "8080"}");

var app = builder.Build();
await app.Services.GetRequiredService<Store>().Reset();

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

var store = app.Services.GetRequiredService<Store>();
var gate = new SemaphoreSlim(1, 1);

// Visitors share one database, so writes run one at a time.
async Task<IResult> Write(Func<Task> change)
{
    await gate.WaitAsync();
    try { await change(); return Results.NoContent(); }
    finally { gate.Release(); }
}

app.MapGet("/health", () => new { status = "ok" });
app.MapGet("/api/services", () => store.Services());
app.MapPost("/api/services/{id}/page", (string id) => Write(() => store.Page(id)));
app.MapGet("/api/incidents", () => store.Incidents());
app.MapPost("/api/incidents/{id:int}/acknowledge", (int id) => Write(() => store.Acknowledge(id)));
app.MapPost("/api/incidents/{id:int}/escalate", (int id) => Write(() => store.Escalate(id)));
app.MapPost("/api/incidents/{id:int}/review", async (int id, Review review) =>
{
    await gate.WaitAsync();
    try { return Results.Ok(await store.Close(id, review)); }
    finally { gate.Release(); }
});
app.MapGet("/api/recovery", () => store.Recovery());
app.MapPost("/api/recovery/bad-release", () => Write(store.BadDeploy));
app.MapPost("/api/recovery/restore", () => Write(store.Restore));
app.MapPost("/api/recovery/swap", () => Write(store.Swap));
app.MapGet("/api/tasks", () => store.Tasks());
app.MapPost("/api/tasks/{id:int}/check/{item}", (int id, string item) => Write(() => store.SetReady(id, item)));
app.MapPost("/api/tasks/{id:int}/hand-over", (int id) => Write(() => store.HandOver(id)));
app.MapPost("/api/reset", () => Write(store.Reset));

app.Run();

public partial class Program;
