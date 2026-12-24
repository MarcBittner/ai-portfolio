using System.Text;
using CardCustody.Api;
using Microsoft.Extensions.FileProviders;
using Npgsql;

var builder = WebApplication.CreateBuilder(args);
builder.WebHost.UseUrls($"http://0.0.0.0:{Environment.GetEnvironmentVariable("PORT") ?? "8080"}");
builder.WebHost.ConfigureKestrel(o => o.Limits.MaxRequestBodySize = 64 * 1024);
Dapper.DefaultTypeMap.MatchNamesWithUnderscores = true;
builder.Services.AddSingleton(_ => NpgsqlDataSource.Create(Db.ConnectionString(
    Environment.GetEnvironmentVariable("DATABASE_URL") ?? throw new InvalidOperationException("DATABASE_URL is not set"))));
builder.Services.AddSingleton<Store>();
builder.Services.ConfigureHttpJsonOptions(o => o.SerializerOptions.Converters.Add(new System.Text.Json.Serialization.JsonStringEnumConverter()));

var app = builder.Build();
var db = app.Services.GetRequiredService<NpgsqlDataSource>();
var store = app.Services.GetRequiredService<Store>();
await Seed.Schema(db);
await Seed.IfEmpty(db, store);

app.Use(async (ctx, next) =>
{
    try { await next(); }
    catch (Refused e)
    {
        ctx.Response.StatusCode = StatusCodes.Status409Conflict;
        await ctx.Response.WriteAsJsonAsync(new { error = e.Message, problems = e.Problems });
    }
});

var web = Environment.GetEnvironmentVariable("WEB_DIST");
if (web is not null && Directory.Exists(web))
{
    var files = new PhysicalFileProvider(Path.GetFullPath(web));
    app.UseDefaultFiles(new DefaultFilesOptions { FileProvider = files });
    app.UseStaticFiles(new StaticFileOptions { FileProvider = files });
}

app.MapGet("/health", async (Store s) => await s.Ping() ? Results.Ok(new { status = "ok" }) : Results.StatusCode(503));
var api = app.MapGroup("/api");
api.MapGet("/overview", async (Store s) => new
{
    totals = await s.Totals(),
    locations = await s.Locations(),
    transfers = await s.OpenTransfers(),
    missing = await s.Missing(),
});
api.MapGet("/movements", (Store s, string? serial, int? locationId) =>
    s.Movements(string.IsNullOrWhiteSpace(serial) ? null : Rules.Normalize(serial), locationId, 200));
api.MapGet("/movements.csv", async (HttpContext http, Store s, string? serial, int? locationId) =>
{
    http.Response.Headers.CacheControl = "private, no-store";
    var rows = await s.Movements(string.IsNullOrWhiteSpace(serial) ? null : Rules.Normalize(serial), locationId, 20000);
    var csv = new StringBuilder("time_utc,barcode,action,from,to,transfer,by,note\r\n");
    foreach (var m in rows)
        csv.Append(string.Join(',', new[] { m.At.ToString("u"), m.Serial, m.Action, m.FromName, m.ToName, m.TransferId?.ToString(), m.Actor, m.Note }.Select(Csv.Cell))).Append("\r\n");
    return Results.File(Encoding.UTF8.GetBytes(csv.ToString()), "text/csv", "card-movements.csv");
});
api.MapGet("/samples", (Store s, CardAction action, int locationId, int? transferId) => s.Samples(action, locationId, transferId));
api.MapPost("/inspect", (Store s, InspectRequest r) => s.Inspect(r.Action, r.Serials, r.LocationId, r.TransferId));
api.MapPost("/receive", async (Store s, ReceiveRequest r) => new { received = await s.Receive(r.LocationId, r.Serials, r.Actor) });
api.MapPost("/transfers", async (Store s, DispatchRequest r) => new { transferId = await s.Dispatch(r.FromId, r.ToId, r.Serials, r.Actor) });
api.MapPost("/transfers/{id:int}/check-in", async (Store s, int id, CheckInRequest r) =>
{
    var (arrived, missing) = await s.CheckIn(id, r.Serials, r.Actor);
    return new { arrived, missing };
});
api.MapPost("/destroy", async (Store s, DestroyRequest r) => new { destroyed = await s.Destroy(r.LocationId, r.Serials, r.Actor, r.Witness, r.Reason) });
api.MapPost("/locations", async (Store s, LocationRequest r) => new { id = await s.AddLocation(r.Name, r.Kind, r.MinStock) });
api.MapPut("/locations/{id:int}/min-stock", async (Store s, int id, MinStockRequest r) =>
{
    await s.SetMinStock(id, r.MinStock);
    return Results.NoContent();
});
api.MapPost("/reset", async (NpgsqlDataSource d, Store s) =>
{
    await Db.ResetGate.WaitAsync();
    try { await Seed.Reset(d, s); }
    finally { Db.ResetGate.Release(); }
    return Results.NoContent();
});

app.Run();

public record InspectRequest(CardAction Action, int LocationId, int? TransferId, string[] Serials);
public record ReceiveRequest(int LocationId, string[]? Serials, string? Actor);
public record DispatchRequest(int FromId, int ToId, string[]? Serials, string? Actor);
public record CheckInRequest(string[]? Serials, string? Actor);
public record DestroyRequest(int LocationId, string[]? Serials, string? Actor, string? Witness, string? Reason);
public record LocationRequest(string? Name, string? Kind, int MinStock);
public record MinStockRequest(int MinStock);
public partial class Program;
