using FacilityDesk;

var builder = WebApplication.CreateBuilder(args);
var app = builder.Build();

app.MapGet("/health", () => Results.Ok(new { status = "ok" }));

app.MapGet("/api/sites", () => Seed.Sites.Select(s => new { s.Id, s.Name, sector = s.Sector.ToString() }));

app.MapGet("/api/assets", () => Seed.Assets.Select(a => new { a.Id, a.SiteId, a.Name, a.Limit, a.Unit, a.Weekly, prediction = Predictive.Predict(a) }));

app.MapGet("/api/sterilizer", () => new
{
    spec = new { minTempC = Sterilizer.MinTempC, minHoldMin = Sterilizer.MinHoldMin, minPressureKpa = Sterilizer.MinPressureKpa },
    cycles = Seed.Cycles.Select(c => new { cycle = c, verdict = Sterilizer.Check(c) }),
});

app.MapGet("/api/dispatch", (string? site) =>
    site is not null && !Seed.Sites.Any(s => s.Id == site)
        ? Results.NotFound(new { error = "unknown site" })
        : Results.Ok(Dispatcher.Plan(site)));

app.MapGet("/api/improvement", () => new
{
    weeks = Seed.Weeks.Select(w => new { w, aiReviewRate = Math.Round(Improvement.AiReviewRate(w), 2) }),
    findings = Improvement.Review(Seed.Weeks),
});

app.UseDefaultFiles();
app.UseStaticFiles();
app.Run();

public partial class Program;
