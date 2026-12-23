using System.Text.Json.Serialization;
using Npgsql;
using Planner.Api;

var builder = WebApplication.CreateBuilder(args);
var url = Environment.GetEnvironmentVariable("DATABASE_URL")
          ?? throw new InvalidOperationException("DATABASE_URL is required");
builder.Services.AddSingleton(NpgsqlDataSource.Create(Store.ConnectionString(url)));
builder.Services.AddSingleton<Store>();
builder.Services.ConfigureHttpJsonOptions(o => o.SerializerOptions.Converters.Add(new JsonStringEnumConverter()));

var app = builder.Build();
await app.Services.GetRequiredService<Store>().InitAsync();
app.UseDefaultFiles();
app.UseStaticFiles();

static DateOnly Today() => DateOnly.FromDateTime(DateTime.UtcNow);

static async Task<(Employee Legacy, Checked Result, string Extract)?> Load(Store store, string id)
{
    var extract = await store.ExtractAsync(id);
    if (extract is null) return null;
    var legacy = LegacyExtract.Parse(extract);
    return (legacy, RecordCheck.Run(legacy, await store.PayrollAsync(id), await store.CorrectionsAsync(id), Today()), extract);
}

static string? Invalid(Scenario? s) =>
    s is null ? "A scenario is required."
    : !Enum.IsDefined(s.Survivor) ? "Unknown survivor election."
    : s.Date < Today() || s.Date > Today().AddYears(30) ? "Pick a retirement date between today and 30 years from now."
    : null;

static async Task<IResult> View(Store store, string id)
{
    if (await Load(store, id) is not var (_, result, extract)) return Results.NotFound();
    var (earliest, unreduced, at62) = Annuity.Milestones(result.Record, Today());
    return Results.Ok(new
    {
        result.Record.Id,
        result.Record.Title,
        result.Record.Plan,
        result.Record.BirthDate,
        result.Record.SickLeaveHours,
        Service = result.Record.Service.OrderBy(p => p.Start).Select(p => new { p.Start, p.End, p.Kind, p.Office, Counted = Annuity.Creditable(p) }),
        result.Findings,
        Milestones = new { Earliest = earliest, Unreduced = unreduced, At62 = at62 },
        LegacyExtract = extract,
    });
}

app.MapGet("/health", async (NpgsqlDataSource db) =>
{
    await using var cmd = db.CreateCommand("select 1");
    await cmd.ExecuteScalarAsync();
    return Results.Ok(new { status = "ok" });
});

app.MapGet("/api/employees", async (Store store) =>
    (await store.ExtractsAsync()).Select(LegacyExtract.Parse).Select(e => new { e.Id, e.Title, e.Plan }));

app.MapGet("/api/employees/{id}", View);

app.MapPost("/api/employees/{id}/estimates", async (Store store, string id, EstimateRequest request) =>
{
    if (request.Scenarios is not { Count: > 0 and <= 3 }) return Results.BadRequest(new { error = "Send one to three scenarios." });
    var error = request.Scenarios.Select(Invalid).FirstOrDefault(e => e is not null);
    if (error is not null) return Results.BadRequest(new { error });
    if (await Load(store, id) is not var (_, result, _)) return Results.NotFound();
    return Results.Ok(request.Scenarios.Select(s => Annuity.Calculate(result.Record, s.Date, s.Survivor)));
});

app.MapPut("/api/employees/{id}/corrections/{finding}", (Store store, string id, string finding) => Correct(store, id, finding, true));
app.MapDelete("/api/employees/{id}/corrections/{finding}", (Store store, string id, string finding) => Correct(store, id, finding, false));

app.MapPost("/api/employees/{id}/filing", async (Store store, string id, Scenario scenario) =>
{
    if (Invalid(scenario) is { } error) return Results.BadRequest(new { error });
    if (await Load(store, id) is not var (_, result, _)) return Results.NotFound();
    var open = result.Findings.Where(f => f.Blocking && !f.Resolved).Select(f => f.Title).ToList();
    if (open.Count > 0) return Results.Conflict(new { error = "Your record still has open items.", open });
    var estimate = Annuity.Calculate(result.Record, scenario.Date, scenario.Survivor);
    if (!estimate.Eligible) return Results.Conflict(new { error = "You are not eligible to retire on that date." });
    return Results.Ok(new
    {
        Form = result.Record.Plan == Plan.Fers ? "SF 3107" : "SF 2801",
        Documents = result.Findings.Where(f => f.Resolved).Select(f => f.Document),
        Estimate = estimate,
    });
});

app.MapPost("/api/reset", async (Store store) =>
{
    await store.ResetAsync();
    return Results.NoContent();
});

app.MapFallbackToFile("index.html");
app.Run();

static async Task<IResult> Correct(Store store, string id, string finding, bool on)
{
    if (await Load(store, id) is not var (_, result, _)) return Results.NotFound();
    if (!result.Findings.Any(f => f.Id == finding && f.Document is not null)) return Results.NotFound();
    await store.SetCorrectionAsync(id, finding, on);
    return await View(store, id);
}

public record Scenario(DateOnly Date, Survivor Survivor);
public record EstimateRequest(List<Scenario> Scenarios);
public partial class Program;
