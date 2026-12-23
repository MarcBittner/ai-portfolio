using Gate;

var builder = WebApplication.CreateBuilder(args);
builder.WebHost.UseUrls($"http://0.0.0.0:{Environment.GetEnvironmentVariable("PORT") ?? "8080"}");
builder.Services.AddSingleton<Board>();
builder.Services.ConfigureHttpJsonOptions(o =>
    o.SerializerOptions.Converters.Add(new System.Text.Json.Serialization.JsonStringEnumConverter()));
var app = builder.Build();

app.UseDefaultFiles();
app.UseStaticFiles();

app.MapGet("/health", () => new { status = "ok" });
app.MapGet("/api/board", (Board board) => board.Snapshot());
app.MapGet("/api/tickets/{key}", (string key, Board board) =>
    Tickets.Find(key) is null ? Results.NotFound()
    : board.Last(key) is { } last ? Results.Ok(new { result = last.Result, status = last.Status })
    : Results.NoContent());
app.MapPost("/api/tickets/{key}/run", (string key, string? skill, Board board) =>
    Tickets.Find(key) is not { } ticket ? Results.NotFound()
    : !Parse(skill, out var s) ? Results.BadRequest(new { error = "skill must be v1 or v2" })
    : Results.Ok(new { result = board.Run(ticket, s), status = board.Last(key)!.Value.Status }));
app.MapPost("/api/tickets/{key}/review", (string key, bool approve, Board board) =>
    Tickets.Find(key) is not { } ticket ? Results.NotFound()
    : board.Review(ticket, approve) is { } status ? Results.Ok(new { status })
    : Results.Conflict(new { error = "Nothing is waiting for sign-off on this ticket." }));
app.MapGet("/api/evaluation", () => new[] { Evaluation.Measure(Skill.V1), Evaluation.Measure(Skill.V2) });
app.MapPost("/api/reset", (Board board) => { board.Reset(); return Results.NoContent(); });

app.Run();

static bool Parse(string? text, out Skill skill)
{
    skill = Skill.V2;
    return text is null || Enum.TryParse(text, true, out skill) && Enum.IsDefined(skill);
}

public partial class Program;
