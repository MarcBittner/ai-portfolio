using System.Text;
using System.Text.Json;
using HandoffCall;
using Microsoft.Extensions.FileProviders;

var builder = WebApplication.CreateSlimBuilder(args);
builder.WebHost.ConfigureKestrel(k => { k.Limits.MaxRequestBodySize = 600_000; k.AddServerHeader = false; });
builder.Logging.SetMinimumLevel(LogLevel.Warning);
builder.Services.AddSingleton(new ModelGateway(Environment.GetEnvironmentVariable("LLM_GATEWAY_URL"), name: Environment.GetEnvironmentVariable("LLM_MODEL"), key: Environment.GetEnvironmentVariable("LLM_API_KEY")));
if (Environment.GetEnvironmentVariable("PORT") is { Length: > 0 } port) builder.WebHost.UseUrls($"http://0.0.0.0:{port}");
var app = builder.Build();

// A review goes through many combinations, so two at a time are enough for a small machine.
var turns = new SemaphoreSlim(2);
var sample = new StreamReader(typeof(Workspace).Assembly.GetManifestResourceStream("sample.json")!).ReadToEnd();

app.Use(async (context, next) =>
{
    context.Response.Headers.CacheControl = context.Request.Path.StartsWithSegments("/api") ? "private, no-store" : "no-cache";
    context.Response.Headers.XContentTypeOptions = "nosniff";
    try { await next(); }
    catch (BadInput e) { await Refuse(context, 422, e.Problems); }
    catch (BadHttpRequestException e) { await Refuse(context, e.StatusCode == 413 ? 413 : 422, e.StatusCode == 413 ? "The data is larger than 600 kB." : "The request could not be read."); }
});

var web = Path.Combine(AppContext.BaseDirectory, "web");
if (Directory.Exists(web))
{
    var files = new PhysicalFileProvider(web);
    app.UseDefaultFiles(new DefaultFilesOptions { FileProvider = files });
    app.UseStaticFiles(new StaticFileOptions { FileProvider = files });
}

// Placed after the page's own files: routing would otherwise give "/" to the fallback below.
app.UseRouting();
app.MapGet("/health", () => Results.Text("ok"));
app.MapGet("/api/sample", () => Results.Text(sample, "application/json"));
app.MapPost("/api/review", async (HttpRequest r) =>
{
    var w = Intake.Workspace(await Body(r));
    return await InTurn(() => Answer(Decision.Make(w)), r.HttpContext.RequestAborted);
});
app.MapPost("/api/record", async (HttpRequest r) =>
{
    var (w, c, _) = await Asked(r);
    return await InTurn(() => Answer(new { text = HandoffRecord.Write(w, c) }), r.HttpContext.RequestAborted);
});
app.MapPost("/api/log", async (HttpRequest r) =>
{
    var (_, c, text) = await Asked(r);
    return Answer(GitLog.Append(c, text));
});
app.MapPost("/api/note", async (HttpRequest r, ModelGateway model) =>
{
    var (w, c, text) = await Asked(r);
    var visitor = r.Headers["X-Forwarded-For"].FirstOrDefault()?.Split(',')[0].Trim();
    return Answer(await LabNote.Read(w, c, text, model, visitor, r.HttpContext.RequestAborted));
});
app.MapFallback("{*path}", async (HttpContext context) => await Refuse(context, 404, "There is nothing at this address."));
app.Run();

static IResult Answer<T>(T value) => Results.Text(JsonSerializer.Serialize(value, Intake.Json), "application/json");

static async Task Refuse(HttpContext context, int status, params string[] problems)
{
    context.Response.StatusCode = status;
    await context.Response.WriteAsJsonAsync(new { problems });
}

static async Task<string> Body(HttpRequest r)
{
    using var reader = new StreamReader(r.Body, Encoding.UTF8);
    return await reader.ReadToEndAsync(r.HttpContext.RequestAborted);
}

static async Task<(Workspace, Capability, string)> Asked(HttpRequest r)
{
    var ask = Intake.Read<Ask>(await Body(r));
    var w = Intake.Checked(ask.Workspace);
    return (w, Intake.Capability(w, ask.Capability), ask.Text ?? "");
}

async Task<IResult> InTurn(Func<IResult> work, CancellationToken stop)
{
    await turns.WaitAsync(stop);
    try { return await Task.Run(work, stop); }
    finally { turns.Release(); }
}

public sealed record Ask(Workspace Workspace, string Capability, string? Text = null);
public partial class Program;
