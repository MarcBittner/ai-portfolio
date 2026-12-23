using BillingDesk.Api;
using Microsoft.Data.Sqlite;
using Microsoft.EntityFrameworkCore;

var builder = WebApplication.CreateBuilder(args);
var sqlServer = builder.Configuration["BILLING_SQL"];
var memory = new SqliteConnection($"Data Source=billing-{Guid.NewGuid():N};Mode=Memory;Cache=Shared");
if (string.IsNullOrWhiteSpace(sqlServer))
{
    memory.Open();
    builder.Services.AddDbContext<BillingDb>(o => o.UseSqlite(memory.ConnectionString));
}
else builder.Services.AddDbContext<BillingDb>(o => o.UseSqlServer(sqlServer));
builder.Services.AddSingleton<Desk>();
builder.Services.AddSingleton(new HttpClient { Timeout = TimeSpan.FromSeconds(60) });

var app = builder.Build();
using (var scope = app.Services.CreateScope())
{
    var db = scope.ServiceProvider.GetRequiredService<BillingDb>();
    await db.Database.EnsureCreatedAsync();
    if (!await db.Invoices.AnyAsync())
    {
        db.Invoices.AddRange(Seed.Invoices());
        await db.SaveChangesAsync();
    }
}

app.UseDefaultFiles();
app.UseStaticFiles();

app.MapGet("/health", () => Results.Ok(new { status = "ok" }));

app.MapGet("/api/work", (Desk desk, BillingDb db) => Results.Ok(new
{
    items = Work.Items.Select(i => new { i.Id, i.Title, i.Request, status = desk.Status(i.Id), source = Work.Versions.ToDictionary(v => v, v => Work.Source(i, v)) }),
    files = desk.Files(),
    database = db.Database.IsSqlServer() ? "SQL Server" : "SQLite",
}));

app.MapPost("/api/work/{id}/checks", (string id, string version, BillingDb db) =>
    Find(id) is { } item && Work.Versions.Contains(version) ? Results.Ok(Work.Execute(item, version, db)) : Missing());

app.MapPost("/api/work/{id}/review", async (string id, Pack pack, HttpContext ctx, BillingDb db, Desk desk, HttpClient http, IConfiguration config) =>
{
    if (Find(id) is not { } item) return Missing();
    var visitor = ctx.Request.Headers["x-visitor-id"].ToString();
    return Results.Ok(await Reviewer.Ask(item, Attached(desk, pack.Files), Work.Execute(item, "draft", db), http,
        config["LLM_GATEWAY_URL"], visitor.Length is > 0 and <= 40 ? visitor : "anon"));
});

app.MapGet("/api/work/{id}/skill", (string id, string? files, Desk desk) =>
    Find(id) is { } item ? Results.Text(Knowledge.Skill(item, Attached(desk, files?.Split(','))), "text/markdown") : Missing());

app.MapPost("/api/work/{id}/approve", (string id, string version, BillingDb db, Desk desk) =>
{
    if (Find(id) is not { } item || !Work.Versions.Contains(version)) return Missing();
    var run = Work.Execute(item, version, db);
    if (!run.Passed) return Results.Conflict(new { detail = $"Cannot approve: {run.Checks.Count(c => !c.Passed)} check(s) fail on the {version} version." });
    desk.Approve(item, version, run);
    return Results.Ok(new { status = desk.Status(id) });
});

app.MapPost("/api/work/{id}/send-back", (string id, Desk desk) =>
{
    if (Find(id) is null) return Missing();
    desk.SendBack(id);
    return Results.Ok(new { status = desk.Status(id) });
});

app.MapPost("/api/reset", (Desk desk) => { desk.Reset(); return Results.Ok(new { ok = true }); });

app.Run();

static WorkItem? Find(string id) => Work.Items.FirstOrDefault(i => i.Id == id);
static IResult Missing() => Results.NotFound(new { detail = "unknown work item or version" });
static IReadOnlyList<KnowledgeFile> Attached(Desk desk, IReadOnlyList<string>? names) =>
    [.. desk.Files().Where(f => names?.Contains(f.Name) == true)];

public sealed record Pack(IReadOnlyList<string>? Files);
public partial class Program;
