using System.Text.Json;
using Microsoft.AspNetCore.Diagnostics;
using MovePlanner;

const int MostBytes = 256 * 1024;
var builder = WebApplication.CreateBuilder(args);
builder.WebHost.UseUrls($"http://0.0.0.0:{Environment.GetEnvironmentVariable("PORT") ?? "8080"}");
builder.WebHost.ConfigureKestrel(k => k.Limits.MaxRequestBodySize = MostBytes);
builder.Services.ConfigureHttpJsonOptions(o =>
{
    o.SerializerOptions.RespectNullableAnnotations = true;
    o.SerializerOptions.RespectRequiredConstructorParameters = true;
});
builder.Services.Configure<RouteHandlerOptions>(o => o.ThrowOnBadRequest = true);
// One search uses one core for up to a second or two; a burst of visitors waits its turn instead of starving /health.
var turns = new SemaphoreSlim(2);

var app = builder.Build();
app.UseExceptionHandler(e => e.Run(async context =>
{
    var (status, message) = context.Features.Get<IExceptionHandlerFeature>()?.Error switch
    {
        InputException x => (422, x.Message),
        BadHttpRequestException { StatusCode: 413 } => (413, "That is more than 256 KB. Send a smaller sheet."),
        BadHttpRequestException => (400, "The request could not be read. A value is missing or has the wrong type."),
        _ => (500, "The planner failed on this input. Your data is still in the page."),
    };
    context.Response.StatusCode = status;
    await context.Response.WriteAsJsonAsync(new { error = message });
}));
app.Use((context, next) =>
{
    context.Response.Headers.CacheControl = context.Request.Path.StartsWithSegments("/api") ? "private, no-store" : "no-cache";
    // Kestrel alone would answer 413 with an empty body.
    if (context.Request.ContentLength > MostBytes) throw new BadHttpRequestException("too large", 413);
    return next();
});
app.UseDefaultFiles();
app.UseStaticFiles();

app.MapGet("/health", () => new { status = "ok" });
app.MapGet("/api/sample", () => new { portfolio = Sample.Portfolio, ask = Sample.Request });
app.MapPost("/api/sheet", (SheetRequest r) => Sheet.Parse(r.Text, r.Rules ?? new Rules()));
app.MapPost("/api/plan", async (PlanRequest r, CancellationToken stop) =>
{
    Sheet.Check(r.Portfolio);
    if (r.Own?.Contains(null!) == true || r.Earlier?.Contains(null!) == true) throw new InputException("The moves have an empty entry.");
    await turns.WaitAsync(stop);
    try { return await Task.Run(() => new Planner(r.Portfolio).Solve(r, stop), stop); }
    finally { turns.Release(); }
});
// The first searches run several times slower until the code is compiled; do them before the first visitor.
_ = Task.Run(() => { for (var i = 0; i < 4; i++) new Planner(Sample.Portfolio).Solve(new PlanRequest(Sample.Portfolio, Sample.Request)); });
app.Run();

public record SheetRequest(string Text, Rules? Rules = null);
public partial class Program;
