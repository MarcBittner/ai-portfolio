using PremiumDesk;

var builder = WebApplication.CreateBuilder(args);
builder.Services.ConfigureHttpJsonOptions(o =>
    o.SerializerOptions.Converters.Add(new System.Text.Json.Serialization.JsonStringEnumConverter()));
var app = builder.Build();

app.MapGet("/health", () => Results.Ok(new { status = "ok" }));

app.MapGet("/api/tickets", () => Tickets.All.Select(t => new
{
    t.Id, t.Number, t.Severity, t.Title, t.Report, t.Design, t.Cause, t.Log, t.Repro,
    shipped = Rules.Source(t.Id, Variant.Shipped),
    quick = Rules.Source(t.Id, Variant.Quick),
    fix = Rules.Source(t.Id, Variant.Design),
}));

app.MapGet("/api/quote", (string vehicle, int miles, bool educator, DateOnly start, string? patched,
    HttpContext http, ILogger<Program> logger) =>
{
    var id = Guid.NewGuid().ToString("N")[..8];
    http.Response.Headers["X-Correlation-Id"] = id;
    var lines = new List<string>();
    void Log(string line)
    {
        lines.Add($"{DateTime.UtcNow:HH:mm:ss} [{id}] {line}");
        logger.LogInformation("{Id} {Line}", id, line);
    }

    if (!Quote.BasePremium.ContainsKey(vehicle) || miles is < 0 or > 100_000 || start.Year is < 2000 or > 2100)
        return Results.BadRequest(new { error = "vehicle must be sedan, suv or truck; miles 0 to 100000; year 2000 to 2100", log = lines });

    var set = (patched ?? "").Split(',', StringSplitOptions.RemoveEmptyEntries).ToHashSet();
    try
    {
        return Results.Ok(new { quote = Quote.Price(new(vehicle, miles, educator, start), set, Log), log = lines });
    }
    catch (ArgumentOutOfRangeException e)
    {
        Log($"ERROR {e.GetType().Name}: {e.Message}");
        return Results.Json(new { error = "the quote service failed", log = lines }, statusCode: 500);
    }
});

app.MapPost("/api/tickets/{id}/tests", (string id, Candidate c) =>
    Find(id) is null ? Results.NotFound() : Results.Ok(new
    {
        shipped = Tickets.Run(id, Variant.Shipped),
        candidate = Tickets.Run(id, c.Variant),
    }));

app.MapPost("/api/tickets/{id}/release", (string id, Candidate c) =>
{
    if (Find(id) is not { } ticket) return Results.NotFound();
    var results = Tickets.Run(id, c.Variant);
    var failed = results.Where(r => !r.Passed).ToArray();
    if (failed.Length > 0)
        return Results.Conflict(new
        {
            released = false,
            reason = $"{failed.Length} of {results.Length} unit tests fail",
            failed,
        });
    return Results.Ok(new
    {
        released = true,
        standup = $"""
            {ticket.Number} {ticket.Title}
            Cause: {ticket.Cause}
            Fix: released the design patch. {results.Length} of {results.Length} unit tests pass.
            Next: watch the application log for this error after release.
            Blockers: none.
            """,
    });
});

app.UseDefaultFiles();
app.UseStaticFiles();
app.Run();

static Ticket? Find(string id) => Tickets.All.FirstOrDefault(t => t.Id == id);

public sealed record Candidate(Variant Variant);
public partial class Program;
