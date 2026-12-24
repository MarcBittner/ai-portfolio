using AccessDesk;
using Azure;
using Azure.Identity;
using Microsoft.AspNetCore.Diagnostics;

var builder = WebApplication.CreateBuilder(args);
if (Environment.GetEnvironmentVariable("PORT") is { Length: > 0 } port) builder.WebHost.UseUrls($"http://0.0.0.0:{port}");
builder.WebHost.ConfigureKestrel(k => k.Limits.MaxRequestBodySize = 2_000_000);
// The framework's own report of an unreadable request could carry a visitor's text into the log.
builder.Logging.AddFilter("Microsoft.AspNetCore", LogLevel.Warning).AddFilter("Microsoft.AspNetCore.Diagnostics", LogLevel.None).AddFilter("Azure", LogLevel.Warning);
builder.Services.AddSingleton(s => Stores.From(s.GetRequiredService<IConfiguration>()));
builder.Services.AddSingleton<Service>();
builder.Services.Configure<RouteHandlerOptions>(o => o.ThrowOnBadRequest = true);
var app = builder.Build();

app.UseExceptionHandler(e => e.Run(async context =>
{
    var error = context.Features.Get<IExceptionHandlerFeature>()?.Error;
    var (status, errors) = error switch
    {
        Refused r => (422, r.Errors),
        Conflict c => (409, [c.Message]),
        Gone => (404, ["This desk is no longer on the server."]),
        BadHttpRequestException { StatusCode: 413 } => (413, ["That is too large to send. The limit is 2 MB."]),
        BadHttpRequestException b => (b.StatusCode, ["That could not be read. Check that numbers are numbers and dates look like 2026-02-05."]),
        RequestFailedException or AuthenticationFailedException or AggregateException or OperationCanceledException => (424, ["The storage account did not answer. Load the page again to see which version is published."]),
        _ => (500, new[] { "Something went wrong on the server." }),
    };
    if (status is 500 or 424) app.Logger.LogError(error, "Failure on {Method}", context.Request.Method);
    context.Response.StatusCode = status;
    await context.Response.WriteAsJsonAsync(new { errors });
}));
app.Use((context, next) =>
{
    context.Response.Headers.ContentSecurityPolicy = "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'";
    context.Response.Headers.XContentTypeOptions = "nosniff";
    if (context.Request.Path.StartsWithSegments("/api")) context.Response.Headers.CacheControl = "no-store";
    return next();
});
app.UseDefaultFiles();
app.UseStaticFiles();

app.MapGet("/health", () => Results.Ok(new { status = "ok" }));
var desk = app.MapGroup("/api/desks/{id:guid}");
desk.MapPost("/open", (Guid id, OpenRequest r, Service s) => s.Open(id, r.Copy));
desk.MapPost("/reset", (Guid id, Service s) => s.Replace(id, TableFile.Sample()));
desk.MapPost("/tables", (Guid id, Tables t, Service s) => s.Replace(id, t));
desk.MapGet("/tables", (Guid id, Service s) => s.Tables(id));
desk.MapPost("/preview", (Guid id, ChangeRequest r, Service s) => s.Preview(id, r));
desk.MapPost("/publish", (Guid id, ChangeRequest r, Service s) => s.Publish(id, r));
desk.MapPost("/check", (Guid id, CheckRequest r, Service s) => s.Check(id, r));
app.MapFallback("/api/{**rest}", () => Results.NotFound(new { errors = new[] { "No such address." } }));

app.Run();

public partial class Program;
