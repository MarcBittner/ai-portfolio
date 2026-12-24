using System.Text.RegularExpressions;
using Microsoft.AspNetCore.Diagnostics;
using ShareGate;
using ShareGate.Rules;

var builder = WebApplication.CreateBuilder(args);
builder.Logging.AddFilter("Microsoft.AspNetCore", LogLevel.Warning).AddFilter("System.Net.Http", LogLevel.Warning);
builder.WebHost.ConfigureKestrel(k => k.Limits.MaxRequestBodySize = 64 * 1024);
builder.Services.AddSingleton(new Store(builder.Configuration["DB_PATH"] ?? Path.Combine(Path.GetTempPath(), "share-gate.db")));
builder.Services.AddSingleton<Outbox>();
builder.Services.AddHttpClient<Assistant>();
var app = builder.Build();

app.UseExceptionHandler(e => e.Run(async context =>
{
    var bad = context.Features.Get<IExceptionHandlerFeature>()?.Error as BadHttpRequestException;
    context.Response.StatusCode = bad?.StatusCode ?? 500;
    await context.Response.WriteAsJsonAsync(new
    {
        detail = bad?.StatusCode == 413 ? "That is too long." : bad is not null ? "The request could not be read." : "Something went wrong on our side. Try again.",
    });
}));
app.Use(async (context, next) =>
{
    if (context.Request.Path.StartsWithSegments("/api")) context.Response.Headers.CacheControl = "private, no-store";
    await next();
});
app.UseDefaultFiles();
app.UseStaticFiles();

app.MapGet("/health", () => new { status = "ok" });

var api = app.MapGroup("/api");
api.AddEndpointFilter(async (call, next) =>
{
    var visitor = call.HttpContext.Request.Headers["x-visitor"].ToString();
    if (!Regex.IsMatch(visitor, "^[a-z0-9-]{8,40}$")) return Bad("The page did not say which visitor this is. Reload it.");
    call.HttpContext.Items["visitor"] = visitor;
    return await next(call);
});

api.MapGet("/state", (HttpContext c, Store store, Assistant ai) => State(Visitor(c), store, ai));

api.MapPost("/draft", async (DraftAsk ask, HttpContext c, Store store, Outbox outbox, Assistant ai) =>
{
    if (Find(ask.PersonId, Visitor(c), store) is not { } person) return Unknown();
    if (Wrong(ask.Message) is { } wrong) return Bad(wrong);
    var sample = Samples.All.Cases.First(x => x.Id == ask.PersonId);
    var safety = Words.Safety(ask.Message);
    if (safety.Stop) outbox.Alert(Visitor(c), person, ask.Message, safety.Words);
    var written = !ask.Fresh && ask.Message == sample.Message
        ? new Written(sample.Draft, "sample", "Stored draft for this sample, written to show typical mistakes.")
        : await ai.Write(ask.Message, person, Visitor(c), c.RequestAborted);
    return Results.Ok(written);
});

api.MapPost("/review", (ReviewAsk ask, HttpContext c, Store store) => Judge(ask, Visitor(c), store, (_, review) => Results.Ok(review)));

api.MapPost("/send", (ReviewAsk ask, HttpContext c, Store store, Outbox outbox, Assistant ai) =>
    Judge(ask, Visitor(c), store, (person, review) =>
    {
        // The page's own verdict is not trusted. The gate decides again from the message and the draft.
        var d = review.Decisions.ElementAtOrDefault(ask.Index ?? -1);
        if (d is null || d.Tool == "tell_staff") return Bad("There is nothing to send here.");
        if (d.Status is not ("ready" or "approve" or "wait")) return Results.Json(new { detail = d.Reason }, statusCode: 409);
        outbox.Send(Visitor(c), person, d);
        return Results.Ok(State(Visitor(c), store, ai));
    }));

api.MapPost("/consent", (ConsentAsk ask, HttpContext c, Store store, Assistant ai) =>
{
    if (Find(ask.PersonId, Visitor(c), store) is not { } person || Catalog.Find(ask.Partner) is not { } partner) return Unknown();
    var desk = store.Desk(Visitor(c));
    var consents = new Dictionary<string, Consent>(person.Consents);
    if (ask.Agreed) consents[partner.Id] = new([.. partner.Required, .. partner.Optional], DateOnly.FromDateTime(desk.Now).AddMonths(6));
    else consents.Remove(partner.Id);
    store.Save(Visitor(c), desk with { People = new(desk.People) { [person.Id] = person with { Consents = consents } } });
    return Results.Ok(State(Visitor(c), store, ai));
});

api.MapPost("/partner-mode", (ModeAsk ask, HttpContext c, Store store, Assistant ai) =>
{
    if (ask.Mode is not ("works" or "lost" or "down")) return Bad("Unknown setting.");
    store.Save(Visitor(c), store.Desk(Visitor(c)) with { PartnerMode = ask.Mode });
    return Results.Ok(State(Visitor(c), store, ai));
});

api.MapPost("/pass-time", (HttpContext c, Store store, Outbox outbox, Assistant ai) =>
    outbox.PassTime(Visitor(c)) ? Results.Ok(State(Visitor(c), store, ai)) : Results.Json(new { detail = "Nothing is waiting for a later time." }, statusCode: 409));

api.MapPost("/close", (CloseAsk ask, HttpContext c, Store store, Outbox outbox, Assistant ai) =>
    outbox.Close(Visitor(c), ask.Id) ? Results.Ok(State(Visitor(c), store, ai)) : Results.Json(new { detail = "This one does not wait for a call." }, statusCode: 409));

api.MapPost("/reset", (HttpContext c, Store store, Assistant ai) =>
{
    store.Reset(Visitor(c));
    return State(Visitor(c), store, ai);
});

api.MapGet("/cases", () => CaseCheck.RunAll());

app.MapFallback("/api/{**rest}", () => Results.Json(new { detail = "There is no such address." }, statusCode: 404));
app.Run();

static string Visitor(HttpContext c) => (string)c.Items["visitor"]!;
static IResult Bad(string detail) => Results.Json(new { detail }, statusCode: 422);
static IResult Unknown() => Results.Json(new { detail = "There is no such person or partner." }, statusCode: 404);
static Person? Find(string? id, string visitor, Store store) => id is null ? null : store.Desk(visitor).People.GetValueOrDefault(id);
static string? Wrong(string? message) => string.IsNullOrWhiteSpace(message) ? "Write a message first."
    : message.Length > 3000 ? "The message is longer than 3,000 characters." : null;

static IResult Judge(ReviewAsk ask, string visitor, Store store, Func<Person, Review, IResult> then)
{
    if (Find(ask.PersonId, visitor, store) is not { } person) return Unknown();
    if (Wrong(ask.Message) is { } wrong) return Bad(wrong);
    if (Assistant.Problem(ask.Draft) is { } problem) return Bad(problem);
    return then(person, Gate.Check(ask.Message, person, ask.Draft!, store.Desk(visitor).Now));
}

static object State(string visitor, Store store, Assistant ai)
{
    var desk = store.Desk(visitor);
    return new
    {
        desk.Now, desk.PartnerMode, ai.HasModel,
        Cases = Samples.All.Cases.Select(c => new { c.Id, c.Title, c.Message, Person = desk.People[c.Id] }),
        Partners = Catalog.Partners, Catalog.Labels, Outbox = store.Outbox(visitor), Inbox = store.Inbox(visitor),
    };
}

public record DraftAsk(string? PersonId, string Message, bool Fresh = false);
public record ReviewAsk(string? PersonId, string Message, Draft? Draft, int? Index = null);
public record ConsentAsk(string? PersonId, string? Partner, bool Agreed);
public record ModeAsk(string? Mode);
public record CloseAsk(long Id);

public partial class Program;
