using FlowDesk;

var builder = WebApplication.CreateBuilder(args);
var port = Environment.GetEnvironmentVariable("PORT");
if (port is not null) builder.WebHost.UseUrls($"http://0.0.0.0:{port}");
var app = builder.Build();

app.UseDefaultFiles();
app.UseStaticFiles();

app.MapGet("/health", () => Results.Ok(new { status = "ok" }));
app.MapGet("/api/cases", () => Desk.Queue());
app.MapGet("/api/cases/{id}", (string id) => Cases.Find(id) is { } c ? Results.Ok(Desk.Open(c)) : Results.NotFound());
app.MapPost("/api/cases/{id}/replay", (string id, bool fix) =>
    Cases.Find(id) is { } c ? Results.Ok(Desk.Replay(c, fix)) : Results.NotFound());
app.MapPost("/api/cases/{id}/promote", (string id, bool fix) =>
{
    if (Cases.Find(id) is not { } c) return Results.NotFound();
    var release = Desk.Promote(c, fix);
    return release.Promoted ? Results.Ok(release) : Results.Conflict(release);
});

app.Run();
