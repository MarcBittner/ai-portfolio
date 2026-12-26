using System.Security.Cryptography;
using System.Text;
using EditReview;

if (args is ["--worker"]) return Worker.Run(Console.In, Console.Out);

var builder = WebApplication.CreateSlimBuilder(new WebApplicationOptions
{
    Args = args,
    ContentRootPath = Directory.Exists("wwwroot") ? null : AppContext.BaseDirectory,
});
if (Environment.GetEnvironmentVariable("PORT") is { Length: > 0 } port) builder.WebHost.UseUrls($"http://0.0.0.0:{port}");
builder.WebHost.ConfigureKestrel(k => k.Limits.MaxRequestBodySize = 400_000);
builder.Logging.SetMinimumLevel(LogLevel.Error);
builder.Services.Configure<RouteHandlerOptions>(o => o.ThrowOnBadRequest = true);
builder.Services.AddRazorPages();
builder.Services.AddSingleton<Runner>();
builder.Services.AddSingleton<Reviewer>();
builder.Services.AddSingleton<Corrector>();
builder.Services.AddSingleton(new ModelGateway(Environment.GetEnvironmentVariable("LLM_GATEWAY_URL")));
var app = builder.Build();

app.Use(async (http, next) =>
{
    try
    {
        await next();
        if (http.Response is { StatusCode: >= 400, HasStarted: false } && http.Request.Path.StartsWithSegments("/api"))
            await http.Response.WriteAsJsonAsync(new { error = http.Response.StatusCode == 413 ? "This is too long. Paste only the rule and its types." : "This address does not take that request." });
    }
    catch (Exception e) when (!http.Response.HasStarted && e is InputException or BusyException or BadHttpRequestException)
    {
        http.Response.StatusCode = e is BusyException ? 409 : e is BadHttpRequestException b ? b.StatusCode : 422;
        await http.Response.WriteAsJsonAsync(new { error = e is BadHttpRequestException ? "The request is too large or not readable." : e.Message });
    }
    catch (OperationCanceledException) when (http.RequestAborted.IsCancellationRequested) { }
});
app.UseStaticFiles(new StaticFileOptions { OnPrepareResponse = c => c.Context.Response.Headers.CacheControl = "no-cache" });
app.MapRazorPages();
app.MapGet("/health", () => Results.Json(new { status = "ok" }));
app.MapGet("/api/samples", (ModelGateway model) => new { samples = Samples.All, model = model.Configured });
app.MapPost("/api/review", (Change change, Reviewer reviewer, CancellationToken stop) => reviewer.ReviewAsync(change, stop));
app.MapPost("/api/suggest", (Change change, Corrector c, HttpContext http) => c.SuggestAsync(change, Visitor(http), http.RequestAborted));
app.MapPost("/api/check", (CheckRequest request, Corrector c, HttpContext http) => c.CheckAsync(request, Visitor(http), http.RequestAborted));

// The first visitor after a cold start should not wait for the compiler to load.
if (!app.Environment.IsEnvironment("Testing"))
    app.Lifetime.ApplicationStarted.Register(() => _ = Task.Run(() => app.Services.GetRequiredService<Reviewer>().ReviewAsync(Samples.All[0].Change)));

app.Run();
return 0;

// Lets the gateway count calls per visitor without learning the address.
static string Visitor(HttpContext http)
{
    var address = http.Request.Headers["X-Forwarded-For"].FirstOrDefault()?.Split(',')[0].Trim() ?? http.Connection.RemoteIpAddress?.ToString() ?? "";
    return Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes("edit-review:" + address)))[..16];
}

public partial class Program;
