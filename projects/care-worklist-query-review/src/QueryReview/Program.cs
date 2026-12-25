using QueryReview;

var builder = WebApplication.CreateBuilder(args);
builder.WebHost.ConfigureKestrel(k => k.Limits.MaxRequestBodySize = 64_000);
if (Environment.GetEnvironmentVariable("PORT") is { Length: > 0 } port) builder.WebHost.UseUrls($"http://0.0.0.0:{port}");
builder.Services.AddRazorPages();
builder.Services.AddSingleton<Reviewer>();
builder.Services.AddHttpClient<Agent>();
var app = builder.Build();

app.Use(async (http, next) =>
{
    if (!http.Request.Path.StartsWithSegments("/api")) { await next(); return; }
    http.Response.Headers.CacheControl = "no-store";
    async Task Say(int status, string error)
    {
        http.Response.StatusCode = status;
        await http.Response.WriteAsJsonAsync(new { error });
    }
    try { await next(); }
    catch (NotAllowed e) { await Say(422, e.Message); }
    catch (Busy e) { await Say(429, e.Message); }
    catch (BadHttpRequestException e) { await Say(e.StatusCode == 413 ? 413 : 422, e.StatusCode == 413 ? "That is more than 64 KB." : "The request is not in the form this page sends."); }
});
app.UseStaticFiles(new StaticFileOptions { OnPrepareResponse = c => c.Context.Response.Headers.CacheControl = "no-cache" });
app.UseRouting();

app.MapGet("/health", () => new { status = "ok" });
app.MapPost("/api/review", (Ask ask, Reviewer reviewer, CancellationToken stop) => reviewer.Review(Checked(ask), stop));
app.MapPost("/api/tests", (Ask ask, Reviewer reviewer) =>
{
    var task = CareTasks.Find(ask.Task);
    if (ask.Kept is not { Count: > 0 and <= 12 }) throw new NotAllowed("Keep at least one test first.");
    foreach (var k in ask.Kept)
        if (!reviewer.Knows(task, k)) throw new NotAllowed($"There is no {task.Thing} {k.Key} with \"{k.Fact}\".");
    return new { text = TestWriter.Write(task, ask.Kept, reviewer) };
});
app.MapPost("/api/next", async (NextAsk ask, Reviewer reviewer, Agent agent, CancellationToken stop) =>
{
    var full = Checked(new Ask(ask.Task, ask.Today, ask.Code, ask.Kept, ask.Intended));
    // The review is done again here, so the agent is told what was measured and not what a request claims.
    var verdict = await reviewer.Review(full, stop);
    return await agent.NextAttempt(CareTasks.Find(ask.Task), ask with { Code = full.Code }, verdict.Brief, stop);
});
app.MapRazorPages();
app.Services.GetRequiredService<Reviewer>();
app.Run();

static Ask Checked(Ask ask) => ask with { Code = ask.Code ?? "", Kept = ask.Kept?.Where(k => k is not null).ToList(), Intended = ask.Intended?.Where(i => i is not null).ToList() };

public partial class Program;
