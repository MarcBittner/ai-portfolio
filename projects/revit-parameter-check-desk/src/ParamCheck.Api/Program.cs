using ParamCheck;

var builder = WebApplication.CreateBuilder(args);
builder.WebHost.ConfigureKestrel(o => o.Limits.MaxRequestBodySize = 2_000_000);
var app = builder.Build();

app.MapGet("/health", () => Results.Ok(new { status = "ok" }));
app.MapGet("/api/sample", () => new { csv = Sample.Csv(), rules = Rules.All });

app.MapPost("/api/check", (CheckRequest request) => Guard(() =>
    Results.Ok(Rules.Check(Model.Read(request.Csv ?? ""), request.Rules))));

app.MapPost("/api/apply", (ApplyRequest request) => Guard(() =>
{
    var model = Model.Read(request.Csv ?? "");
    var changes = (request.Changes ?? []).ToList();
    if (changes.Count == 0 || changes.Any(c => c?.Old is null || c.New is null || !Changes.Parameters.Contains(c.Parameter)))
        throw new FormatException("Choose at least one change to Mark, TypeName or FireRating");
    var outcomes = model.Apply(changes);
    return Results.Ok(new { csv = model.Write(), changeList = Changes.Write(changes), outcomes });
}));

app.UseDefaultFiles();
app.UseStaticFiles();
app.Run();

static IResult Guard(Func<IResult> work)
{
    try { return work(); }
    catch (FormatException e) { return Results.BadRequest(new { error = e.Message }); }
}

public record CheckRequest(string? Csv, string[]? Rules);
public record ApplyRequest(string? Csv, Change[]? Changes);
