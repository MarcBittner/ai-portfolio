using System.Text.Json;
using Microsoft.EntityFrameworkCore;
using ReleaseGate.Api;

var builder = WebApplication.CreateBuilder(args);
builder.Services.ConfigureHttpJsonOptions(o => o.SerializerOptions.PropertyNamingPolicy = JsonNamingPolicy.SnakeCaseLower);
builder.Services.AddDbContext<ReviewDb>(o => o.UseSqlite(builder.Configuration["REVIEWS_DB"] ?? "Data Source=reviews.db"));
var app = builder.Build();
using (var scope = app.Services.CreateScope()) scope.ServiceProvider.GetRequiredService<ReviewDb>().Database.EnsureCreated();
var gateway = new Gateway(new HttpClient { Timeout = TimeSpan.FromSeconds(100) }, Environment.GetEnvironmentVariable("LLM_GATEWAY_URL"));

app.UseDefaultFiles();
app.UseStaticFiles();

app.MapGet("/health", () => Results.Ok(new { status = "ok", cases = Core.Spec.Cases.Count, rules = Core.Spec.Rules.Count }));

app.MapGet("/api/config", () => new
{
    title = Core.Spec.Title, tagline = Core.Spec.Tagline, intro = Core.Spec.Intro, guided = Core.Spec.Guided,
    llm_gateway = gateway.Configured, baseline = Evaluate.BaselineOverall(),
});

app.MapGet("/api/cases", () => Core.Spec.Cases.Select(c => new { c.Id, c.Title, c.Facts }));
app.MapGet("/api/rules", () => Core.Spec.Rules);
app.MapGet("/api/eval", () =>
{
    var r = Evaluate.Run();
    return new { overall = r.Overall, per_class = r.PerClass, rows = r.Rows, baseline = Evaluate.BaselineOverall() };
});

app.MapPost("/api/check", async Task<IResult> (CheckIn body, HttpContext ctx, ReviewDb db) =>
{
    Dictionary<string, JsonElement> facts;
    string title;
    if (!string.IsNullOrEmpty(body.CaseId))
    {
        var c = Core.Spec.Cases.FirstOrDefault(x => x.Id == body.CaseId);
        if (c is null) return Results.NotFound(new { detail = "unknown case" });
        (facts, title) = (c.Facts, c.Title);
    }
    else if (body.Facts is not null) (facts, title) = (body.Facts, "Custom input");
    else return Results.UnprocessableEntity(new { detail = "case_id or facts required" });

    var res = Core.Check(facts);
    var saved = await Store.TrySave(db, title, res);
    var o = new Dictionary<string, object?>
    {
        ["verdict"] = res.Verdict, ["results"] = res.Results, ["failed"] = res.Failed, ["unknown"] = res.Unknown,
        ["facts"] = facts, ["title"] = title, ["recorded"] = saved,
        ["narrative"] = new { source = "offline", text = Core.OfflineNarrative(res) },
    };
    if (body.Engine == "llm")
    {
        var visitor = ctx.Request.Headers["x-forwarded-for"].ToString().Split(',')[0].Trim();
        o["llm"] = await Explain.Run(res, title, (s, p) => gateway.Chat(s, p, visitor, ctx.RequestAborted));
    }
    return Results.Ok(o);
});

app.MapGet("/api/reviews", (ReviewDb db) => Store.Latest(db));

app.Run();

public record CheckIn(string? CaseId, Dictionary<string, JsonElement>? Facts, string Engine = "offline");

public partial class Program;
