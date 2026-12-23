using System.Text.Json.Serialization;
using Preflight;

var builder = WebApplication.CreateBuilder(args);
var port = Environment.GetEnvironmentVariable("PORT");
if (port is not null) builder.WebHost.UseUrls($"http://0.0.0.0:{port}");
builder.Services.ConfigureHttpJsonOptions(o => o.SerializerOptions.Converters.Add(new JsonStringEnumConverter()));
var db = new Database(Path.Combine(Path.GetTempPath(), "preflight.db"));
var app = builder.Build();
app.UseDefaultFiles();
app.UseStaticFiles();

object View()
{
    var s = db.Load();
    var results = Rules.Check(s);
    return new
    {
        asOf = s.AsOf,
        release = s.Release,
        services = s.Services,
        stores = s.Stores.Select(x => new { x.Number, x.Name }),
        results,
        forecast = Rules.Forecast(results),
        tickets = s.Tickets.Select(t => new { t.Id, t.Store, t.DeviceId, t.Title }),
    };
}

app.MapGet("/health", () => Results.Ok(new { status = "ok" }));
app.MapGet("/api/preflight", View);
app.MapGet("/api/plan", () => Rules.BuildPlan(db.Load()));
app.MapPost("/api/reset", () => { db.Reset(); return View(); });
app.MapPost("/api/services/{name}/upgrade", (string name) =>
    db.Upgrade(name) ? Results.Json(View()) : Results.NotFound(new { error = "unknown service" }));
app.MapPost("/api/stores/{number:int}/settings", (int number) =>
    db.AddSettings(number) ? Results.Json(View()) : Results.NotFound(new { error = "unknown store" }));
app.MapGet("/api/tickets/{id}/diagnosis", (string id) =>
{
    var s = db.Load();
    var t = s.Tickets.FirstOrDefault(x => x.Id == id);
    return t is null ? Results.NotFound(new { error = "unknown ticket" }) : Results.Json(Diagnoser.Run(s, t));
});
app.Run();
