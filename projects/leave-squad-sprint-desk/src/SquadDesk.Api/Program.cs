using SquadDesk.Api;

var app = WebApplication.CreateBuilder(args).Build();
var squad = new Squad();
var http = new HttpClient { Timeout = TimeSpan.FromSeconds(40) };
var gateway = Environment.GetEnvironmentVariable("LLM_GATEWAY_URL");

app.UseDefaultFiles();
app.UseStaticFiles();

IResult After(bool ok) => ok ? Results.Ok(squad.Board()) : Results.Conflict(new { detail = "that change does not apply to this story" });

app.MapGet("/health", () => Results.Ok(new { status = "ok" }));
app.MapGet("/api/sprint", () => squad.Board());
app.MapPost("/api/stories/{id}/unblock", (string id) => After(squad.Unblock(id)));
app.MapPost("/api/stories/{id}/defer", (string id) => After(squad.Defer(id)));
app.MapPost("/api/stories/{id}/event", (string id) => After(squad.UseEvent(id)));
app.MapPost("/api/stories/{id}/assign/{engineer}", (string id, string engineer) => After(squad.Assign(id, engineer)));
app.MapPost("/api/reset", () => { squad.Reset(); return squad.Board(); });
app.MapGet("/api/replay/{design}", (string design) =>
    design is "overwrite" or "versioned" ? Results.Ok(Replay.Run(design)) : Results.NotFound());
app.MapPost("/api/update", Task<Draft> (HttpContext ctx) => Update.Write(
    squad.Board(), http, gateway, ctx.Request.Headers["x-forwarded-for"].ToString().Split(',')[0].Trim(), ctx.RequestAborted));

app.Run();

public partial class Program;
