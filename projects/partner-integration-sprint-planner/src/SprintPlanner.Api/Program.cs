using SprintPlanner;

var builder = WebApplication.CreateBuilder(args);
var path = builder.Configuration["Database"] ?? Path.Combine(Path.GetTempPath(), "sprint-planner.db");
builder.Services.AddSingleton(_ => new Store(path));

var app = builder.Build();
app.UseDefaultFiles();
app.UseStaticFiles();

static object View(Store s)
{
    var items = s.Items();
    var people = s.People();
    var draft = Planner.Fill(items, people, Sprints.Current);
    return new
    {
        sprint = new { number = Sprints.Current, ends = Sprints.Ends(Sprints.Current) },
        items,
        people = people.Select(p => new
        {
            p.Id, p.Name, p.Team, p.Days,
            capacity = Planner.Capacity(p),
            load = items.Where(i => i.InSprint && !i.Done && i.Assignee == p.Id).Sum(i => i.Points),
        }),
        problems = Planner.Check(items, people),
        roadmap = Planner.Roadmap(items, people, s.Objectives()),
        // Why an uncommitted item would stay out if the sprint were planned by rank now.
        left = draft.Left,
    };
}

static IResult Change(Store s, Func<IResult?> change)
{
    lock (s.Gate)
    {
        return change() ?? Results.Ok(View(s));
    }
}

app.MapGet("/health", (Store s) => new { status = "ok", items = s.Items().Count });
app.MapGet("/api/board", (Store s) => Change(s, () => null));
app.MapPost("/api/reset", (Store s) => Change(s, () => { s.Reset(); return null; }));
app.MapPost("/api/sprint/plan", (Store s) => Change(s, () =>
{
    s.Apply(Planner.Fill(s.Items(), s.People(), Sprints.Current));
    return null;
}));

app.MapPatch("/api/items/{id}", (string id, Commitment body, Store s) => Change(s, () =>
{
    var item = s.Items().FirstOrDefault(i => i.Id == id);
    if (item is null) return Results.NotFound(new { error = "No such item" });
    if (body.Assignee is { } who && s.People().All(p => p.Id != who || p.Team != item.Team))
        return Results.BadRequest(new { error = $"{id} can only be delegated inside {item.Team}" });
    s.Commit(id, body.InSprint, body.Assignee);
    return null;
}));

app.MapPost("/api/items/{id}/up", (string id, Store s) => Change(s, () =>
{
    var items = s.Items();
    var at = items.FindIndex(i => i.Id == id);
    if (at < 0) return Results.NotFound(new { error = "No such item" });
    if (at > 0)
    {
        s.SetRank(id, items[at - 1].Rank);
        s.SetRank(items[at - 1].Id, items[at].Rank);
    }
    return null;
}));

app.MapPatch("/api/people/{id}", (string id, Availability body, Store s) => Change(s, () =>
{
    if (s.People().All(p => p.Id != id)) return Results.NotFound(new { error = "No such person" });
    if (body.Days is < 0 or > 10) return Results.BadRequest(new { error = "Days must be 0 to 10" });
    s.SetDays(id, body.Days);
    return null;
}));

app.Run();

public record Commitment(bool InSprint, string? Assignee);
public record Availability(int Days);
public partial class Program;
