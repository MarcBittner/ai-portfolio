using System.Security.Claims;
using System.Text.Json;
using System.Text.Json.Serialization;
using Microsoft.Extensions.FileProviders;
using SliceCutover;
using SliceCutover.Domain;

var builder = WebApplication.CreateBuilder(args);
builder.WebHost.UseUrls($"http://0.0.0.0:{Environment.GetEnvironmentVariable("PORT") ?? "8080"}");
builder.WebHost.ConfigureKestrel(o => o.Limits.MaxRequestBodySize = 1_000_000);
builder.Logging.SetMinimumLevel(LogLevel.Warning);
builder.Services.ConfigureHttpJsonOptions(o => o.SerializerOptions.Converters.Add(new JsonStringEnumConverter(JsonNamingPolicy.KebabCaseLower)));
builder.Services.Configure<RouteHandlerOptions>(o => o.ThrowOnBadRequest = true);
builder.Services.AddAccess();
builder.Services.AddSingleton(_ => new Slice(builder.Configuration["DATA_DIR"] ?? Path.Combine(Path.GetTempPath(), "aid-slice-cutover")));

var app = builder.Build();
var slice = app.Services.GetRequiredService<Slice>();

app.Use(async (context, next) =>
{
    try { await next(); }
    catch (InputError e) { await Say(context, 422, "bad-input", e.Message); }
    catch (Conflict e) { await Say(context, 409, e.Code, e.Message); }
    catch (BadHttpRequestException) { await Say(context, 422, "bad-input", "The request is not the JSON this address expects."); }
});

var web = Environment.GetEnvironmentVariable("WEB_DIST") ?? Path.Combine(app.Environment.ContentRootPath, "wwwroot");
if (Directory.Exists(web))
{
    var files = new PhysicalFileProvider(Path.GetFullPath(web));
    app.UseDefaultFiles(new DefaultFilesOptions { FileProvider = files });
    app.UseStaticFiles(new StaticFileOptions { FileProvider = files });
}
app.UseAuthentication();
app.UseAuthorization();

app.MapGet("/health", () => new { ok = true });
app.MapPost("/api/token", (TokenRequest r) => new { access_token = Access.Issue(r.Role, r.Campus, DateTime.UtcNow), token_type = "Bearer", expires_in = 900 });
app.MapGet("/api/state", () => Then(() => slice.ResetIfIdle(DateTime.UtcNow)));
app.MapPost("/api/reset", () => Then(slice.Reset));
app.MapPost("/api/extract-check", (ExtractRequest r) => ExtractCheck.Run(r.Columns, r.OldRows, r.NewRows));

app.MapPut("/api/certifications/{studentId}", (string studentId, CertifyRequest r, ClaimsPrincipal user) =>
{
    var campus = slice.State().Rows.FirstOrDefault(x => x.StudentId == studentId)?.Campus;
    if (campus is null) return Results.Json(new Problem("not-found", "No such student in this sample."), statusCode: 404);
    if (user.FindFirstValue("campus") != campus)
        return Results.Json(new Problem("other-campus", $"{studentId} studies at {Sample.Campuses[campus]}. Only that campus can certify."), statusCode: 403);
    if (r.Credits is null || r.Version is null) throw new InputError("Credits and version are both needed.");
    slice.Certify(studentId, r.Credits.Value, r.Status, r.Note, r.Version.Value, r.FailAt ?? "none");
    return Results.Ok(slice.State());
}).RequireAuthorization(Access.CampusOfficer);

var lead = app.MapGroup("/api").RequireAuthorization(Access.ReleaseLead);
lead.MapPost("/replay", (ReplayRequest r) => Then(() => slice.Replay(r.Traffic ?? "")));
lead.MapPost("/rule/match-old", () => Then(slice.MatchOldArithmetic));
lead.MapPost("/switch", (SwitchRequest r) => Then(() => slice.Switch(r.To, r.Epoch ?? throw new InputError("The epoch your page shows is needed."))));
lead.MapPost("/relay/restart", () => Then(slice.RestartRelay));
lead.MapPost("/old-job", () => Then(() => slice.RunOldJob()));
lead.MapPost("/certifications/{studentId}/resolve", (string studentId, ResolveRequest r) => Then(() => slice.Resolve(studentId, r.Keep)));
app.MapPost("/api/rule/accept", (AcceptRequest r) => Then(() => slice.AcceptDifference(r.Reference))).RequireAuthorization(Access.PolicyOfficer);

app.Run();

SliceView Then(Action action)
{
    action();
    return slice.State();
}

static Task Say(HttpContext context, int status, string error, string message)
{
    context.Response.StatusCode = status;
    return context.Response.WriteAsJsonAsync(new Problem(error, message));
}

record Problem(string Error, string Message);
record TokenRequest(string? Role, string? Campus);
record CertifyRequest(decimal? Credits, string? Status, string? Note, long? Version, string? FailAt);
record ReplayRequest(string? Traffic);
record SwitchRequest(string? To, long? Epoch);
record ResolveRequest(string? Keep);
record AcceptRequest(string? Reference);
record ExtractRequest(string? Columns, string? OldRows, string? NewRows);

public partial class Program { }
