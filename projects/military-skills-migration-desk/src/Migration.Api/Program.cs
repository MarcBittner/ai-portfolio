using System.Diagnostics;
using Migration.Api;

var builder = WebApplication.CreateBuilder(args);
var app = builder.Build();

var legacyUrl = Environment.GetEnvironmentVariable("LEGACY_URL");
if (string.IsNullOrEmpty(legacyUrl))
{
    var java = new ProcessStartInfo("java",
        ["-Xmx48m", "-XX:+UseSerialGC", "-XX:TieredStopAtLevel=1", "-cp", Path.Combine(AppContext.BaseDirectory, "legacy"), "legacy.LegacyServer", "8081"]);
    var child = Process.Start(java)!;
    app.Lifetime.ApplicationStopping.Register(() => child.Kill());
    legacyUrl = "http://127.0.0.1:8081";
}
var legacy = new HttpClient { BaseAddress = new Uri(legacyUrl), Timeout = TimeSpan.FromSeconds(10) };

async Task<string> AskLegacy(string path, string body)
{
    for (var attempt = 0; ; attempt++)
    {
        try
        {
            var reply = await legacy.PostAsync(path, new StringContent(body));
            reply.EnsureSuccessStatusCode();
            return await reply.Content.ReadAsStringAsync();
        }
        catch (HttpRequestException) when (attempt < 20) { await Task.Delay(300); }
    }
}

static HashSet<string> Known(string? fixes) =>
    (fixes ?? "").Split(',').Where(id => Port.Fixes.Any(f => f.Id == id)).ToHashSet();

app.UseDefaultFiles();
app.UseStaticFiles();

app.MapGet("/health", async () =>
{
    try
    {
        (await legacy.GetAsync("/health")).EnsureSuccessStatusCode();
        return Results.Ok(new { status = "ok" });
    }
    catch (Exception e) when (e is HttpRequestException or TaskCanceledException)
    {
        return Results.Json(new { status = "old application not ready" }, statusCode: 503);
    }
});

app.MapGet("/api/regression", async (string? fixes) =>
{
    var reply = await AskLegacy("/evaluate", string.Join('\n', Sample.Records.Select(r => r.Line())));
    var old = reply.Split('\n', StringSplitOptions.RemoveEmptyEntries)
        .ToDictionary(l => l[..l.IndexOf('|')], Port.ParseLegacy);
    var differences = Port.Compare(Sample.Records, old, Known(fixes));
    return new { total = Sample.Records.Count, differences, fixes = Port.Fixes };
});

app.MapGet("/api/records", () => Sample.Records.Select(r => new { r.Id, r.Name, r.Code }));

app.MapGet("/api/records/{id}", (string id, string? fixes) =>
    Sample.Records.FirstOrDefault(r => r.Id == id) is { } record
        ? Results.Ok(new { record, result = Port.Evaluate(record, Known(fixes)) })
        : Results.NotFound());

app.MapGet("/api/records/{id}/legacy-screen", async (string id) =>
    Sample.Records.FirstOrDefault(r => r.Id == id) is { } record
        ? Results.Content(await AskLegacy("/screen", record.Line()), "text/html; charset=utf-8")
        : Results.NotFound());

app.MapGet("/api/sql/{name}", (string name) =>
{
    var stream = typeof(Port).Assembly.GetManifestResourceStream("sql/" + name);
    return stream is null ? Results.NotFound() : Results.Text(new StreamReader(stream).ReadToEnd());
});

app.Run();

public partial class Program;
