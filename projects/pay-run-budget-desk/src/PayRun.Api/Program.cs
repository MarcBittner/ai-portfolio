using PayRun;

var builder = WebApplication.CreateBuilder(args);
var app = builder.Build();
var ops = new Ops(Data.Build());

app.MapGet("/health", () => Results.Ok(new { status = "ok" }));
app.MapGet("/api/desk", () => new { ops = Ops.All, clients = Data.Clients });
app.MapGet("/api/run", (HttpContext ctx, string? op, string? fixes, string? budget) =>
{
    ctx.Response.Headers.CacheControl = "no-store";
    return Ops.Validate(op, fixes, budget, out var found, out var chosen, out var limit) is { } error
        ? Results.BadRequest(new { error })
        : Results.Ok(ops.Run(found, chosen, limit));
});

app.UseDefaultFiles();
app.UseStaticFiles();
app.Run();
