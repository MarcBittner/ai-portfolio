using System.Diagnostics;
using System.Text.Json;
using CaseService;

var builder = WebApplication.CreateBuilder(args);
builder.WebHost.ConfigureKestrel(k => k.Limits.MaxRequestBodySize = 16 * 1024);
builder.Services.AddSingleton(sp => new Store(sp.GetRequiredService<IConfiguration>()["DbPath"]
    ?? Path.Combine(Path.GetTempPath(), "cases.db")));
builder.Services.AddSingleton<LegacyCaseSystem>();
builder.Services.AddHostedService<Notifier>();
var app = builder.Build();

app.Use(async (ctx, next) =>
{
    var traceId = Activity.Current?.TraceId.ToString() ?? ctx.TraceIdentifier;
    ctx.Response.Headers["X-Trace-Id"] = traceId;
    ctx.Items["trace"] = traceId;
    try { await next(); }
    catch (ApiError e) { await Problem(ctx, e, traceId); }
    catch (BadHttpRequestException e)
    {
        await Problem(ctx, new ApiError(e.StatusCode, "MALFORMED_REQUEST", "The request body could not be read."), traceId);
    }
    catch (Exception e)
    {
        app.Logger.LogError(e, "Unhandled error {TraceId}", traceId);
        await Problem(ctx, new ApiError(500, "INTERNAL_ERROR", "Something failed on our side. Quote the trace id."), traceId);
    }
});
app.UseDefaultFiles();
app.UseStaticFiles();

app.MapGet("/health", (Store store) =>
{
    using var db = store.Open();
    Store.Query(db, null, "SELECT 1");
    return Results.Ok(new { status = "ok" });
});

var api = app.MapGroup("/api/v1");

api.MapGet("/users", () => Users.All);

api.MapGet("/cases", (HttpContext ctx, Store store) =>
{
    var user = Caller(ctx);
    using var db = store.Open();
    return Store.Query(db, null, "SELECT * FROM cases ORDER BY id").Select(Store.Map)
        .Where(c => user.Role != "agent" || c.Assignee == user.Id);
});

api.MapGet("/cases/{key}", async (string key, HttpContext ctx, Store store, LegacyCaseSystem legacy) =>
{
    var user = Caller(ctx);
    using var db = store.Open();
    var c = Allowed(db, ctx, user, "case.read", key, Rules.RequireRead);
    var old = await legacy.Fetch(c.LegacyCaseId, ctx.Request.Headers["X-Simulate-Legacy"], ctx.RequestAborted);
    var activities = Store.Query(db, null, "SELECT id, at, actor, type, summary FROM activities WHERE case_id=$0 ORDER BY id DESC LIMIT 20", c.Id);
    ctx.Response.Headers.ETag = Tag(c.Version);
    return Results.Ok(new
    {
        record = c,
        nextStage = Rules.Stages.ElementAtOrDefault(Array.IndexOf(Rules.Stages, c.Stage) + 1),
        activities,
        legacy = old,
    });
});

api.MapPost("/cases/{key}/activities", (string key, ActivityRequest body, HttpContext ctx, Store store) =>
{
    var user = Caller(ctx);
    var idem = IdempotencyKey(ctx);
    var errors = new List<FieldError>();
    if (body.Type is not ("call" or "note" or "document")) errors.Add(new("INVALID", "type", "Use call, note or document."));
    if (string.IsNullOrWhiteSpace(body.Summary) || body.Summary.Length > 300) errors.Add(new("INVALID", "summary", "Give 1 to 300 characters."));
    if (errors.Count > 0) throw new ApiError(400, "VALIDATION_FAILED", "The request is not valid.", [.. errors]);
    using (var check = store.Open()) Allowed(check, ctx, user, "activity.add", key, Rules.RequireWrite);
    return Send(ctx, store.Once(user, idem, $"activity|{key}|{JsonSerializer.Serialize(body, Store.Json)}", "activity.add", Trace(ctx), (db, tx) =>
    {
        var c = Store.Find(db, tx, key);
        Rules.RequireWrite(user, c);
        Store.Exec(db, tx, "INSERT INTO activities(case_id,at,actor,type,summary) VALUES($0,$1,$2,$3,$4)", c.Id, Store.Now(), user.Id, body.Type, body.Summary.Trim());
        var id = (long)Store.Query(db, tx, "SELECT last_insert_rowid() AS id")[0]["id"]!;
        Store.Audit(db, tx, user.Id, "activity.add", c.Id, "allowed", $"{body.Type}: activity {id}", Trace(ctx));
        return new Reply(201, JsonSerializer.Serialize(new { activityId = id, caseId = c.Id, body.Type }, Store.Json));
    }));
});

// The phone system knows only the legacy CaseID, and may deliver the same event more than once.
api.MapPost("/telephony/call-events", (CallEvent body, HttpContext ctx, Store store) =>
{
    var user = Caller(ctx);
    if (string.IsNullOrWhiteSpace(body.CallId) || body.CallId.Length > 64 || body.DurationSeconds is < 0 or > 86400)
        throw new ApiError(400, "VALIDATION_FAILED", "The request is not valid.",
            new FieldError("INVALID", "callId", "Give a callId of up to 64 characters and a duration of 0 to 86400 seconds."));
    var key = body.LegacyCaseId.ToString();
    using var db = store.Open();
    using var tx = db.BeginTransaction(deferred: false);
    var c = Store.Find(db, tx, key);
    Rules.RequireWrite(user, c);
    var added = Store.Exec(db, tx, "INSERT OR IGNORE INTO activities(case_id,at,actor,type,summary,external_id) VALUES($0,$1,$2,'call',$3,$4)",
        c.Id, Store.Now(), user.Id, $"Phone call, {body.DurationSeconds} seconds", body.CallId);
    var row = Store.Query(db, tx, "SELECT id, case_id FROM activities WHERE external_id=$0", body.CallId)[0];
    if ((string)row["case_id"]! != c.Id)
        throw new ApiError(422, "CALL_ID_REUSED", "This callId is already recorded on another case.");
    Store.Audit(db, tx, user.Id, "call.received", c.Id, added == 1 ? "allowed" : "replayed", $"call {body.CallId}", Trace(ctx));
    tx.Commit();
    if (added == 0) ctx.Response.Headers["Idempotent-Replayed"] = "true";
    return Results.Json(new { activityId = row["id"], caseId = c.Id, legacyCaseId = c.LegacyCaseId }, statusCode: added == 1 ? 201 : 200);
});

api.MapPatch("/cases/{key}", (string key, CasePatch body, HttpContext ctx, Store store) =>
{
    var user = Caller(ctx);
    var expected = IfMatch(ctx);
    using var db = store.Open();
    Allowed(db, ctx, user, "case.update", key, Rules.RequireWrite);
    using var tx = db.BeginTransaction(deferred: false);
    var c = Store.Find(db, tx, key);
    Rules.RequireWrite(user, c);
    CheckVersion(c, expected);
    if (body.UnfiledReturns is < 0 or > 50)
        throw new ApiError(400, "VALIDATION_FAILED", "The request is not valid.", new FieldError("INVALID", "unfiledReturns", "Use 0 to 50."));
    var changed = c with
    {
        PoaSigned = body.PoaSigned ?? c.PoaSigned,
        FinancialsReceived = body.FinancialsReceived ?? c.FinancialsReceived,
        UnfiledReturns = body.UnfiledReturns ?? c.UnfiledReturns,
    };
    if (body.Stage is not null)
    {
        try { Rules.CheckStageChange(user, changed, body.Stage); }
        catch (ApiError e)
        {
            tx.Rollback();
            Store.Audit(db, null, user.Id, "case.update", c.Id, "rejected", string.Join(", ", e.Errors.Select(x => x.Code)), Trace(ctx));
            throw;
        }
        changed = changed with { Stage = body.Stage };
    }
    Save(db, tx, changed, expected);
    Store.Audit(db, tx, user.Id, "case.update", c.Id, "allowed", JsonSerializer.Serialize(body, Patch.Json), Trace(ctx));
    tx.Commit();
    ctx.Response.Headers.ETag = Tag(expected + 1);
    return Results.Ok(changed with { Version = expected + 1 });
});

api.MapPut("/cases/{key}/assignment", (string key, AssignmentRequest body, HttpContext ctx, Store store) =>
{
    var user = Caller(ctx);
    var expected = IfMatch(ctx);
    using var db = store.Open();
    var seen = Store.Find(db, null, key);
    if (user.Role != "manager")
    {
        Store.Audit(db, null, user.Id, "case.assign", seen.Id, "rejected", "MANAGER_ONLY", Trace(ctx));
        throw new ApiError(403, "MANAGER_ONLY", "Only a manager can assign cases.");
    }
    var target = Users.Find(body.Assignee);
    if (target is not { Role: "agent" })
        throw new ApiError(400, "VALIDATION_FAILED", "The request is not valid.", new FieldError("INVALID", "assignee", "Choose an agent."));
    using var tx = db.BeginTransaction(deferred: false);
    var c = Store.Find(db, tx, key);
    CheckVersion(c, expected);
    Save(db, tx, c with { Assignee = target.Id }, expected);
    var failures = ctx.Request.Headers["X-Simulate-Notify"].ToString() switch { "fail-twice" => 2, "down" => Notifier.MaxAttempts, _ => 0 };
    Store.Exec(db, tx, "INSERT INTO outbox(case_id,recipient,message,status,attempts,failures_left,next_at) VALUES($0,$1,$2,'pending',0,$3,0)",
        c.Id, target.Id, $"{c.Id} ({c.Client}) is now assigned to you.", failures);
    Store.Audit(db, tx, user.Id, "case.assign", c.Id, "allowed", $"{c.Assignee} to {target.Id}", Trace(ctx));
    tx.Commit();
    ctx.Response.Headers.ETag = Tag(expected + 1);
    return Results.Ok(c with { Assignee = target.Id, Version = expected + 1 });
});

api.MapGet("/notifications", (HttpContext ctx, Store store) =>
{
    var user = Caller(ctx);
    using var db = store.Open();
    return Store.Query(db, null, "SELECT id, case_id AS caseId, recipient, message, status, attempts, last_error AS lastError FROM outbox ORDER BY id DESC LIMIT 20")
        .Where(n => user.Role != "agent" || (string)n["recipient"]! == user.Id);
});

api.MapPost("/notifications/{id:long}/redeliver", (long id, HttpContext ctx, Store store) =>
{
    var user = Caller(ctx);
    if (user.Role != "manager") throw new ApiError(403, "MANAGER_ONLY", "Only a manager can redeliver a failed notification.");
    using var db = store.Open();
    using var tx = db.BeginTransaction(deferred: false);
    if (Store.Exec(db, tx, "UPDATE outbox SET status='pending', attempts=0, failures_left=0, next_at=0 WHERE id=$0 AND status='dead'", id) == 0)
        throw new ApiError(409, "NOT_DEAD_LETTERED", "Only a notification that gave up can be redelivered.");
    Store.Audit(db, tx, user.Id, "notification.redeliver", null, "allowed", $"notification {id}", Trace(ctx));
    tx.Commit();
    return Results.Accepted();
});

api.MapGet("/audit", (HttpContext ctx, Store store) =>
{
    var user = Caller(ctx);
    if (user.Role == "agent") throw new ApiError(403, "AUDIT_RESTRICTED", "Only managers and auditors can read the audit trail.");
    using var db = store.Open();
    return Store.Query(db, null, "SELECT id, at, actor, action, case_id AS caseId, outcome, detail, trace_id AS traceId FROM audit ORDER BY id DESC LIMIT 50");
});

api.MapPost("/demo/reset", (Store store) =>
{
    store.Seed();
    return Results.NoContent();
});

app.Run();

static User Caller(HttpContext ctx) => Users.Find(ctx.Request.Headers["X-User"])
    ?? throw new ApiError(401, "UNKNOWN_USER", "Send an X-User header naming a known user.");

static string Trace(HttpContext ctx) => (string)ctx.Items["trace"]!;

static string Tag(long version) => $"\"v{version}\"";

static string IdempotencyKey(HttpContext ctx)
{
    var key = ctx.Request.Headers["Idempotency-Key"].ToString();
    return key.Length is > 0 and <= 64 ? key
        : throw new ApiError(400, "IDEMPOTENCY_KEY_REQUIRED", "Send an Idempotency-Key header of up to 64 characters.");
}

static long IfMatch(HttpContext ctx)
{
    var raw = ctx.Request.Headers.IfMatch.ToString().Trim('"');
    return raw.StartsWith('v') && long.TryParse(raw[1..], out var v) ? v
        : throw new ApiError(428, "IF_MATCH_REQUIRED", "Send If-Match with the version you read.");
}

static void CheckVersion(CaseRecord c, long expected)
{
    if (c.Version != expected)
        throw new ApiError(412, "STALE_VERSION", $"The case changed since you read it. You sent v{expected}; it is now v{c.Version}. Reload and try again.");
}

static void Save(Microsoft.Data.Sqlite.SqliteConnection db, Microsoft.Data.Sqlite.SqliteTransaction tx, CaseRecord c, long expected)
{
    var rows = Store.Exec(db, tx, "UPDATE cases SET stage=$2, assignee=$3, poa=$4, financials=$5, unfiled=$6, version=version+1 WHERE id=$0 AND version=$1",
        c.Id, expected, c.Stage, c.Assignee, c.PoaSigned ? 1 : 0, c.FinancialsReceived ? 1 : 0, c.UnfiledReturns);
    if (rows != 1) throw new ApiError(412, "STALE_VERSION", "The case changed since you read it. Reload and try again.");
}

static CaseRecord Allowed(Microsoft.Data.Sqlite.SqliteConnection db, HttpContext ctx, User user, string action, string key, Action<User, CaseRecord> rule)
{
    var c = Store.Find(db, null, key);
    try { rule(user, c); }
    catch (ApiError e)
    {
        Store.Audit(db, null, user.Id, action, c.Id, "rejected", e.Code, Trace(ctx));
        throw;
    }
    return c;
}

static IResult Send(HttpContext ctx, Reply reply)
{
    if (reply.Replayed) ctx.Response.Headers["Idempotent-Replayed"] = "true";
    return Results.Content(reply.Body, "application/json", statusCode: reply.Status);
}

static async Task Problem(HttpContext ctx, ApiError e, string traceId)
{
    if (ctx.Response.HasStarted) return;
    ctx.Response.StatusCode = e.Status;
    await ctx.Response.WriteAsJsonAsync(
        new { type = $"urn:case-service:{e.Code.ToLowerInvariant()}", title = e.Message, status = e.Status, code = e.Code, errors = e.Errors, traceId },
        options: null, contentType: "application/problem+json");
}

public sealed record ActivityRequest(string Type, string Summary);
public sealed record CallEvent(string CallId, long LegacyCaseId, int DurationSeconds);
public sealed record CasePatch(string? Stage, bool? PoaSigned, bool? FinancialsReceived, int? UnfiledReturns);
public sealed record AssignmentRequest(string Assignee);

public static class Patch
{
    public static readonly JsonSerializerOptions Json = new(JsonSerializerDefaults.Web)
    {
        DefaultIgnoreCondition = System.Text.Json.Serialization.JsonIgnoreCondition.WhenWritingNull,
    };
}

public partial class Program;
