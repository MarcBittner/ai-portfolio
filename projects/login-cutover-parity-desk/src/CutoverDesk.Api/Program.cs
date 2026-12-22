using System.Text.Json;
using CutoverDesk.Api;

var builder = WebApplication.CreateBuilder(args);
builder.Services.ConfigureHttpJsonOptions(o => o.SerializerOptions.PropertyNamingPolicy = JsonNamingPolicy.SnakeCaseLower);
builder.Services.AddSingleton<Desk>();
builder.Services.AddSingleton(sp => new Proposer(sp.GetRequiredService<Desk>(),
    new HttpClient { Timeout = TimeSpan.FromSeconds(45) }, Environment.GetEnvironmentVariable("LLM_GATEWAY_URL")));
var app = builder.Build();

app.UseDefaultFiles();
app.UseStaticFiles();

IResult NotFound() => Results.NotFound(new { detail = "not found" });
bool Known(string agency) => Seed.Agencies.Any(a => a.Id == agency);
IResult Done(string? problem) => problem is null ? Results.Ok(new { ok = true }) : Results.Conflict(new { detail = problem });

app.MapGet("/health", () => Results.Ok(new { status = "ok" }));
app.MapGet("/{issuer}/.well-known/jwks.json", (string issuer, Desk d) =>
    issuer == d.Legacy.Name ? Results.Ok(d.Legacy.Jwks()) : issuer == d.Modern.Name ? Results.Ok(d.Modern.Jwks()) : NotFound());

app.MapGet("/api/state", (Desk d) => d.State());
app.MapPost("/api/reset", (Desk d) => { d.Reset(); return Results.Ok(new { ok = true }); });
app.MapPost("/api/agencies/{id}/parity", async (string id, Desk d) => Known(id) ? Results.Ok(await d.RunParity(id)) : NotFound());
app.MapPost("/api/agencies/{id}/propose", async (string id, bool? model, Proposer p, HttpContext ctx) =>
    Known(id)
        ? Results.Ok(await p.Propose(id, model ?? true, ctx.Request.Headers["x-forwarded-for"].ToString().Split(',')[0].Trim(), ctx.RequestAborted))
        : NotFound());
app.MapPost("/api/agencies/{id}/mapping", (string id, Mapping m, Desk d) =>
{
    if (!Known(id)) return NotFound();
    if (m.RoleMap is null || m.RoleMap.Count > 10 || m.RoleMap.Any(r => !Policy.LegacyRoles.ContainsKey(r.Key) || r.Value is null || !Policy.NewRoles.ContainsKey(r.Value)))
        return Results.UnprocessableEntity(new { detail = "unknown role in mapping" });
    return Done(d.Apply(id, m));
});
app.MapPost("/api/agencies/{id}/cutover", (string id, Desk d) => Known(id) ? Done(d.Cutover(id)) : NotFound());
app.MapPost("/api/agencies/{id}/rollback", (string id, Desk d) => Known(id) ? Done(d.Rollback(id)) : NotFound());

app.MapPost("/api/access", async (AccessIn body, Desk d) =>
{
    var user = Seed.Users.FirstOrDefault(u => u.Id == body.UserId);
    var client = Seed.Clients.FirstOrDefault(c => c.Id == body.ClientId);
    if (user is null || client is null || body.Action is null || !Actions.All.ContainsKey(body.Action)) return NotFound();
    return Results.Ok(await d.Access(user, body.Action, client, body.OldToken));
});

app.MapPost("/api/session/signin", (SignIn body, Desk d) =>
    Seed.Users.FirstOrDefault(u => u.Id == body.UserId) is { } user ? Results.Ok(d.SignIn(user)) : NotFound());
app.MapPost("/api/session/refresh", (RefreshIn body, Desk d) => Results.Ok(d.Refresh(body.Token ?? "")));

app.Run();

public record AccessIn(string? UserId, string? Action, string? ClientId, bool OldToken = false);
public record SignIn(string? UserId);
public record RefreshIn(string? Token);

public partial class Program;
