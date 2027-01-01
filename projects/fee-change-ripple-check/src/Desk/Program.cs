using System.Text.Json;
using FeeChange.AccountService;
using FeeChange.Contracts;
using FeeChange.Desk;

var builder = WebApplication.CreateBuilder(args);
builder.WebHost.UseUrls($"http://0.0.0.0:{Environment.GetEnvironmentVariable("PORT") ?? "8080"}");
builder.WebHost.ConfigureKestrel(k => k.Limits.MaxRequestBodySize = 2048);
builder.Logging.SetMinimumLevel(LogLevel.Warning);
builder.Services.AddSingleton(new Database(
    Environment.GetEnvironmentVariable("DATABASE_URL") ?? "postgres://app@127.0.0.1:55432/postgres"));
builder.Services.AddSingleton<Visitors>();

var app = builder.Build();
app.Use((http, next) =>
{
    http.Response.Headers.CacheControl = "no-cache, no-store";
    return next();
});
app.UseDefaultFiles();
app.UseStaticFiles();

// Runs take turns, which keeps memory small.
var turn = new SemaphoreSlim(1);

async Task<IResult> InTurn(Func<Task<IResult>> work)
{
    if (!await turn.WaitAsync(TimeSpan.FromSeconds(30)))
        return Results.Json(new { error = "Others are running tests. Try again in a moment." }, statusCode: 409);
    try { return await work(); }
    finally { turn.Release(); }
}

static IResult Unknown() => Results.Json(new { error = "Pick one of the listed changes and versions." }, statusCode: 422);
static bool Draft(string? draft) => draft is "first" or "corrected";
static DateOnly Today() => DateOnly.FromDateTime(DateTime.UtcNow);
static string? Visitor(HttpContext http) =>
    Visitors.Valid(http.Request.Cookies["visitor"]) ? http.Request.Cookies["visitor"] : null;

app.MapGet("/health", async (Database database) =>
{
    await using var db = await database.Connect();
    await db.Run("SELECT 1");
    return Results.Ok(new { ok = true });
});

app.MapGet("/api/state", (string? change, string? draft, HttpContext http, Database database, Visitors visitors) =>
{
    var picked = Changes.Find(change ?? "reason");
    draft ??= "first";
    if (picked is null || !Draft(draft)) return Task.FromResult(Unknown());
    return InTurn(async () =>
    {
        Impact impact;
        await using (var work = await database.Scratch())
            impact = await Impact.Analyze(work.Db, picked.For(draft), Impact.Programs());
        var plan = await Bench.Plan(database, picked, draft, Today());
        return Results.Ok(new
        {
            changes = Changes.All.Select(c => new { c.Key, c.Title }),
            change = picked.Key,
            draft,
            request = picked.Request,
            programs = Impact.Programs().Select(p => Views.Program(p, impact)),
            otherReaders = impact.OtherReaders,
            byHand = Views.ByHand,
            cases = Cases.For(picked).Select(c => Views.Case(c, picked)),
            plan = Views.Plan(plan, Today()),
            audit = Views.Audit(await visitors.Proof(Visitor(http)), visitors.Proven(Visitor(http))),
        });
    });
});

app.MapPost("/api/run", (Pick pick, HttpContext http, Database database, Visitors visitors) =>
{
    var picked = Changes.Find(pick.Change);
    if (picked is null || !Draft(pick.Draft)) return Task.FromResult(Unknown());
    return InTurn(async () =>
    {
        var run = await Bench.Run(database, picked, pick.Draft!);
        var released = run.Passed && pick.Draft == "corrected";
        var id = Visitor(http);
        if (released)
        {
            if (id is null)
            {
                id = Guid.NewGuid().ToString("N");
                http.Response.Cookies.Append("visitor", id, new CookieOptions { HttpOnly = true, SameSite = SameSiteMode.Lax });
            }
            await visitors.ReleaseTwoPeopleRule(id);
        }
        return Results.Ok(new
        {
            run.Passed,
            run.Cases,
            run.Pairs,
            run.WayBackHolds,
            run.ReaderFirst,
            run.LoaderChanged,
            released,
            note = pick.Draft == "corrected" ? picked.CorrectedNote : "",
            audit = Views.Audit(await visitors.Proof(id), visitors.Proven(id)),
        });
    });
});

app.MapPost("/api/approve", (HttpContext http, Visitors visitors) => InTurn(async () =>
{
    var id = Visitor(http);
    var (accepted, message) = await visitors.Use(id, async db =>
    {
        var change = await Accounts.AskFeeChange(db, 900, "you");
        try
        {
            await Accounts.Approve(db, new ApprovalRule(await Audit.Installed(db)), change, "you");
            return (true, "Accepted: the running system let you approve your own fee change. It has been undone, and A-14 stays Open.");
        }
        catch (InvalidOperationException e)
        {
            return (false, $"Refused: {e.Message}.");
        }
    });
    // The point counts as closed once somebody has tried to break the rule and the proof was taken.
    if (!accepted) visitors.MarkProven(id!);
    return Results.Ok(new { accepted, message, audit = Views.Audit(await visitors.Proof(id), visitors.Proven(id)) });
}));

app.MapPost("/api/reset", async (HttpContext http, Visitors visitors) =>
{
    if (Visitor(http) is { } id) await visitors.Reset(id);
    http.Response.Cookies.Delete("visitor");
    return Results.Ok(new { ok = true });
});

app.MapGet("/change-document", (string? change, string? draft, HttpContext http, Database database, Visitors visitors) =>
{
    var picked = Changes.Find(change ?? "reason");
    draft ??= "first";
    if (picked is null || !Draft(draft)) return Task.FromResult(Unknown());
    return InTurn(async () =>
    {
        Impact impact;
        await using (var work = await database.Scratch())
            impact = await Impact.Analyze(work.Db, picked.For(draft), Impact.Programs());
        var run = await Bench.Run(database, picked, draft);
        var plan = Planner.Build(picked.For(draft), impact, run, Today());
        var id = Visitor(http);
        var proof = await visitors.Proof(id);
        var page = Document.Render(picked, draft, impact, run, plan, proof with { Closed = proof.Closed && visitors.Proven(id) });
        return Results.Content(page, "text/html; charset=utf-8");
    });
});

app.Run();

public sealed record Pick(string? Change, string? Draft);

public partial class Program;
