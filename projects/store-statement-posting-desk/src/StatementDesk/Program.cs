using System.Text.Json;
using System.Text.Json.Serialization;
using StatementDesk;

const int MaxBody = 1_000_000;
var builder = WebApplication.CreateBuilder(args);
if (Environment.GetEnvironmentVariable("PORT") is { Length: > 0 } port) builder.WebHost.UseUrls($"http://0.0.0.0:{port}");
builder.WebHost.ConfigureKestrel(k => k.Limits.MaxRequestBodySize = MaxBody);
builder.Logging.SetMinimumLevel(LogLevel.Warning);
builder.Services.ConfigureHttpJsonOptions(o => o.SerializerOptions.DefaultIgnoreCondition = JsonIgnoreCondition.WhenWritingNull);
// Outside Development a bad body would otherwise get an empty 400.
builder.Services.Configure<RouteHandlerOptions>(o => o.ThrowOnBadRequest = true);
var app = builder.Build();
var desk = new Desk(builder.Configuration["DataFolder"] ?? Path.Combine(Path.GetTempPath(), "statement-desk"));

app.Use(async (http, next) =>
{
    try
    {
        if (http.Request.Path.StartsWithSegments("/api")) http.Response.Headers.CacheControl = "private, no-store";
        if (http.Request.ContentLength > MaxBody) throw new Refused(413, "This request is too large.", ["The limit is 1 MB"]);
        await next();
    }
    catch (Exception e) when (e is Refused or LedgerRefused or BadHttpRequestException)
    {
        var (status, reasons) = e switch
        {
            Refused r => (r.Status, r.Reasons),
            LedgerRefused => (409, []),
            BadHttpRequestException { InnerException: JsonException j } => (422, (IReadOnlyList<string>)[$"JSON error at {j.Path ?? "$"}, line {(j.LineNumber ?? 0) + 1}"]),
            _ => (422, []),
        };
        http.Response.StatusCode = status;
        await http.Response.WriteAsJsonAsync(new { error = e is BadHttpRequestException ? "This request cannot be read." : e.Message, reasons });
    }
});
app.UseDefaultFiles();
// The page names its script by hash. A kept copy of the page would ask for a script that a new version no longer has.
app.UseStaticFiles(new StaticFileOptions { OnPrepareResponse = f => { if (f.File.Name.EndsWith(".html")) f.Context.Response.Headers.CacheControl = "no-cache"; } });

app.MapGet("/health", () => new { status = "ok" });
app.MapPost("/api/reset", () => { desk.Reset(); return View.Day(desk); });
app.MapGet("/api/day", () => View.Day(desk));
app.MapGet("/api/causes/{id}", (string id) =>
{
    var (w, _, _) = desk.Read();
    var causes = Diagnosis.Causes(w);
    var cause = causes.FirstOrDefault(c => c.Id == id) ?? throw new Refused(404, "This cause is no longer open.");
    return View.CauseDetail(w, causes, cause);
});
app.MapPost("/api/causes/{id}/fix", (string id, FixRequest r) =>
{
    var frees = desk.Apply(id, r.Fix ?? "", r.Fingerprint ?? "");
    return new { frees, day = View.Day(desk) };
});
app.MapGet("/api/statements/{store}", (string store) => View.Statement(desk, store));
app.MapPost("/api/statements/{store}/post", (string store, PostRequest r) =>
{
    if (r.Fault is not (null or "none" or "reply-lost" or "down")) throw new Refused(422, "Unknown value for fault.");
    desk.Post(store, r.Fault ?? "none");
    return View.Statement(desk, store);
});
app.MapGet("/api/check/example", () => Check.Example());
app.MapPost("/api/check", (CheckRequest r) =>
{
    var w = Check.ToWorld(r);
    var causes = Diagnosis.Causes(w);
    return new
    {
        ready = Rules.Ready(w, r.Store!.Id),
        sales = w.Txns.Count,
        notSupplied = w.Missing.Order(),
        total = causes.Count,
        causes = causes.Take(Check.MaxCauses).Select(c => View.CauseDetail(w, causes, c)),
    };
});
app.Run();

public record FixRequest(string? Fix, string? Fingerprint);
public record PostRequest(string? Fault);
public partial class Program;
