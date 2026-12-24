using Npgsql;
using Rehearsal.Api;

// Without this Npgsql would read ':name' and '@name' in a visitor's script as parameters.
AppContext.SetSwitch("Npgsql.EnableSqlRewriting", false);

var builder = WebApplication.CreateBuilder(args);
builder.Logging.AddFilter("Microsoft.AspNetCore", LogLevel.Warning);
const int MaxBody = 128 * 1024;
builder.WebHost.ConfigureKestrel(k => k.Limits.MaxRequestBodySize = MaxBody);
builder.Services.AddSingleton(_ => new ScratchServer(
    Environment.GetEnvironmentVariable("DATABASE_URL") ?? "postgres://postgres@127.0.0.1:5432/postgres"));
builder.Services.AddSingleton<Rehearser>();
builder.Services.AddSingleton<Planner>();
builder.Services.Configure<RouteHandlerOptions>(o => o.ThrowOnBadRequest = true);
var app = builder.Build();

app.Use(async (http, next) =>
{
    try
    {
        if (http.Request.ContentLength > MaxBody) await Refuse(http, 413, "The release is larger than 128 KB.");
        else await next();
    }
    catch (InputException e) { await Refuse(http, 422, e.Message); }
    catch (BusyException e) { await Refuse(http, 429, e.Message); }
    catch (BadHttpRequestException e) { await Refuse(http, e.StatusCode, "The request could not be read. Row counts must be whole numbers."); }
    catch (PostgresException e) { await Refuse(http, 422, $"PostgreSQL refused: {e.MessageText}"); }
    catch (NpgsqlException) { await Refuse(http, 424, "The scratch database dropped the connection. Run the rehearsal again."); }
    catch (OperationCanceledException) when (http.RequestAborted.IsCancellationRequested) { }
});
app.UseDefaultFiles();
app.UseStaticFiles();

app.MapGet("/health", async (ScratchServer server, CancellationToken ct) =>
{
    try { await server.Ping(ct); return Results.Ok(new { status = "ok" }); }
    catch (NpgsqlException) { return Results.Json(new { status = "scratch database is down" }, statusCode: 503); }
});
app.MapGet("/api/samples", () => new { samples = Samples.All, defaults = new Options() });
app.MapPost("/api/rehearse", (RehearseRequest r, Rehearser rehearser, CancellationToken ct) =>
    rehearser.Run(Complete(r.Release), r.Options ?? new(), r.CutAt, ct));
app.MapPost("/api/plan", (PlanRequest r, Planner planner, CancellationToken ct) =>
    planner.Build(Complete(r.Release), r.Options ?? new(), ct));
app.MapPost("/api/ef-migration", (ExportRequest r) =>
    Results.Text(EfMigration.Write(r.Migration ?? throw new InputException("Migration script is empty.")), "text/plain; charset=utf-8"));
app.Run();

static Release Complete(Release? r)
{
    if (r is null) throw new InputException("Send a release.");
    foreach (var (value, name) in new[] { (r.OldVersion, "running version"), (r.NewVersion, "next version") })
        if (string.IsNullOrWhiteSpace(value) || value.Length > 30 || value.Any(char.IsControl))
            throw new InputException($"Give the {name} a name of 1 to 30 characters.");
    if (r.OldVersion == r.NewVersion) throw new InputException("The running and the next version need different names.");
    foreach (var (value, name) in new[] { (r.Tables, "Current tables"), (r.OldQueries, $"Queries of {r.OldVersion}"), (r.NewQueries, $"Queries of {r.NewVersion}"), (r.Migration, "Migration script") })
        if (string.IsNullOrWhiteSpace(value)) throw new InputException($"{name} is empty.");
    return r;
}

static Task Refuse(HttpContext http, int status, string message)
{
    http.Response.StatusCode = status;
    return http.Response.WriteAsJsonAsync(new { error = message });
}

public partial class Program;
