using FundDesk.Api;

var builder = WebApplication.CreateBuilder(args);
var app = builder.Build();

app.UseDefaultFiles();
app.UseStaticFiles();

app.MapGet("/health", () => Results.Ok(new { status = "ok" }));

app.MapPost("/api/scenarios/{name}", (string name) => name switch
{
    "retry-unprotected" => Results.Ok(Scenarios.Retry(protect: false)),
    "retry-protected" => Results.Ok(Scenarios.Retry(protect: true)),
    "rush" => Results.Ok(Scenarios.Rush(40)),
    _ => Results.NotFound(),
});

app.MapGet("/api/pledge", (long cents, int count) =>
    cents > 0 && cents <= 100_000_000 && count is >= 1 and <= 120 ? Results.Ok(Scenarios.Pledge(cents, count)) : Results.BadRequest());

app.MapGet("/api/design/sample/{v:int}", (int v) => Results.Text(v == 1 ? Reviews.DocV1 : Reviews.DocV2));

app.MapPost("/api/design/review", (DocRequest r) =>
    r.Doc is { Length: > 0 and <= 20000 } ? Results.Ok(Reviews.ReviewDoc(r.Doc, r.Round, r.PreviouslyOpen)) : Results.BadRequest());

app.MapGet("/api/code/sample", () => Results.Text(Reviews.CodeSample));

app.MapPost("/api/code/review", (CodeRequest r) =>
    r.Code is { Length: > 0 and <= 20000 } ? Results.Ok(Reviews.ReviewCode(r.Code)) : Results.BadRequest());

app.Run();

record DocRequest(string Doc, int Round, List<string>? PreviouslyOpen);
record CodeRequest(string Code);
