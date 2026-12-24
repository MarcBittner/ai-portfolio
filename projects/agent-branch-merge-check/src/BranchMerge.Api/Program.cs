using BranchMerge;
using Microsoft.AspNetCore.Diagnostics;

if (args.Contains(Runner.Flag)) return Runner.Child();

var builder = WebApplication.CreateBuilder(args);
builder.WebHost.ConfigureKestrel(k => k.Limits.MaxRequestBodySize = 400_000);
if (Environment.GetEnvironmentVariable("PORT") is { Length: > 0 } port) builder.WebHost.UseUrls($"http://0.0.0.0:{port}");
// Without this, a request that cannot be read gets an empty answer outside of development.
builder.Services.Configure<RouteHandlerOptions>(o => o.ThrowOnBadRequest = true);
builder.Services.AddRazorPages();
builder.Services.AddHttpClient();
builder.Services.AddSingleton<Repair>();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen();
WebApplication app = builder.Build();

app.UseExceptionHandler(e => e.Run(async context =>
{
    Exception? error = context.Features.Get<IExceptionHandlerFeature>()?.Error;
    bool input = error is BadHttpRequestException;
    context.Response.StatusCode = error is BadHttpRequestException bad ? bad.StatusCode : 500;
    await context.Response.WriteAsJsonAsync(new { message = context.Response.StatusCode == 413 ? "Together the files may hold 400 KB."
        : input ? "The request could not be read. It must be JSON as described under /swagger." : "The check failed on our side. Try again." });
}));
app.UseSwagger();
app.UseSwaggerUI();
app.UseStaticFiles();
app.MapRazorPages();
app.MapGet("/health", () => Results.Json(new { ok = true })).ExcludeFromDescription();
app.MapGet("/api/sample", () => Sample.Request).WithSummary("The three sample branches.");
app.MapPost("/api/check", async (CheckRequest q, CancellationToken stop) => Answer(await Checker.Check(q, stop), r => r))
    .WithSummary("Merge two or three branches of one C# file and compare the decisions.");
app.MapPost("/api/repair", async (CheckRequest q, Repair repair, CancellationToken stop) =>
    await repair.Ask(q, stop) is var r && r.Problem is null ? Results.Ok(r) : Results.Json(r.Problem, statusCode: 422))
    .WithSummary("Ask for a repaired merge. It is returned only when the check passes on it.");
app.MapPost("/api/instructions", async (CheckRequest q, CancellationToken stop) =>
    Answer(await Checker.Check(q, stop), r => new { text = Repair.Instructions(q, r) })).WithSummary("The work order for your own agent.");

// The first check loads the compiler. Doing it now keeps the first visitor from waiting for it.
_ = Task.Run(() => Checker.Check(Sample.Request, app.Lifetime.ApplicationStopping));
app.Run();
return 0;

// A report about code that does not fit still carries the merged file, so the reader can correct it there.
static IResult Answer(Report r, Func<Report, object> body) => r.Problem is null ? Results.Ok(body(r))
    : Results.Json(new { r.Problem.Where, r.Problem.Line, r.Problem.Message, r.MergedText, r.Conflicts }, statusCode: 422);

public partial class Program;
