using HandoffDesk.Api;

var builder = WebApplication.CreateBuilder(args);
var sql = builder.Configuration["HANDOFF_SQL"];
if (string.IsNullOrWhiteSpace(sql)) builder.Services.AddSingleton<IStore, MemoryStore>();
else builder.Services.AddSingleton<IStore>(new SqlStore(sql));
builder.Services.AddSingleton<Desk>();
builder.Services.AddSingleton(new HttpClient { Timeout = TimeSpan.FromSeconds(20) });

var app = builder.Build();
if (app.Services.GetRequiredService<IStore>() is SqlStore db)
{
    await db.Migrate();
    if ((await db.Load()).Students.Count == 0) await db.Reset();
}

app.UseDefaultFiles();
app.UseStaticFiles();

app.MapGet("/health", () => Results.Ok(new { status = "ok" }));
app.MapGet("/api/board", async (IStore store) => Desk.Board(await store.Load()));

app.MapGet("/api/students/{id}", async (string id, IStore store) =>
{
    var state = await store.Load();
    return state.Students.Any(s => s.Id == id)
        ? Results.Ok(new { log = await store.Log(id) })
        : Results.NotFound(new { detail = "unknown student" });
});

app.MapPost("/api/students/{id}/replay", async (string id, IStore store, Desk desk) =>
    (await store.Load()).Students.Any(s => s.Id == id)
        ? Results.Ok(await desk.Replay([id]))
        : Results.NotFound(new { detail = "unknown student" }));

app.MapPost("/api/causes/{code}/fix", async (string code, IStore store) =>
{
    if (!Catalog.Causes.Any(c => c.Code == code && c.Fix is not null)) return Results.NotFound(new { detail = "no fix for this cause" });
    await store.ApplyFix(code);
    return Results.Ok(new { ok = true });
});

app.MapPost("/api/causes/{code}/replay", async (string code, IStore store, Desk desk) =>
{
    if (!Catalog.Causes.Any(c => c.Code == code)) return Results.NotFound(new { detail = "unknown cause" });
    var ids = (await store.Load()).Failures.Where(f => f.Cause == code).Select(f => f.StudentId).ToList();
    return Results.Ok(await desk.Replay(ids));
});

app.MapPost("/api/draft", async (HttpContext ctx, IStore store, HttpClient http, IConfiguration config) =>
{
    var visitor = ctx.Request.Headers["x-visitor-id"].ToString();
    return await Drafts.Write(await store.Load(), http, config["LLM_GATEWAY_URL"], visitor.Length is > 0 and <= 40 ? visitor : "anon");
});

app.MapGet("/api/review", async (IStore store) => new { text = Desk.Review(await store.Load()) });

app.MapPost("/api/decision", async (Decision body, IStore store) =>
{
    var reason = (body.Reason ?? "").Trim();
    if (!Catalog.Options.Any(o => o.Code == body.Option) || reason.Length is 0 or > 400)
        return Results.UnprocessableEntity(new { detail = "pick an option and give a reason of up to 400 characters" });
    await store.Decide(new Decision(body.Option, reason));
    return Results.Ok(new { ok = true });
});

app.MapPost("/api/reset", async (IStore store) =>
{
    await store.Reset();
    return Results.Ok(new { ok = true });
});

app.Run();

public partial class Program;
