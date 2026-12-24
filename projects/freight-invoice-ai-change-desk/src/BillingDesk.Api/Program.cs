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
builder.Services.AddSingleton<Desks>();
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

app.MapGet("/api/work", (HttpContext ctx, Desks desks, BillingDb db) =>
{
    var desk = desks.For(ctx);
    return Results.Ok(new
    {
        items = Work.Items.Select(i => new { i.Id, i.Title, i.Request, status = desk.Status(i.Id), source = Work.Versions.ToDictionary(v => v, v => Work.Source(i, v)) }),
        files = desk.Files(),
        database = db.Database.IsSqlServer() ? "SQL Server" : "SQLite",
    });
});

app.MapPost("/api/work/{id}/checks", (string id, string version, BillingDb db) =>
    Find(id) is { } item && Work.Versions.Contains(version) ? Results.Ok(Work.Execute(item, version, db)) : Missing());

app.MapPost("/api/work/{id}/review", async (string id, Pack pack, HttpContext ctx, BillingDb db, Desks desks, HttpClient http, IConfiguration config) =>
{
    if (Find(id) is not { } item) return Missing();
    var visitor = ctx.Request.Headers["x-visitor-id"].ToString();
    return Results.Ok(await Reviewer.Ask(item, Attached(desks.For(ctx), pack.Files), Work.Execute(item, "draft", db), http,
        config["LLM_GATEWAY_URL"], visitor.Length is > 0 and <= 40 ? visitor : "anon"));
});

app.MapGet("/api/work/{id}/skill", (string id, string? files, HttpContext ctx, Desks desks) =>
    Find(id) is { } item ? Results.Text(Knowledge.Skill(item, Attached(desks.For(ctx), files?.Split(','))), "text/markdown") : Missing());

app.MapPost("/api/work/{id}/approve", (string id, string version, HttpContext ctx, BillingDb db, Desks desks) =>
{
    if (Find(id) is not { } item || !Work.Versions.Contains(version)) return Missing();
    var run = Work.Execute(item, version, db);
    if (!run.Passed) return Results.Conflict(new { detail = $"Cannot approve: {run.Checks.Count(c => !c.Passed)} check(s) fail on the {Work.Label(version)}." });
    var desk = desks.For(ctx);
    desk.Approve(item, version, run);
    return Results.Ok(new { status = desk.Status(id) });
});

app.MapPost("/api/work/{id}/send-back", (string id, HttpContext ctx, Desks desks) =>
{
    if (Find(id) is null) return Missing();
    var desk = desks.For(ctx);
    var message = desk.SendBack(id) ? "Sent back to the AI tool." : "Already approved. Press Reset demo to start again.";
    return Results.Ok(new { status = desk.Status(id), message });
});

app.MapPost("/api/reset", (HttpContext ctx, Desks desks) => { desks.For(ctx).Reset(); return Results.Ok(new { ok = true }); });

app.Run();

static WorkItem? Find(string id) => Work.Items.FirstOrDefault(i => i.Id == id);
static IResult Missing() => Results.NotFound(new { detail = "unknown work item or version" });
static IReadOnlyList<KnowledgeFile> Attached(Desk desk, IReadOnlyList<string>? names) =>
    [.. desk.Files().Where(f => names?.Contains(f.Name) == true)];

public sealed record Pack(IReadOnlyList<string>? Files);
public partial class Program;
