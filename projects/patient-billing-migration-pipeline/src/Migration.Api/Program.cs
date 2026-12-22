using Migration;

var builder = WebApplication.CreateBuilder(args);
builder.WebHost.ConfigureKestrel(o => o.Limits.MaxRequestBodySize = 200_000);
var app = builder.Build();
var db = Database.Open(Environment.GetEnvironmentVariable("DATABASE_URL") ?? "postgres://app@127.0.0.1:5432/postgres");
var pipeline = new Pipeline(db);
await pipeline.Init();

Customer? Find(string id) => SampleData.Customers.FirstOrDefault(c => c.Id == id);

app.UseDefaultFiles();
app.UseStaticFiles();
app.MapGet("/health", () => Results.Ok(new { status = "ok" }));
app.MapGet("/api/customers", () => SampleData.Customers);

app.MapPost("/api/run", async (RunRequest req) =>
    Find(req.Customer) is { } c
        ? Results.Ok(await pipeline.Run(c, SampleData.Export(c, req.Corrected), req.DryRun, req.Interrupt ? 2 : null))
        : Results.NotFound(new { error = "unknown customer" }));

app.MapGet("/api/contract", () => Contract.Files.Select(f => new { f.Name, f.Purpose, columns = f.Columns.Select(c => new { c.Name, c.Required, c.Rule, c.Example }) }));
app.MapGet("/api/contract/{file}.csv", (string file) =>
    Contract.Files.FirstOrDefault(f => f.Name == file) is { } spec
        ? Results.File(System.Text.Encoding.UTF8.GetBytes(spec.Template), "text/csv", $"{spec.Name}.csv")
        : Results.NotFound());
app.MapPost("/api/check", (CheckRequest req) =>
{
    var spec = Contract.Files.FirstOrDefault(f => f.Name == req.File);
    if (spec is null || req.Csv is null || req.Csv.Length > 20_000) return Results.BadRequest(new { error = "pick a file and paste up to 20,000 characters" });
    var (rows, rejects, error) = Contract.Check(spec, req.Csv, null, SampleData.Today);
    return Results.Ok(new { accepted = rows.Count, rejects, error });
});

app.MapGet("/api/onboarding", async () =>
{
    var rows = await Onboarding.All(db);
    return new { segments = Onboarding.Report(rows), rows };
});
app.MapPost("/api/live/{id}", async (string id) =>
{
    var c = Find(id);
    if (c is null) return Results.NotFound(new { error = "unknown customer" });
    return await Onboarding.Stamp(db, c.Id, "live", SampleData.Today)
        ? Results.Ok(new { live = true })
        : Results.Conflict(new { error = $"{c.Name} has no reconciled load yet, so it cannot go live." });
});
app.MapPost("/api/reset", async () => { await pipeline.Reset(); return Results.Ok(); });

app.Run();

record RunRequest(string Customer, bool DryRun, bool Corrected, bool Interrupt);
record CheckRequest(string File, string Csv);
