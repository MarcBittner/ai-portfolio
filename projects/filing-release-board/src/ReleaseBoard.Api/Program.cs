using ReleaseBoard;

var builder = WebApplication.CreateBuilder(args);
var sql = builder.Configuration.GetConnectionString("Sql");
builder.Services.AddSingleton<IBoardStore>(_ => string.IsNullOrWhiteSpace(sql) ? new MemoryStore() : new SqlStore(sql));

var app = builder.Build();
app.Use(async (context, next) =>
{
    try
    {
        await next(context);
    }
    catch (Refused r)
    {
        context.Response.StatusCode = r.Status;
        await context.Response.WriteAsJsonAsync(new { error = r.Message, blockers = r.Blockers });
    }
});
app.UseDefaultFiles();
app.UseStaticFiles();

app.MapGet("/health", (IBoardStore store) => new { status = "ok", store = store.Kind });

var teams = app.MapGroup("/api/teams/{team}").AddEndpointFilter(async (context, next) =>
    Seed.Teams.ContainsKey((string)context.HttpContext.Request.RouteValues["team"]!)
        ? await next(context)
        : Results.NotFound(new { error = "No such team" }));

static object View(Board b)
{
    var plan = Planner.Plan(b);
    return new { board = b, plan, loads = Planner.Loads(b, plan), readiness = Planner.Check(b, plan) };
}

static string Role(HttpRequest r) => r.Headers["X-Role"].FirstOrDefault() ?? "developer";

teams.MapGet("/board", (string team, IBoardStore s) => View(s.Get(team)));
teams.MapPost("/reset", (string team, IBoardStore s) => View(s.Reset(team)));
teams.MapPatch("/developers/{id}", (string team, string id, DaysBody body, HttpRequest r, IBoardStore s) =>
    View(s.Update(team, b => Actions.SetDays(b, Role(r), id, body.Days))));
teams.MapPatch("/release", (string team, ReleaseBody body, HttpRequest r, IBoardStore s) =>
    View(s.Update(team, b => Actions.SetRelease(b, Role(r), body.QaDays, body.RollbackPlan))));
teams.MapPatch("/items/{id}", (string team, string id, ReadyBody body, HttpRequest r, IBoardStore s) =>
    View(s.Update(team, b => Actions.SetReady(b, Role(r), id, body.CriteriaAgreed, body.VendorReady))));
teams.MapPost("/items/{id}/move", (string team, string id, MoveBody body, HttpRequest r, IBoardStore s) =>
    View(s.Update(team, b => Actions.Move(b, Role(r), id, body.Step))));
teams.MapPost("/items/{id}/review", (string team, string id, HttpRequest r, IBoardStore s) =>
    View(s.Update(team, b => Actions.Review(b, Role(r), id))));
teams.MapPost("/items/{id}/pass", (string team, string id, HttpRequest r, IBoardStore s) =>
    View(s.Update(team, b => Actions.Pass(b, Role(r), id))));
teams.MapPost("/defects/{id}/fix", (string team, string id, HttpRequest r, IBoardStore s) =>
    View(s.Update(team, b => Actions.Fix(b, Role(r), id))));
teams.MapPost("/decision", (string team, DecisionBody body, HttpRequest r, IBoardStore s) =>
    View(s.Update(team, b => Actions.Decide(b, Role(r), body.Call, body.Note, DateTimeOffset.UtcNow))));

app.Run();

record DaysBody(int Days);
record ReleaseBody(int? QaDays, string? RollbackPlan);
record ReadyBody(bool? CriteriaAgreed, bool? VendorReady);
record MoveBody(int Step);
record DecisionBody(string Call, string? Note);

public partial class Program;
