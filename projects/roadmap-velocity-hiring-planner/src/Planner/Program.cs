using Planner.Data;
using Planner.Domain;

var builder = WebApplication.CreateBuilder(args);
var connectionString = Environment.GetEnvironmentVariable("DATABASE_CONNECTION")
    ?? "Server=127.0.0.1;Port=3306;User ID=planner;Password=planner;Database=planner";
builder.Services.AddSingleton(new Store(connectionString));
builder.WebHost.UseUrls($"http://0.0.0.0:{Environment.GetEnvironmentVariable("PORT") ?? "8080"}");

var app = builder.Build();
var store = app.Services.GetRequiredService<Store>();
await store.Reset();

// One writer at a time: a change reads the plan, edits it and writes it back.
var writing = new SemaphoreSlim(1, 1);

async Task<T> Locked<T>(Func<Task<T>> work)
{
    await writing.WaitAsync();
    try { return await work(); }
    finally { writing.Release(); }
}

async Task<object> Board()
{
    var (inputs, plan) = await store.Load();
    var forecast = Forecaster.Run(inputs, plan);
    var (about, options) = Planning.Options(inputs, plan);
    var last = await store.LastReport();
    return new
    {
        Sprints = Enumerable.Range(1, Forecaster.Horizon).Select(s => new { Sprint = s, Ends = StatusReport.Day(s) }),
        Forecaster.EarliestHireSprint,
        inputs.Engineers,
        Items = plan.Order.Select(id =>
        {
            var item = inputs.Items.Single(i => i.Id == id);
            var f = forecast.Items.Single(x => x.ItemId == id);
            return new
            {
                item.Id, item.Name, item.Customer, item.Promised, item.Points,
                Target = StatusReport.Day(item.TargetSprint),
                f.Status, f.HeldUpBy,
                Typical = f.Status == "Deferred" ? null : StatusReport.Day(f.TypicalSprint),
                Slow = f.Status == "Deferred" ? null : StatusReport.Day(f.SlowSprint),
            };
        }),
        forecast.Streams,
        Summary = new { forecast.OnTrack, forecast.AtRisk, forecast.Misses, Deferred = plan.Deferred.Count, forecast.PromisedLate },
        plan.Hires,
        plan.Transfers,
        About = about,
        Options = options,
        Report = StatusReport.Write(inputs, plan, last?.Statuses),
        LastSent = last is null ? null : new { last.Id, last.Body },
    };
}

app.UseDefaultFiles();
app.UseStaticFiles();

app.MapGet("/health", async () => await store.Ping() ? Results.Ok(new { status = "ok" }) : Results.StatusCode(503));
app.MapGet("/api/board", Board);

app.MapPost("/api/plan", (Change change) => Locked(async () =>
{
    var (inputs, plan) = await store.Load();
    try { await store.Save(Planning.Apply(inputs, plan, change)); }
    catch (ArgumentException error) { return Results.BadRequest(new { error = error.Message }); }
    return Results.Ok(await Board());
}));

app.MapPost("/api/report", () => Locked(async () =>
{
    var (inputs, plan) = await store.Load();
    var last = await store.LastReport();
    var statuses = Forecaster.Run(inputs, plan).Items.ToDictionary(f => f.ItemId, f => f.Status);
    await store.AddReport(StatusReport.Write(inputs, plan, last?.Statuses), statuses);
    return Results.Ok(await Board());
}));

app.MapPost("/api/reset", () => Locked(async () =>
{
    await store.Reset();
    return Results.Ok(await Board());
}));

app.Run();

public partial class Program;
