using System.Collections.Concurrent;
using System.Text.Json;
using System.Text.Json.Serialization;
using Microsoft.AspNetCore.Diagnostics;
using Rehearsal;

var builder = WebApplication.CreateBuilder(args);
builder.WebHost.ConfigureKestrel(k => k.Limits.MaxRequestBodySize = 2_000_000);
if (Environment.GetEnvironmentVariable("PORT") is { Length: > 0 } port) builder.WebHost.UseUrls($"http://0.0.0.0:{port}");
builder.Services.ConfigureHttpJsonOptions(o => o.SerializerOptions.Converters.Add(new JsonStringEnumConverter(JsonNamingPolicy.CamelCase, allowIntegerValues: false)));
builder.Services.Configure<RouteHandlerOptions>(o => o.ThrowOnBadRequest = true);
builder.Logging.SetMinimumLevel(LogLevel.Warning).AddFilter("Microsoft.AspNetCore.Diagnostics.ExceptionHandlerMiddleware", LogLevel.None);
var app = builder.Build();

var gate = new SemaphoreSlim(2);
var adviceFor = new ConcurrentDictionary<(Job, Assumptions), Advice>();

app.UseExceptionHandler(e => e.Run(async context =>
{
    var error = context.Features.Get<IExceptionHandlerFeature>()?.Error;
    var (status, message) = error switch
    {
        BadHttpRequestException b => (422, b.InnerException is JsonException { Path: { } path } ? $"Cannot read the value at {path}." : "The request is not valid JSON for this address."),
        LogProblem p => (422, p.Message),
        OperationCanceledException => (422, "This job takes too long to rehearse here. Try fewer changes."),
        _ => (500, "Something went wrong in the app."),
    };
    if (status == 500) app.Logger.LogError(error, "Request failed");
    context.Response.StatusCode = status;
    await context.Response.WriteAsJsonAsync(new { errors = new[] { message } });
}));
app.UseDefaultFiles();
app.UseStaticFiles(new StaticFileOptions { OnPrepareResponse = c => c.Context.Response.Headers.CacheControl = "no-cache" });

app.MapGet("/health", () => new { status = "ok" });
app.MapGet("/api/samples", () => new { samples = Samples.All, assumptions = new Assumptions() });

app.MapPost("/api/rehearse", (Request r, CancellationToken stop) => Guarded(r, stop, (j, d, a, cancel) =>
    Results.Ok(Report.Judge(j, d, a, Simulator.Run(j, d, a, cancel: cancel)))));

app.MapPost("/api/advise", (Request r, CancellationToken stop) => Guarded(r with { Design = new Design() }, stop, (j, _, a, cancel) =>
{
    var advice = AdviceFor(j, a, cancel);
    return Results.Ok(new
    {
        advice.Design, advice.Days, advice.Considered, advice.Rehearsed,
        Words = advice.Design is null ? null : Report.Describe(advice.Design),
        Parts = advice.Parts.Select(p => new { p.Id, p.Name, p.Without, p.StillPasses, Result = Report.Result(p.Outcome) }),
        Unlocks = advice.Unlocks.Select(u => new { u.Change, u.Job, u.Days, Words = Report.Describe(u.Design) }),
    });
}));

app.MapPost("/api/trace", (TraceRequest r, CancellationToken stop) => Guarded(new(r.Job, r.Design, r.Assumptions), stop, (j, d, a, cancel) =>
{
    if (r.Key < 0 || r.Key >= j.Changes - j.ChangedTwice) return Invalid(["There is no such record in this job."]);
    var lines = new List<TraceLine>();
    Simulator.Run(j, d, a, watchKey: r.Key, trace: lines, cancel: cancel);
    return Results.Ok(new { Record = Simulator.Label(r.Key), Lines = lines });
}));

app.MapPost("/api/decision-record", (Request r, CancellationToken stop) => Guarded(r, stop, (j, d, a, cancel) =>
{
    var verdict = Report.Judge(j, d, a, Simulator.Run(j, d, a, cancel: cancel));
    return Results.Text(Report.DecisionRecord(j, d, a, verdict, Advisor.Parts(j, d, a, cancel)), "text/markdown; charset=utf-8");
}));

app.MapPost("/api/trace-log", (LogRequest r) =>
    r.Csv is null || !Check.TableName(r.Table) ? Invalid(["Send the log and the logical name of the table."]) : Results.Ok(TraceLog.Read(r.Csv, r.Table!)));

app.Run();

Advice AdviceFor(Job j, Assumptions a, CancellationToken cancel)
{
    if (adviceFor.TryGetValue((j, a), out var known)) return known;
    var advice = Advisor.Advise(j, a, cancel);
    if (adviceFor.Count > 100) adviceFor.Clear();
    return adviceFor[(j, a)] = advice;
}

async Task<IResult> Guarded(Request r, CancellationToken stop, Func<Job, Design, Assumptions, CancellationToken, IResult> work)
{
    var (j, d, a) = (r.Job, r.Design, r.Assumptions ?? new Assumptions());
    if (j is null || d is null) return Invalid(["Send a job and a design."]);
    var errors = Check.All(j, d, a);
    if (errors.Count > 0) return Invalid(errors);
    using var budget = CancellationTokenSource.CreateLinkedTokenSource(stop);
    budget.CancelAfter(TimeSpan.FromSeconds(45));
    await gate.WaitAsync(budget.Token);
    try { return await Task.Run(() => work(j, d, a, budget.Token), budget.Token); }
    finally { gate.Release(); }
}

static IResult Invalid(IEnumerable<string> errors) => Results.Json(new { errors }, statusCode: 422);

public sealed record Request(Job? Job, Design? Design, Assumptions? Assumptions);
public sealed record TraceRequest(Job? Job, Design? Design, Assumptions? Assumptions, int Key);
public sealed record LogRequest(string? Csv, string? Table);
public partial class Program;
