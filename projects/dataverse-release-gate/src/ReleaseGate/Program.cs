using System.Text.Json;
using ReleaseGate;

var builder = WebApplication.CreateBuilder(args);
builder.WebHost.ConfigureKestrel(o => o.Limits.MaxRequestBodySize = 64 * 1024);
var port = Environment.GetEnvironmentVariable("PORT") ?? "8080";
builder.WebHost.UseUrls($"http://0.0.0.0:{port}");
var app = builder.Build();

app.UseDefaultFiles();
app.UseStaticFiles();

IResult Bad(string message) => Results.BadRequest(new { error = message });

bool Valid(Release? r, string? target) =>
    r is { Tables: not null, AlreadyInTarget: not null, Flows: not null, Plugins: not null, Roles: not null,
        EnvironmentVariables: not null, Integrations: not null, Agents: not null, Uses: not null, Title: not null }
    && Gate.Targets.Contains(target);

IResult Guard(Func<IResult> work)
{
    try { return work(); }
    catch (Exception e) when (e is ArgumentException or NullReferenceException or InvalidOperationException)
    {
        return Bad("The manifest has a missing or duplicated field.");
    }
}

app.MapGet("/health", () => Results.Ok(new { status = "ok" }));
app.MapGet("/api/samples", () => new { releases = Samples.All, users = Access.Users, units = Access.Units, actions = Access.Actions, targets = Gate.Targets });
app.MapPost("/api/review", (Request q) => Guard(() => Valid(q.Release, q.Target)
    ? Results.Ok(Gate.Run(q.Release!, q.Target!))
    : Bad("Send a complete release manifest and a target of Test or Prod.")));
app.MapPost("/api/fix", (Request q) => Guard(() => Valid(q.Release, q.Target) && q.FindingId is not null
    ? Results.Ok(Gate.Fix(q.Release!, q.FindingId, q.Target!))
    : Bad("Send a release, a target and a finding id.")));
app.MapPost("/api/record", (Request q) => Guard(() => Valid(q.Release, q.Target)
    ? Results.Text(Gate.DesignRecord(q.Release!, q.Target!), "text/markdown")
    : Bad("Send a complete release manifest and a target of Test or Prod.")));
app.MapPost("/api/access", (AccessRequest q) => Guard(() =>
    q.Release?.Roles is not null && Access.Users.Any(u => u.Name == q.User) && Access.Actions.Contains(q.Action) && q.Table is not null
        ? Results.Ok(Access.Check(q.Release, q.User!, q.Table, q.Action!))
        : Bad("Unknown user, table or action.")));

app.Run();

public record Request(Release? Release, string? Target, string? FindingId);
public record AccessRequest(Release? Release, string? User, string? Table, string? Action);
public partial class Program;
