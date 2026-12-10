using System.Globalization;
using System.Threading.RateLimiting;
using NotePicker.Api;

var builder = WebApplication.CreateBuilder(args);
var config = builder.Configuration;
builder.WebHost.ConfigureKestrel(k => { k.AddServerHeader = false; k.Limits.MaxRequestBodySize = 8 * 1024; });

var sql = config.GetConnectionString("Sql");
builder.Services.AddSingleton<IStore>(_ => string.IsNullOrEmpty(sql) ? new MemoryStore() : new SqlStore(sql));
builder.Services.AddHttpClient<Writer>(c => c.Timeout = TimeSpan.FromSeconds(config.GetValue("LLM_TIMEOUT", 45)));
// One global window: the model behind /api/draft is shared and small.
builder.Services.AddRateLimiter(o =>
{
    o.RejectionStatusCode = StatusCodes.Status429TooManyRequests;
    o.AddPolicy("draft", _ => RateLimitPartition.GetFixedWindowLimiter("draft",
        _ => new FixedWindowRateLimiterOptions { PermitLimit = 30, Window = TimeSpan.FromMinutes(1) }));
});

var app = builder.Build();
if (!string.IsNullOrEmpty(sql)) await DbBootstrap.Apply(sql);

app.Use(async (ctx, next) =>
{
    ctx.Response.Headers.XContentTypeOptions = "nosniff";
    ctx.Response.Headers.ContentSecurityPolicy = "default-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'self'";
    await next(ctx);
});
app.UseRateLimiter();
app.UseDefaultFiles();
app.UseStaticFiles();

app.MapGet("/health", (IStore store) => new { status = "ok", store = store.Kind });

app.MapGet("/api/week", async (IStore store, int? capacity, string? passed, CancellationToken ct) =>
{
    var now = DateTime.UtcNow;
    var week = $"{ISOWeek.GetYear(now)}-W{ISOWeek.GetWeekOfYear(now):00}";
    var skip = (passed ?? "").Split(',', StringSplitOptions.RemoveEmptyEntries)
        .Select(s => int.TryParse(s, out var id) ? id : 0).ToHashSet();
    var plan = Week.Plan(await store.Rank(ct), await store.BlockedAccounts(ct), Math.Clamp(capacity ?? 6, 1, 20), week, skip);
    return new { week, store = store.Kind, holdOutPercent = Week.HoldOutPercent, plan.Send, plan.HoldBack, plan.Blocked, plan.Waiting };
});

app.MapPost("/api/draft/{id:int}", async (int id, HttpRequest request, IStore store, Writer writer, CancellationToken ct) =>
    await store.Find(id, ct) is not { } a ? Results.NotFound()
    : Eligibility.BlockReason(a) is { } reason ? Results.Conflict(new { error = reason })
    : Results.Ok(await writer.Write(a, request.Headers["X-Forwarded-For"].ToString().Split(',')[0], ct))).RequireRateLimiting("draft");

app.MapPost("/api/approve/{id:int}", async (int id, Approval body, IStore store, CancellationToken ct) =>
{
    if (await store.Find(id, ct) is not { } a) return Results.NotFound();
    if (Eligibility.BlockReason(a) is { } reason) return Results.Conflict(new { error = reason });
    var problems = Letter.Check(a, body.Text ?? "");
    return Results.Ok(new { queued = problems.Count == 0, problems });
});

app.MapGet("/api/results", async (IStore store, CancellationToken ct) => (await store.History(ct)).Select(Lift.Measure));

app.Run();

public record Approval(string? Text);

public partial class Program;
