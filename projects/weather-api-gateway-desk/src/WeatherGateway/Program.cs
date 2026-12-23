using System.Diagnostics;
using System.Text.Json;
using WeatherGateway;

var builder = WebApplication.CreateBuilder(args);
builder.Services.AddSingleton(TimeProvider.System);
builder.Services.AddSingleton(sp => new Gateway(
    GatewayConfig.Load(Path.Combine(AppContext.BaseDirectory, "gateway.json")), sp.GetRequiredService<TimeProvider>()));
builder.Services.AddSingleton<Telemetry>();
builder.Services.AddSingleton<Weather>();
builder.WebHost.ConfigureKestrel(o => o.Limits.MaxRequestBodySize = 64 * 1024);

var app = builder.Build();
app.UseDefaultFiles();
app.UseStaticFiles();

app.MapGet("/health", () => new { status = "ok" });

RouteHandlerBuilder Published(string pattern, string operation, Func<HttpContext, string, IResult> handler) =>
    app.MapGet("/api/{version}/" + pattern, (HttpContext http, string version, Gateway gateway, Telemetry telemetry, TimeProvider clock, ILogger<Gateway> log) =>
    {
        var started = Stopwatch.GetTimestamp();
        var id = Guid.NewGuid().ToString("n")[..12];
        var d = gateway.Admit(version, operation, http.Request.Headers[Gateway.KeyHeader].FirstOrDefault());
        var headers = http.Response.Headers;
        headers["X-Request-Id"] = id;
        if (d.Limit is not null)
        {
            headers["X-RateLimit-Limit"] = d.Limit.ToString();
            headers["X-RateLimit-Remaining"] = d.Remaining.ToString();
        }
        if (d.RetryAfter is not null) headers.RetryAfter = d.RetryAfter.ToString();
        if (d.Api is { Deprecated: true })
        {
            headers["Deprecation"] = "true";
            headers["Sunset"] = DateOnly.Parse(d.Api.Sunset!).ToDateTime(TimeOnly.MinValue, DateTimeKind.Utc).ToString("R");
        }

        var result = d.Status == 200 ? handler(http, version) : Results.Json(new { error = d.Reason, requestId = id }, statusCode: d.Status);
        var status = (result as IStatusCodeHttpResult)?.StatusCode ?? 200;
        var customer = d.Subscription?.Customer ?? "Unknown caller";
        var ms = Stopwatch.GetElapsedTime(started).TotalMilliseconds;
        telemetry.Record(new(clock.GetUtcNow(), id, customer, version, operation, status, ms));
        log.LogInformation("call {RequestId} {Customer} {Version} {Operation} {Status} {Ms:F1}ms", id, customer, version, operation, status, ms);
        return result;
    });

IResult NoSite() => Results.Json(new { error = "Unknown site" }, statusCode: 404);
Site? Find(HttpContext http) => Weather.Sites.FirstOrDefault(s => s.Id == (string?)http.Request.RouteValues["siteId"]);

Published("sites", "sites", (_, _) => Results.Json(Weather.Sites));

Published("forecasts/{siteId}", "forecast", (http, version) =>
{
    if (Find(http) is not { } site) return NoSite();
    var weather = http.RequestServices.GetRequiredService<Weather>();
    var hours = weather.Forecast(site);
    if (version == "v1")
        return Results.Json(new { site = site.Name, hours = hours.Select(h => new { h.Time, h.TemperatureC, h.RainMm }) });
    var query = http.Request.Query;
    int limit = 6, offset = 0;
    if (query.ContainsKey("limit") && (!int.TryParse(query["limit"], out limit) || limit < 1 || limit > 24))
        return Results.Json(new { error = "limit must be 1 to 24" }, statusCode: 400);
    if (query.ContainsKey("offset") && (!int.TryParse(query["offset"], out offset) || offset < 0))
        return Results.Json(new { error = "offset must be 0 or more" }, statusCode: 400);
    return Results.Json(new
    {
        siteId = site.Id,
        site = site.Name,
        dataQuality = weather.Check(site).Quality,
        total = hours.Count,
        limit,
        offset,
        hours = hours.Skip(offset).Take(limit),
    });
});

Published("observations/{siteId}", "observations", (http, _) => Find(http) is { } site
    ? Results.Json(new { site = site.Name, hours = http.RequestServices.GetRequiredService<Weather>().Observations(site) })
    : NoSite());

app.MapGet("/openapi/{version}.json", (string version, Gateway g) =>
    g.Published.Apis.FirstOrDefault(a => a.Version == version) is { } api ? Results.Json(OpenApi.Describe(api)) : Results.NotFound());

app.MapGet("/admin/config", (Gateway g) => Results.Json(new { revision = g.Revision, config = g.Published }, GatewayConfig.Json));
app.MapGet("/admin/metrics", (Telemetry t) => t.Snapshot());
app.MapGet("/admin/accuracy", (Weather w) => Weather.Sites.Select(w.Check));

async Task<IResult> WithConfig(HttpRequest request, Func<GatewayConfig, IResult> then)
{
    try
    {
        var config = await request.ReadFromJsonAsync<GatewayConfig>(GatewayConfig.Json);
        return config is null ? Invalid("the file is empty") : then(config);
    }
    catch (Exception e) when (e is JsonException or InvalidOperationException)
    {
        return Invalid(e is JsonException j ? $"not valid JSON near line {j.LineNumber + 1}" : "send the file as application/json");
    }
}
IResult Invalid(string why) => Results.Json(new ReleaseReport(false, [why], []), statusCode: 422);

app.MapPost("/admin/check", (HttpRequest r, Gateway g) => WithConfig(r, c => Results.Json(ReleaseCheck.Compare(g.Published, c))));
app.MapPost("/admin/publish", (HttpRequest r, Gateway g) => WithConfig(r, c =>
{
    var report = g.Publish(c);
    return Results.Json(report, statusCode: report.CanPublish ? 200 : 409);
}));
app.MapPost("/admin/reset", (Gateway g, Telemetry t) =>
{
    g.Reset();
    t.Clear();
    return Results.NoContent();
});

app.Run();

public partial class Program;
