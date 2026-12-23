using Npgsql;
using SettlementDesk;

var builder = WebApplication.CreateBuilder(args);
var url = Environment.GetEnvironmentVariable("DATABASE_URL")
    ?? throw new InvalidOperationException("DATABASE_URL is required");
builder.Services.AddSingleton(NpgsqlDataSource.Create(Db.ConnectionString(url)));
builder.Services.AddSingleton<SimulatedMarket>();
builder.Services.AddSingleton<Store>();
builder.WebHost.UseUrls($"http://0.0.0.0:{Environment.GetEnvironmentVariable("PORT") ?? "8080"}");
builder.WebHost.ConfigureKestrel(o => o.Limits.MaxRequestBodySize = 16 * 1024);

var app = builder.Build();
var store = app.Services.GetRequiredService<Store>();
await store.Reset();

// Visitors share one database, so writes run one at a time.
var writes = new SemaphoreSlim(1);
app.Use(async (ctx, next) =>
{
    if (HttpMethods.IsGet(ctx.Request.Method)) { await next(); return; }
    await writes.WaitAsync();
    try { await next(); }
    finally { writes.Release(); }
});
app.UseDefaultFiles();
app.UseStaticFiles();

static IResult Problem(int status, string message) => Results.Json(new { error = message }, statusCode: status);

app.MapGet("/health", async () =>
{
    await using var c = await store.Open();
    await c.Exec("select 1");
    return Results.Ok(new { status = "ok" });
});

app.MapPost("/api/reset", async () => { await store.Reset(); return Results.Ok(new { ok = true }); });

app.MapGet("/api/enrollment", async () =>
{
    await using var c = await store.Open();
    return Results.Ok(new { programs = await Store.Programs(c), sites = await Store.Sites(c), enrollments = await Store.Enrollments(c) });
});

async Task<(Site, ProgramRule, IReadOnlyList<Check>)?> Evaluate(NpgsqlConnection c, int siteId, string? program, int? committedKw)
{
    var site = (await Store.Sites(c)).SingleOrDefault(s => s.Id == siteId);
    var rule = (await Store.Programs(c)).SingleOrDefault(p => p.Code == program);
    if (site is null || rule is null) return null;
    var elsewhere = (await Store.Enrollments(c)).Where(e => e.SiteId == siteId && e.Program != rule.Code).Sum(e => e.CommittedKw);
    return (site, rule, Eligibility.Evaluate(site, rule, committedKw ?? site.TestedKw, elsewhere));
}

app.MapGet("/api/sites/{id:int}/check", async (int id, string program, int? committedKw) =>
{
    await using var c = await store.Open();
    var found = await Evaluate(c, id, program, committedKw);
    return found is var (_, _, checks) ? Results.Ok(new { eligible = checks.All(x => x.Passed), checks }) : Problem(404, "Unknown site or program.");
});

app.MapPost("/api/sites/{id:int}/permit", async (int id) =>
{
    await using var c = await store.Open();
    return await c.Exec("update sites set emergency_permit = true where id = $1 and resource = 'generator'", id) == 1
        ? Results.Ok(new { ok = true })
        : Problem(404, "Only a generator takes an emergency run permit.");
});

app.MapPost("/api/enrollments", async (EnrollRequest req, SimulatedMarket market) =>
{
    await using var c = await store.Open();
    if (req.CommittedKw is <= 0 or > 100_000) return Problem(422, "Committed kW must be a positive number.");
    var found = await Evaluate(c, req.SiteId, req.Program, req.CommittedKw);
    if (found is not var (site, rule, checks)) return Problem(404, "Unknown site or program.");
    var failed = checks.Where(x => !x.Passed).Select(x => x.Rule).ToList();
    if (failed.Count > 0) return Problem(422, $"Not eligible: {string.Join(", ", failed)}.");

    var existing = (await Store.Enrollments(c)).SingleOrDefault(e => e.SiteId == site.Id && e.Program == rule.Code);
    if (existing?.Status == "accepted") return Problem(409, $"Already registered as {existing.Reference}.");
    if (existing is not null && existing.CommittedKw != req.CommittedKw)
        return Problem(409, $"A request for {existing.CommittedKw} kW is waiting on the market. Retry with that amount.");

    var key = $"site-{site.Id}:{rule.Code}";
    await c.Exec("insert into enrollments values ($1,$2,'pending',$3,$4,null,$5) on conflict do nothing", site.Id, rule.Code, req.CommittedKw, key, Store.DeclarationDay);
    var reference = market.Register(key);
    if (reference is null)
        return Problem(424, "The market system timed out. The request is kept as pending. Submit again: the same request key cannot register the site twice.");
    await c.Exec("update enrollments set status = 'accepted', market_reference = $3 where site_id = $1 and program_code = $2", site.Id, rule.Code, reference);
    return Results.Ok(new { reference });
});

app.MapGet("/api/availability", async (string? program) =>
{
    await using var c = await store.Open();
    var code = program ?? "PJM-CAP";
    var sent = await c.Query("select market_reference,(select count(*) from declarations where program_code = $1 and day = $2) from declarations where program_code = $1 and day = $2 order by id desc limit 1",
        r => new { reference = r.GetString(0), count = r.GetInt64(1) }, code, Store.DeclarationDay);
    return Results.Ok(new
    {
        program = code,
        day = Store.DeclarationDay,
        positions = await Store.Availability(c, code, Store.DeclarationDay),
        declaration = sent.FirstOrDefault(),
    });
});

app.MapPost("/api/outages", async (OutageRequest req) =>
{
    await using var c = await store.Open();
    var site = (await Store.Sites(c)).SingleOrDefault(s => s.Id == req.SiteId);
    var reason = req.Reason?.Trim() ?? "";
    if (site is null) return Problem(404, "Unknown site.");
    if (req.Kw <= 0 || req.Kw > site.NameplateKw) return Problem(422, $"Outage must be 1 to {site.NameplateKw} kW.");
    if (reason.Length is 0 or > 80) return Problem(422, "Give a reason of up to 80 characters.");
    if ((await c.Query("select 1 from outages", _ => 1)).Count >= 20) return Problem(409, "Outage limit reached. Press Reset sample data.");
    await c.Exec("insert into outages (site_id,day,kw,reason) values ($1,$2,$3,$4)", site.Id, Store.DeclarationDay, req.Kw, reason);
    return Results.Ok(new { ok = true });
});

app.MapPost("/api/declarations", async (DeclareRequest req) =>
{
    await using var c = await store.Open();
    await using var tx = await c.BeginTransactionAsync();
    if ((await Store.Availability(c, req.Program ?? "", Store.DeclarationDay)).Count == 0)
        return Problem(422, "No registered sites in this program.");
    var reference = await store.Declare(c, req.Program!);
    await tx.CommitAsync();
    return Results.Ok(new { reference });
});

app.MapGet("/api/settlement", async () => Results.Ok(await store.Latest(1)));
app.MapPost("/api/settlement/run", async () => Results.Ok(new { run = await store.Run(1) }));

app.MapPost("/api/meter-readings", async (HttpRequest http) =>
{
    var text = await new StreamReader(http.Body).ReadToEndAsync();
    await using var c = await store.Open();
    var meters = (await Store.Sites(c)).ToDictionary(s => s.MeterId, s => s.Id);
    var (rows, rejected) = MeterCsv.Parse(text, meters.Keys.ToHashSet());
    if (rows.Count == 0 || rejected.Count > 0)
        return Problem(422, rejected.Count > 0 ? $"Nothing was loaded. {string.Join("; ", rejected.Take(5))}" : "No readings in the file.");
    await using var tx = await c.BeginTransactionAsync();
    foreach (var r in rows)
        await c.Exec("insert into meter_intervals values ($1,$2,$3) on conflict (site_id,starts_at) do update set kw = excluded.kw",
            meters[r.MeterId], r.StartsAt, r.Kw);
    await tx.CommitAsync();
    return Results.Ok(new { loaded = rows.Count });
});

app.Run();

public record EnrollRequest(int SiteId, string Program, int CommittedKw);
public record OutageRequest(int SiteId, int Kw, string Reason);
public record DeclareRequest(string Program);
public partial class Program;
