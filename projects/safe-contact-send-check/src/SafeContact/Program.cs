using System.Globalization;
using System.Text.RegularExpressions;
using SafeContact;
using SafeContact.Domain;

var builder = WebApplication.CreateBuilder(args);
if (Environment.GetEnvironmentVariable("PORT") is { Length: > 0 } port) builder.WebHost.UseUrls($"http://0.0.0.0:{port}");
builder.WebHost.ConfigureKestrel(k => k.Limits.MaxRequestBodySize = 16 * 1024);
// Request logging is off: a young person's words must not end up in a log.
builder.Logging.SetMinimumLevel(LogLevel.Warning);
builder.Services.AddSingleton(s => new Store(s.GetRequiredService<IConfiguration>()["DESK_DB"] ?? Path.Combine(Path.GetTempPath(), "safe-contact", "desk.db")));
builder.Services.Configure<RouteHandlerOptions>(o => o.ThrowOnBadRequest = true);
builder.Services.AddSingleton<Outbox>();
builder.Services.AddSingleton(s => new Model(new HttpClient(), s.GetRequiredService<IConfiguration>()));

var app = builder.Build();
app.Services.GetRequiredService<Store>();

app.Use(async (ctx, next) =>
{
    ctx.Response.Headers.XContentTypeOptions = "nosniff";
    ctx.Response.Headers["Referrer-Policy"] = "no-referrer";
    ctx.Response.Headers.ContentSecurityPolicy = "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'self'";
    if (ctx.Request.Path.StartsWithSegments("/api")) ctx.Response.Headers.CacheControl = "private, no-store";
    try { await next(); }
    catch (RuleException e) { await Problem(ctx, 422, e.Message, e.Problems); }
    catch (ReceiverDownException e) { await Problem(ctx, 424, e.Message, []); }
    catch (BadHttpRequestException) { await Problem(ctx, 400, "That request could not be read.", []); }
});

app.UseDefaultFiles();
app.UseStaticFiles();
app.MapGet("/health", () => Results.Ok(new { status = "ok" }));

var api = app.MapGroup("/api");
api.MapGet("/desk", (HttpContext c, Store s) => Show(s, s.Change(Visitor(c), _ => { })));

api.MapPost("/messages", async (HttpContext c, Store s, Model model, TextIn body) =>
{
    var visitor = Visitor(c);
    var text = (body.Text ?? "").Trim();
    if (text == "") throw new RuleException("Write a message first.");
    if (text.Length > 500) throw new RuleException("A message can have at most 500 characters here.");
    var read = MessageReader.Read(text);
    var reply = await model.Read(visitor, text);
    List<string> rejected = [];
    if (reply.Text is not null) read = ModelCheck.Merge(text, read, reply.Text, out rejected);
    return Show(s, s.Change(visitor, d =>
    {
        d.ReadBy = reply.Text is null ? $"Read by fixed rules. {reply.Note}" : $"Read by fixed rules and by {model.Name}.";
        d.ModelRejected = rejected;
        d.Receive(text, read);
    }));
});

api.MapPost("/wording", (HttpContext c, Store s, TextIn body) => Show(s, s.Change(Visitor(c), d => d.SetWording(body.Text ?? "", "a person"))));

api.MapPost("/wording/new", async (HttpContext c, Store s, Model model) =>
{
    var reply = await model.Write(Visitor(c));
    var problems = reply.Text is null ? [] : WordingCheck.Problems(reply.Text);
    var use = reply.Text is not null && problems.Count == 0;
    var desk = s.Change(Visitor(c), d => d.SetWording(use ? reply.Text! : Seed.Wording, use ? model.Name : "our template"));
    return Results.Ok(new
    {
        desk = View.Of(desk, s.ReceivedBy(desk.Generation)),
        note = use ? $"Written by {model.Name} and checked by code." : reply.Text is null ? $"{reply.Note} This is our template." : "The model's wording failed the check, so this is our template.",
        rejected = use ? null : reply.Text,
        problems,
    });
});

api.MapPost("/clock", (HttpContext c, Store s, ClockIn body) =>
    DateTime.TryParseExact(body.At, "yyyy-MM-ddTHH:mm", CultureInfo.InvariantCulture, DateTimeStyles.None, out var t)
        ? Show(s, s.Change(Visitor(c), d => d.SetClock(t)))
        : throw new RuleException("Enter a date and a time."));

api.MapPost("/agreement", (HttpContext c, Store s, FieldsIn body) => Show(s, s.Change(Visitor(c), d => d.SetAgreement(body.Fields ?? []))));
api.MapPost("/questions/{id}", (HttpContext c, Store s, string id, DecisionIn body) => Show(s, s.Change(Visitor(c), d => d.Decide(id, body.Decision ?? ""))));
api.MapPost("/send", (HttpContext c, Store s, Outbox o, PartnerIn body) => Show(s, o.SendCleared(Visitor(c), Mode(body))));
api.MapPost("/items/{id}/ask", (HttpContext c, Store s, Outbox o, string id, PartnerIn body) => Show(s, o.Ask(Visitor(c), id, Mode(body))));
api.MapPost("/reset", (HttpContext c, Store s) => Show(s, s.Reset(Visitor(c))));
api.MapFallback(() => Results.NotFound(new { error = "There is nothing at this address.", problems = Array.Empty<string>() }));

app.MapFallbackToFile("index.html");
app.Run();

static IResult Show(Store s, Desk d) => Results.Ok(View.Of(d, s.ReceivedBy(d.Generation)));

static string Mode(PartnerIn body) => Outbox.PartnerModes.Contains(body.Partner) ? body.Partner! : throw new RuleException("Choose how Juniper Row's system behaves.");

static string Visitor(HttpContext c) =>
    c.Request.Headers["X-Visitor"].ToString() is var v && Regex.IsMatch(v, "^[a-zA-Z0-9-]{8,40}$") ? v : throw new RuleException("The visitor id is missing. Reload the page.");

static Task Problem(HttpContext ctx, int status, string error, List<string> problems)
{
    ctx.Response.StatusCode = status;
    return ctx.Response.WriteAsJsonAsync(new { error, problems });
}

public sealed record TextIn(string? Text);
public sealed record ClockIn(string? At);
public sealed record FieldsIn(string[]? Fields);
public sealed record DecisionIn(string? Decision);
public sealed record PartnerIn(string? Partner);

public partial class Program;
