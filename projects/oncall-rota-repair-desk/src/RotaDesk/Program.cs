using Microsoft.AspNetCore.Diagnostics;
using RotaDesk;

var builder = WebApplication.CreateBuilder(args);
if (Environment.GetEnvironmentVariable("PORT") is { Length: > 0 } port) builder.WebHost.UseUrls($"http://0.0.0.0:{port}");
builder.WebHost.ConfigureKestrel(k => k.Limits.MaxRequestBodySize = 200_000);
// A request that cannot be read may hold a visitor's text, so the framework's own report of it is not logged.
builder.Logging.AddFilter("Microsoft.AspNetCore", LogLevel.Warning).AddFilter("Microsoft.AspNetCore.Diagnostics", LogLevel.None).AddFilter("System.Net.Http", LogLevel.Warning);
builder.Services.AddSingleton(new HttpClient { Timeout = TimeSpan.FromSeconds(12) });
builder.Services.AddSingleton<Desk>();
builder.Services.Configure<RouteHandlerOptions>(o => o.ThrowOnBadRequest = true);
var app = builder.Build();

app.UseExceptionHandler(e => e.Run(async context =>
{
    var error = context.Features.Get<IExceptionHandlerFeature>()?.Error;
    var bad = error as BadHttpRequestException;
    if (bad == null) app.Logger.LogError(error, "Unexpected failure on {Path}", context.Request.Path);
    context.Response.StatusCode = bad?.StatusCode ?? 500;
    var text = bad == null ? "Something went wrong on the server. Your plan is still in this browser."
        : bad.StatusCode == 413 ? "That is too large to send." : "That could not be read. Check that numbers are numbers and dates look like 2027-03-08.";
    await context.Response.WriteAsJsonAsync(new { errors = new[] { text } });
}));
app.Use((context, next) =>
{
    context.Response.Headers.ContentSecurityPolicy = "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'";
    context.Response.Headers.XContentTypeOptions = "nosniff";
    if (context.Request.Path.StartsWithSegments("/api")) context.Response.Headers.CacheControl = "no-store";
    return next();
});
app.UseDefaultFiles();
app.UseStaticFiles();

app.MapGet("/health", () => Results.Ok(new { status = "ok" }));
app.MapGet("/api/sample", () => Sample.Plan());
app.MapPost("/api/check", (Plan plan, Desk desk) => desk.Answer(plan, () => Checker.Check(plan)));
app.MapPost("/api/repair", (Plan plan, Desk desk) => desk.Answer(plan, () => Advisor.Repair(plan)));
app.MapPost("/api/weak-points", (Plan plan, Desk desk) => desk.Answer(plan, () => Advisor.WeakPoints(plan)));
app.MapPost("/api/candidates", async Task<IResult> (SeatQuestion q, Desk desk) =>
{
    if (q.Seat is not { Band: 0 or 1, Role: 0 or 1, Week: >= 0 } seat || seat.Week >= q.Plan?.Weeks) return Desk.Refuse("That seat is not on the rota.");
    return await desk.Answer(q.Plan, () => Advisor.Candidates(q.Plan!, seat));
});
app.MapPost("/api/new-client", async Task<IResult> (ClientQuestion q, Desk desk) =>
{
    if (q.App is null || q.KnownBy is null || q.Plan?.Apps is null) return Desk.Refuse("Describe the application first.");
    if (q.Plan.Apps.Any(a => a?.Name == q.App.Name)) return Desk.Refuse($"{Validate.Short(q.App.Name ?? "")} is already in your agreements.");
    return await desk.Answer(q.Plan with { Apps = [.. q.Plan.Apps, q.App with { ResponseMinutes = 15 }] }, () => Advisor.NewClient(q.Plan, q.App, q.KnownBy));
});
app.MapPost("/api/message", async (MessageQuestion q, HttpRequest request, Desk desk, HttpClient http) =>
{
    if (Validate.Plan(q.Plan) is { Count: > 0 } errors) return Desk.Refuse([.. errors]);
    if (q.Message is not { Length: <= 2000 } message || message.Trim() == "") return Desk.Refuse("Paste a message of up to 2,000 characters.");
    var url = Environment.GetEnvironmentVariable("LLM_GATEWAY_URL");
    var (read, problem) = await Messages.Read(q.Plan!, message, string.IsNullOrEmpty(url) ? null : new Gateway(http, url).Chat, request.Headers["x-visitor-id"].ToString());
    return read == null ? Desk.Refuse(problem) : Results.Ok(read);
});
app.MapPost("/api/import", (ImportQuestion q) =>
{
    if (Validate.Plan(q.Like) is { Count: > 0 } wrong) return Desk.Refuse([.. wrong]);
    var (plan, errors) = Import.Read(q.Team ?? "", q.Agreements ?? "", q.Start, q.Weeks, q.Budget, q.Like!);
    return plan == null ? Desk.Refuse([.. errors]) : Results.Ok(plan);
});
app.MapFallback("/api/{**rest}", () => Results.NotFound(new { errors = new[] { "No such address." } }));

app.Run();

record SeatQuestion(Plan? Plan, Seat? Seat);
record ClientQuestion(Plan? Plan, App? App, List<string>? KnownBy);
record MessageQuestion(Plan? Plan, string? Message);
record ImportQuestion(string? Team, string? Agreements, DateOnly Start, int Weeks, double Budget, Plan? Like);

/// <summary>Holds no plan. It checks what was sent and lets two solves run at a time, so one visitor cannot starve the rest.</summary>
sealed class Desk
{
    readonly SemaphoreSlim _seats = new(2);

    public static IResult Refuse(params string[] errors) => Results.Json(new { errors }, statusCode: 422);

    public async Task<IResult> Answer<T>(Plan? plan, Func<T> work)
    {
        if (Validate.Plan(plan) is { Count: > 0 } errors) return Refuse([.. errors]);
        if (!await _seats.WaitAsync(TimeSpan.FromSeconds(20))) return Results.Json(new { errors = new[] { "Many people are planning at once. Try again in a moment." } }, statusCode: 429);
        try { return Results.Ok(await Task.Run(work)); }
        finally { _seats.Release(); }
    }
}

public partial class Program;
