using System.Text;
using System.Text.Json.Serialization;
using ReplayDesk;

const int MaxImport = 400_000;

var builder = WebApplication.CreateBuilder(args);
builder.Logging.SetMinimumLevel(LogLevel.Warning);
builder.WebHost.ConfigureKestrel(k => k.Limits.MaxRequestBodySize = MaxImport);
if (Environment.GetEnvironmentVariable("PORT") is { Length: > 0 } port) builder.WebHost.UseUrls($"http://0.0.0.0:{port}");
builder.Services.AddSingleton<Visitors>();
builder.Services.ConfigureHttpJsonOptions(o =>
{
    o.SerializerOptions.Converters.Add(new JsonStringEnumConverter(allowIntegerValues: false));
    // A misspelt field must be refused, not silently ignored.
    o.SerializerOptions.UnmappedMemberHandling = JsonUnmappedMemberHandling.Disallow;
});

var app = builder.Build();
app.Use(async (http, next) =>
{
    http.Response.Headers.ContentSecurityPolicy = "default-src 'self'; img-src 'self' data:; frame-ancestors 'none'";
    http.Response.Headers.XContentTypeOptions = "nosniff";
    http.Response.Headers.CacheControl = http.Request.Path.StartsWithSegments("/api") ? "private, no-store" : "no-cache";
    try { await next(); }
    catch (Exception e) when (!http.Response.HasStarted && http.Request.Path.StartsWithSegments("/api"))
    {
        var (status, text) = e switch
        {
            DeskRefused => (422, e.Message),
            BadHttpRequestException { StatusCode: 413 } => (413, $"This is too long. The limit is {MaxImport / 1000} KB."),
            BadHttpRequestException b => (b.StatusCode, "The request could not be read."),
            _ => (500, "Something went wrong on the desk. Reset the sample data and try again."),
        };
        if (status == 500) app.Logger.LogError(e, "Request failed");
        http.Response.StatusCode = status;
        await http.Response.WriteAsJsonAsync(new { error = text });
    }
});
app.UseDefaultFiles();
app.UseStaticFiles();
// After the files: otherwise the answer for a wrong address would also catch the start page.
app.UseRouting();
app.MapGet("/health", () => Results.Ok(new { status = "ok" }));

var api = app.MapGroup("/api");
api.MapGet("/desk", (HttpContext http, Visitors v) => OnDesk(http, v, null, s => Task.FromResult(DeskView.Of(s.Desk))));
api.MapPost("/blind-trial", (HttpContext http, Visitors v) => OnDesk(http, v, null, async s => DeskView.Of(s.Desk, blind: await BlindTrial.Run(s.Desk))));
api.MapPost("/run", (HttpContext http, Visitors v, RunRequest r) => OnDesk(http, v, r.Version, async s =>
{
    var report = await Runner.Run(s.Desk, r.Carrier);
    s.Desk.Version++;
    return DeskView.Of(s.Desk, run: report);
}));
api.MapPost("/messages/{id:long}/approve", (HttpContext http, Visitors v, long id, ApproveRequest r) => Change(http, v, r.Version, w => DeskActions.Approve(w, id, r.Amount), "Approved. The message is now a step of the plan."));
api.MapPost("/messages/{id:long}/void", (HttpContext http, Visitors v, long id, VoidRequest r) => Change(http, v, r.Version, w => DeskActions.Void(w, id, r.Ref ?? ""), "Voided at the carrier. The plan was worked out again."));
api.MapPost("/messages/{id:long}/repair", (HttpContext http, Visitors v, long id, RepairRequest r) => Change(http, v, r.Version, w => DeskActions.Repair(w, id, r.Body ?? ""), "Repaired. The plan was worked out again."));
api.MapPost("/settings", (HttpContext http, Visitors v, SettingsRequest r) => Change(http, v, r.Version, w =>
{
    w.ChecksFirst = r.ChecksFirst;
    w.Journal.Add(r.ChecksFirst ? "Setting: the function now checks the carrier and the ledger before it writes." : "Setting: the function writes without checking first.");
}, "The plan was worked out again for this function."));
api.MapPost("/reset", (HttpContext http, Visitors v) => OnDesk(http, v, null, async s =>
{
    var version = s.Desk.Version;
    s.Desk = await Sample.Create();
    s.Desk.Version = version + 1;
    return DeskView.Of(s.Desk, notice: "The sample is back as it was.");
}));
api.MapGet("/export", (HttpContext http, Visitors v) => OnDesk(http, v, null, s => Task.FromResult<object>(new { text = DeskImport.Write(s.Desk) })));
api.MapPost("/import", async (HttpContext http, Visitors v) =>
{
    using var reader = new StreamReader(http.Request.Body, Encoding.UTF8);
    var desk = DeskImport.Read(await reader.ReadToEndAsync(), DateTimeOffset.UtcNow);
    return await OnDesk(http, v, null, s =>
    {
        desk.Version = s.Desk.Version + 1;
        s.Desk = desk;
        return Task.FromResult(DeskView.Of(desk, notice: "Your messages are on the desk. They stay in memory and are dropped on Reset sample data."));
    });
});
app.MapFallback(() => Results.Content("<!doctype html><html lang=\"en\"><title>No such page</title><p>There is no such page. <a href=\"/\">Open the dead letter queue</a></p></html>", "text/html", Encoding.UTF8, 404));
api.MapFallback(() => Results.NotFound(new { error = "There is no such address." }));
app.Run();

static Task<IResult> Change(HttpContext http, Visitors visitors, int version, Action<Workspace> change, string notice) => OnDesk(http, visitors, version, s =>
{
    change(s.Desk);
    s.Desk.Version++;
    return Task.FromResult(DeskView.Of(s.Desk, notice: notice));
});

// A request that changes something names the version it was looking at, so a second click or an old tab cannot act on a plan nobody has read.
static async Task<IResult> OnDesk(HttpContext http, Visitors visitors, int? version, Func<Seat, Task<object>> work)
{
    if (!Guid.TryParse(http.Request.Headers["X-Desk"], out var id)) return Results.Json(new { error = "The X-Desk header must hold a UUID." }, statusCode: 400);
    var (seat, fresh) = await visitors.Find(id);
    await seat.Turn.WaitAsync(http.RequestAborted);
    try
    {
        if (version is not null && fresh) return Results.Json(new { error = "The desk was restarted, so it shows the sample from the start. Nothing was sent.", desk = DeskView.Of(seat.Desk) }, statusCode: 409);
        if (version is not null && version != seat.Desk.Version) return Results.Json(new { error = "The desk has changed since this page was drawn. This is the present plan. Nothing was sent twice.", desk = DeskView.Of(seat.Desk) }, statusCode: 409);
        return Results.Ok(await work(seat));
    }
    finally { seat.Turn.Release(); }
}

public sealed record RunRequest(int Version, CarrierToday Carrier);
public sealed record ApproveRequest(int Version, decimal Amount);
public sealed record VoidRequest(int Version, string? Ref);
public sealed record RepairRequest(int Version, string? Body);
public sealed record SettingsRequest(int Version, bool ChecksFirst);
public partial class Program;
