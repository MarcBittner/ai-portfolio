using System.Diagnostics;
using HindsightCheck;
using Npgsql;

var builder = WebApplication.CreateBuilder(args);
builder.WebHost.ConfigureKestrel(k => k.Limits.MaxRequestBodySize = 128 * 1024);
builder.Logging.AddFilter("Microsoft.AspNetCore", LogLevel.Warning).AddFilter("Npgsql", LogLevel.Warning);
var schema = builder.Configuration["DB_SCHEMA"] ?? "hindsight";
var lake = new Lake(builder.Configuration["LAKE_DIR"] ?? Path.Combine(Path.GetTempPath(), "hindsight-lake"));
var source = Database.Source(builder.Configuration["DATABASE_URL"] ?? "postgres://postgres@localhost/postgres", schema);
builder.Services.AddSingleton(source).AddSingleton(lake).AddSingleton<Loader>().AddSingleton<Checker>().AddSingleton<PointReader>();
var app = builder.Build();

var clock = Stopwatch.StartNew();
await Database.Create(source, schema);
await SampleData.Seed(source, lake);
app.Logger.LogInformation("Sample lake ready in {Ms} ms", clock.ElapsedMilliseconds);

app.Use(async (http, next) =>
{
    var watch = Stopwatch.StartNew();
    try { await next(); }
    catch (BadInput e) { await Fail(422, e.Errors); }
    catch (LoaderCrash e) { app.Logger.LogWarning("Loader stopped before commit: {Message}", e.Message); await Fail(409, [e.Message]); }
    catch (NpgsqlException e) { app.Logger.LogError(e, "Database error"); await Fail(503, ["The catalog database did not answer. Try again in a moment."]); }
    if (http.Request.Path.StartsWithSegments("/api"))
        app.Logger.LogInformation("{Method} {Path} {Status} {Ms} ms", http.Request.Method, http.Request.Path, http.Response.StatusCode, watch.ElapsedMilliseconds);

    async Task Fail(int status, IReadOnlyList<string> errors)
    {
        http.Response.StatusCode = status;
        await http.Response.WriteAsJsonAsync(new { errors });
    }
});
app.UseDefaultFiles();
app.UseStaticFiles(new StaticFileOptions { OnPrepareResponse = c => c.Context.Response.Headers.CacheControl = "no-cache" });

app.MapGet("/health", async () =>
{
    await using var db = await source.OpenConnectionAsync();
    var (files, _) = await Checker.LakeSize(db);
    return Results.Json(new { status = files > 0 ? "ok" : "empty", files }, statusCode: files > 0 ? 200 : 503);
});

app.MapGet("/api/state", async () => await Views.State(source));
app.MapGet("/metrics", async () => Results.Text(await Views.Metrics(source), "text/plain; version=0.0.4"));
app.MapPost("/api/backtest", (BacktestAsk ask, Checker c) => c.Backtest(ask));
app.MapPost("/api/check", (CheckAsk ask, Checker c) => c.Check(Input.Csv(ask.Csv), Input.Clock(ask.Clock), Input.Variable(ask.Variable)));
app.MapGet("/api/point", (double lat, double lon, string? asOf, string? clock, string? variable, PointReader p) =>
    p.Read(lat, lon, Input.Time(asOf), Input.Clock(clock), Input.Variable(variable)));
app.MapPost("/api/deliveries/{id}/load", (string id, LoadAsk ask, Loader l) => l.Load(id, ask.StopBeforeCommit, ask.FromKelvin));
app.MapPost("/api/reset", async (Loader l) => { await l.Reset(); return new { ok = true }; });
app.Run();

public sealed record CheckAsk(string? Csv, string? Clock, string? Variable);
public sealed record LoadAsk(bool StopBeforeCommit = false, bool FromKelvin = false);
public partial class Program;
