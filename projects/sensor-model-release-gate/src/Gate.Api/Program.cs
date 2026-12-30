using Gate.Api;

var builder = WebApplication.CreateBuilder(args);
var app = builder.Build();

var release = new Release(app.Configuration["Artifacts"] ?? Path.Combine(app.Environment.ContentRootPath, "artifacts"));
var log = new ReleaseLog(app.Configuration["LogPath"] ?? Path.Combine(Path.GetTempPath(), "releases.db"));

app.Use(async (context, next) =>
{
    context.Response.Headers["X-Content-Type-Options"] = "nosniff";
    if (context.Request.Path.StartsWithSegments("/api"))
        context.Response.Headers.CacheControl = "private, no-store";
    await next();
});
app.UseDefaultFiles();
app.UseStaticFiles();

string Visitor(HttpContext context)
{
    var id = context.Request.Cookies["visitor"];
    if (Guid.TryParse(id, out var known)) return known.ToString("N");
    var fresh = Guid.NewGuid().ToString("N");
    context.Response.Cookies.Append("visitor", fresh, new CookieOptions { HttpOnly = true, SameSite = SameSiteMode.Lax, MaxAge = TimeSpan.FromDays(1) });
    return fresh;
}

static IResult Bad(string field, string error) => Results.Json(new { field, error }, statusCode: 400);

IResult? Invalid(Ask ask) =>
    release.Find(ask.Model) is null ? Bad("model", "Unknown model.")
    : ask.Cut is not (>= 0.05 and <= 0.99) ? Bad("cut", "The reject score must be between 0.05 and 0.99.")
    : ask.Limit is not (>= 0 and <= 50) ? Bad("limit", "The limit must be between 0 and 50 percent.")
    : null;

object Current(string visitor)
{
    var entries = log.List(visitor);
    var live = entries.FirstOrDefault();
    return new { shipped = live is null ? "Shipped rule" : release.Find(live.Model)!.Name, entries };
}

app.MapGet("/health", () => "ok");

app.MapGet("/api/state", (HttpContext c) => new
{
    models = release.File.Models.Select(m => new { m.Key, m.Name, m.Features }),
    sites = Release.Sites,
    parts = release.Parts.Length,
    ruleLimit = release.File.RuleLimit,
    sql = Release.SiteSql,
    log = Current(Visitor(c)),
});

app.MapPost("/api/check", (Ask ask) =>
    Invalid(ask) ?? Results.Ok(release.Run(release.Find(ask.Model)!, ask.Cut!.Value, ask.Limit!.Value)));

app.MapPost("/api/release", (Ask ask, HttpContext c) =>
{
    if (Invalid(ask) is { } bad) return bad;
    var report = release.Run(release.Find(ask.Model)!, ask.Cut!.Value, ask.Limit!.Value);
    if (!report.Pass && report.Cut > 1)
        return Results.Json(new { field = "model", error = "Not released: " + string.Join(" ", report.Checks.Where(x => !x.Pass).Select(x => x.Detail)) }, statusCode: 409);
    var visitor = Visitor(c);
    log.Add(visitor, report.Model, report.Cut, report.Limit, "released");
    return Results.Ok(Current(visitor));
});

app.MapPost("/api/rollback", (HttpContext c) =>
{
    var visitor = Visitor(c);
    log.RemoveLatest(visitor);
    return Current(visitor);
});

app.MapGet("/api/parts/{id}", (string id, string? model) =>
{
    var part = release.Parts.FirstOrDefault(p => p.Id == id);
    var chosen = release.Find(model);
    if (part is null) return Results.Json(new { field = "id", error = "No such part." }, statusCode: 404);
    if (chosen is null) return Bad("model", "Unknown model.");
    return Results.Ok(new
    {
        part.Id, part.Site, part.Leak, part.ChamberTemp, part.Trace,
        ruleRejects = release.RuleFlags(part),
        score = Release.Score(chosen, part),
    });
});

app.Run();

public record Ask(string? Model, double? Cut, double? Limit);

public partial class Program;
