using RequestDesk.Api;
using RequestDesk.Api.Domain;

var builder = WebApplication.CreateBuilder(args);
if (Environment.GetEnvironmentVariable("PORT") is { Length: > 0 } port) builder.WebHost.UseUrls($"http://0.0.0.0:{port}");
var zone = TimeZoneInfo.FindSystemTimeZoneById("America/Los_Angeles");
builder.Services.AddSingleton(_ => new Store(() => DateOnly.FromDateTime(TimeZoneInfo.ConvertTime(DateTimeOffset.UtcNow, zone).DateTime)));
builder.Services.AddHttpClient<IModel, Gateway>(c => c.Timeout = TimeSpan.FromSeconds(40));

var app = builder.Build();
app.UseDefaultFiles();
app.UseStaticFiles();

static object View(ServiceRequest r, DateOnly today)
{
    var due = Clock.Due(r.Received, r.ExtensionReason is not null);
    return new
    {
        r.Id, r.Participant, r.Service, r.Ask, r.Received, r.Required, r.Signed, r.ExtensionReason, r.Status,
        r.DenialReason, r.Letter, r.LetterApproved, r.Audit, missing = Rules.Missing(r), due,
        daysLeft = due.DayNumber - (r.DecidedOn ?? today).DayNumber,
    };
}

static IResult Apply(Store store, int id, Action<ServiceRequest> change)
{
    try
    {
        var r = store.Change(id, change);
        return r is null ? Results.NotFound() : Results.Ok(View(r, store.Today()));
    }
    catch (RuleException e)
    {
        return Results.Conflict(new { error = e.Message });
    }
}

app.MapGet("/health", () => Results.Ok(new { status = "ok" }));
app.MapGet("/api/requests", (Store s) =>
    s.All().OrderBy(r => r.Status != "open").ThenBy(r => Clock.Due(r.Received, r.ExtensionReason is not null)).Select(r => View(r, s.Today())));
app.MapPost("/api/reset", (Store s) => { s.Reset(); return Results.NoContent(); });
app.MapPost("/api/requests/{id:int}/sign", (int id, SignBody b, Store s) => Apply(s, id, r => Rules.Sign(r, b.Discipline)));
app.MapPost("/api/requests/{id:int}/extend", (int id, ReasonBody b, Store s) => Apply(s, id, r => Rules.Extend(r, b.Reason, s.Today())));
app.MapPost("/api/requests/{id:int}/decide", (int id, DecideBody b, Store s) => Apply(s, id, r => Rules.Decide(r, b.Approve, b.Reason, s.Today())));
app.MapPost("/api/requests/{id:int}/letter", async (int id, Store s, IModel model) =>
{
    var found = s.Find(id);
    if (found is null) return Results.NotFound();
    if (found.Status == "open") return Results.Conflict(new { error = "Record the decision before drafting the letter." });
    var draft = await Letters.Write(found, model);
    Draft? kept = null;
    var result = Apply(s, id, r =>
    {
        if (r.Status != found.Status) throw new RuleException("The request changed while the letter was being written.");
        r.Letter = draft.Text;
        r.LetterApproved = false;
        r.Audit.Add($"Letter drafted. {draft.Source}");
        kept = draft;
    });
    return kept is null ? result : Results.Ok(new { draft.Source, request = View(s.Find(id)!, s.Today()) });
});
app.MapPost("/api/requests/{id:int}/letter/approve", (int id, Store s) => Apply(s, id, r =>
{
    if (r.Letter is null) throw new RuleException("There is no letter to approve.");
    if (r.LetterApproved) throw new RuleException("The letter is already approved.");
    r.LetterApproved = true;
    r.Audit.Add("Letter approved by a person");
}));
app.MapGet("/api/rewrite-check", (Store s) => Seed.History(s.Today()).Select(h =>
{
    var old = Clock.LegacyDue(h.Received, h.Extended);
    var now = Clock.Due(h.Received, h.Extended);
    return new { h.Id, h.Received, receivedDay = h.Received.DayOfWeek.ToString(), h.Extended, legacyDue = old, newDue = now, daysLate = old.DayNumber - now.DayNumber };
}));
app.Run();

public sealed record SignBody(string Discipline);
public sealed record ReasonBody(string? Reason);
public sealed record DecideBody(bool Approve, string? Reason);
public partial class Program;
