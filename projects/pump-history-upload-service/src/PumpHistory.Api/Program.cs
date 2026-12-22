using System.Text.RegularExpressions;
using Npgsql;
using PumpHistory;

var builder = WebApplication.CreateBuilder(args);
builder.WebHost.ConfigureKestrel(k => k.Limits.MaxRequestBodySize = 512 * 1024);
var url = Environment.GetEnvironmentVariable("DATABASE_URL") ?? throw new InvalidOperationException("DATABASE_URL is not set");
builder.Services.AddSingleton(_ => Database.Open(url));
builder.Services.AddSingleton<IRawStore>(_ => new LiteRawStore(
    builder.Configuration["RawStorePath"] ?? Path.Combine(Path.GetTempPath(), "raw-uploads.db")));
builder.Services.AddSingleton(TimeProvider.System);
builder.Services.AddSingleton<UploadService>();
if (builder.Configuration["Worker"] != "off") builder.Services.AddHostedService<Worker>();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen();

var app = builder.Build();
var uploads = app.Services.GetRequiredService<UploadService>();
await uploads.Init();
// The raw store lives in the container, so rows left in an external database would have no document.
if (app.Configuration["KeepData"] != "true") await uploads.Reset();

app.UseDefaultFiles();
app.UseStaticFiles();
app.UseSwagger();
app.UseSwaggerUI();

app.MapGet("/health", () => Results.Ok(new { status = "ok" }));
app.MapGet("/ready", async (NpgsqlDataSource db) =>
{
    await using var cmd = db.CreateCommand("select 1");
    await cmd.ExecuteScalarAsync();
    return Results.Ok(new { status = "ready" });
});

var api = app.MapGroup("/api");

async Task<IResult> Accept(Upload upload)
{
    if (await uploads.Full()) return Results.Problem("The demo holds 100 uploads. Press Reset.", statusCode: 429);
    var id = await uploads.Enqueue(upload);
    return Results.Accepted($"/api/uploads/{id}", new { id });
}

api.MapPost("/uploads", async (Upload upload) =>
{
    var errors = new Dictionary<string, string[]>();
    if (upload.DeviceSerial is null || !Regex.IsMatch(upload.DeviceSerial, "^PUMP-[0-9]{6}$")) errors["deviceSerial"] = ["expected PUMP- and six digits"];
    if (upload.PatientId is null || !Regex.IsMatch(upload.PatientId, "^patient-[0-9]{3}$")) errors["patientId"] = ["expected patient- and three digits"];
    if (upload.Events is null || upload.Events.Count is 0 or > Rules.MaxEventsPerUpload) errors["events"] = [$"send 1 to {Rules.MaxEventsPerUpload} records"];
    return errors.Count > 0 ? Results.ValidationProblem(errors) : await Accept(upload);
});

api.MapGet("/uploads", () => uploads.Uploads());
api.MapGet("/uploads/{id:guid}", async (Guid id) =>
    (await uploads.Uploads(id)).FirstOrDefault() is { } u ? Results.Ok(u) : Results.NotFound());
api.MapGet("/uploads/{id:guid}/document", (Guid id, IRawStore raw) =>
    raw.Get(id) is { } d ? Results.Ok(d) : Results.NotFound());
api.MapPost("/uploads/{id:guid}/replay", async (Guid id) =>
    await uploads.Replay(id) ? Results.Accepted($"/api/uploads/{id}") : Results.Conflict(new { error = "only a dead-lettered upload can be replayed" }));

api.MapGet("/patients", () => SampleData.Patients.Select(p => new { p.Id, p.DeviceSerial }));
api.MapGet("/patients/{id}/report", async (string id) =>
    SampleData.Patients.Any(p => p.Id == id) ? Results.Ok(await uploads.Report(id)) : Results.NotFound());

api.MapGet("/parser", () => new { version = uploads.ParserVersion });
api.MapPost("/demo/parser", () => { uploads.ParserVersion = 2; return new { version = uploads.ParserVersion }; });
api.MapPost("/demo/upload", async (string patient, string scenario, TimeProvider clock) =>
{
    var p = SampleData.Patients.FirstOrDefault(x => x.Id == patient);
    return p is null || !SampleData.Scenarios.Contains(scenario)
        ? Results.NotFound()
        : await Accept(SampleData.Build(p, scenario, clock.GetUtcNow()));
});
api.MapPost("/demo/reset", async () => { await uploads.Reset(); return Results.NoContent(); });

app.Run();

public partial class Program;
