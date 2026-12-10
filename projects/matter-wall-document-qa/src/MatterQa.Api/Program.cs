using MatterQa;

var builder = WebApplication.CreateBuilder(args);
var port = Environment.GetEnvironmentVariable("PORT");
if (!string.IsNullOrEmpty(port)) builder.WebHost.UseUrls($"http://0.0.0.0:{port}");
// One shared demo: each visitor gets their own walls so nobody changes another's walkthrough.
builder.Services.AddSingleton<Sessions>();
builder.Services.AddHttpClient<Model>(c => c.Timeout = TimeSpan.FromSeconds(45));
var app = builder.Build();

app.UseDefaultFiles();
app.UseStaticFiles();

static string Visitor(HttpContext ctx)
{
    var v = ctx.Request.Headers["x-visitor-id"].ToString();
    return v.Length is > 0 and <= 64 && v.All(c => char.IsLetterOrDigit(c) || c == '-') ? v : "anonymous";
}

app.MapGet("/health", () => Results.Json(new { ok = true }));

app.MapGet("/api/state", (string person, HttpContext ctx, Sessions sessions) =>
{
    var s = sessions.For(Visitor(ctx));
    var scope = s.Policy.ScopeFor(person);
    return Results.Json(new
    {
        people = Corpus.People,
        surfaces = Assistant.Surfaces,
        policyVersion = scope.Version,
        walls = s.Policy.Walls,
        matters = Corpus.Matters.Select(m => new
        {
            m.Id,
            m.Name,
            documents = Corpus.Documents.Where(d => d.MatterId == m.Id).Select(d =>
            {
                var decision = s.Policy.Explain(person, d);
                return new { d.Id, d.Title, pages = d.Pages.Length, decision.Allowed, decision.Reason };
            }),
        }),
    });
});

app.MapGet("/api/page", (string person, string doc, int page, HttpContext ctx, Sessions sessions) =>
{
    var d = sessions.For(Visitor(ctx)).Policy.ScopeFor(person).Documents.FirstOrDefault(x => x.Id == doc);
    // Same reply for "forbidden" and "does not exist", so ids cannot be probed.
    return d is null || page < 1 || page > d.Pages.Length
        ? Results.NotFound(new { error = "No such page in the documents you can open." })
        : Results.Json(new { d.Id, d.Title, page, pages = d.Pages.Length, text = d.Pages[page - 1] });
});

app.MapPost("/api/ask", async (AskRequest r, HttpContext ctx, Sessions sessions, Model model) =>
{
    if (string.IsNullOrWhiteSpace(r.Question) || r.Question.Length > 300)
        return Results.BadRequest(new { error = "Ask a question of up to 300 characters." });
    if (!Corpus.People.Any(p => p.Id == r.Person) || !Assistant.Surfaces.Contains(r.Surface))
        return Results.BadRequest(new { error = "Unknown person or surface." });
    var visitor = Visitor(ctx);
    var s = sessions.For(visitor);
    var reply = await s.Assistant.Ask(r.Person, r.Surface, r.Question,
        (q, p) => r.UseModel ? model.Answer(q, p, visitor, ctx.RequestAborted) : Task.FromResult(Quoting.Extract(q, p)),
        r.RaiseWallWhileDrafting
            ? () =>
            {
                foreach (var m in Corpus.Matters)
                    s.Policy.Raise(r.Person, m.Id, "Conflict reported while an answer was in flight.");
            }
            : null);
    return Results.Json(reply);
});

app.MapPost("/api/walls", (WallRequest r, HttpContext ctx, Sessions sessions) =>
{
    if (!Corpus.People.Any(p => p.Id == r.Person) || !Corpus.Matters.Any(m => m.Id == r.Matter))
        return Results.BadRequest(new { error = "Unknown person or matter." });
    return Results.Json(sessions.For(Visitor(ctx)).Policy.Raise(r.Person, r.Matter, "Raised from the demo."));
});

app.MapPost("/api/reset", (HttpContext ctx, Sessions sessions) =>
{
    sessions.For(Visitor(ctx)).Policy.Reset();
    return Results.Json(new { ok = true });
});

app.MapGet("/api/audit", (HttpContext ctx, Sessions sessions) => Results.Json(sessions.For(Visitor(ctx)).Assistant.Audit));
app.MapGet("/api/eval", (bool? enforce) => Results.Json(Evaluation.Run(enforce ?? true)));

app.Run();

public record AskRequest(string Person, string Surface, string Question, bool UseModel = false, bool RaiseWallWhileDrafting = false);
public record WallRequest(string Person, string Matter);

public sealed class Session
{
    public PolicyStore Policy { get; }
    public Assistant Assistant { get; }
    public Session() => (Policy, Assistant) = Create();
    private static (PolicyStore, Assistant) Create()
    {
        var p = new PolicyStore();
        return (p, new Assistant(p));
    }
}

public sealed class Sessions
{
    private readonly System.Collections.Concurrent.ConcurrentDictionary<string, Session> _all = new();

    public Session For(string visitor)
    {
        if (_all.Count > 500) _all.Clear();
        return _all.GetOrAdd(visitor, _ => new Session());
    }
}

public partial class Program;
