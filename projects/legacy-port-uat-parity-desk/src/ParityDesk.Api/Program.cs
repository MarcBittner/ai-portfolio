using System.Text.RegularExpressions;
using ParityDesk.Api;

var builder = WebApplication.CreateBuilder(args);
builder.Services.AddSingleton<Store>();
var app = builder.Build();

app.UseDefaultFiles();
app.UseStaticFiles();

static string Client(HttpContext ctx)
{
    var id = ctx.Request.Headers["x-client"].ToString();
    return Regex.IsMatch(id, "^[a-zA-Z0-9-]{1,40}$") ? id : "anon";
}

app.MapGet("/health", () => Results.Ok(new { status = "ok", claims = Spec.Claims.Length, requirements = Spec.Requirements.Length }));

app.MapGet("/api/map", (Store s) => new
{
    purpose = "Pay each claimant the correct monthly benefit after any late-filing reduction and recovery of earlier overpayments.",
    goals = new[] { "Same money from the web screen as from the Winforms form", "Every rule written down and agreed with the claims office", "Every defect found in acceptance testing traced to one rule" },
    rules = Spec.CodeMap,
    tables = s.Tables()
});

app.MapGet("/api/requirements", (HttpContext ctx, Store s) =>
{
    var notes = s.Notes(Client(ctx));
    return Spec.Requirements.Select(r => new { r.Id, r.Statement, r.LegacySource, r.Acceptance, r.Category, notes = notes.GetValueOrDefault(r.Id) ?? new List<string>() });
});

app.MapPost("/api/requirements/{id}/note", (string id, NoteIn body, HttpContext ctx, Store s) =>
{
    if (Spec.Requirements.All(r => r.Id != id)) return Results.NotFound(new { detail = "unknown requirement" });
    var text = (body.Text ?? "").Trim();
    if (text.Length is 0 or > 300) return Results.UnprocessableEntity(new { detail = "note must be 1 to 300 characters" });
    s.Add(Client(ctx), "note", id, text);
    return Results.Ok(new { ok = true });
});

app.MapGet("/api/parity", (HttpContext ctx, Store s) =>
{
    var rows = Spec.Parity(s.Params(), s.Fixes(Client(ctx)));
    return new { rows, mismatches = rows.Count(r => !r.Match), total = rows.Length };
});

app.MapGet("/api/defects", (HttpContext ctx, Store s) => Spec.Defects(s.Params(), s.Fixes(Client(ctx))));

app.MapPost("/api/defects/{id}/resolve", (string id, HttpContext ctx, Store s) =>
{
    var rule = "R" + id.Replace("UAT-", "");
    var client = Client(ctx);
    var d = Spec.Defects(s.Params(), s.Fixes(client)).FirstOrDefault(x => x.Rule == rule);
    if (d is null) return Results.NotFound(new { detail = "unknown defect" });
    s.Add(client, "resolve", rule, d.Fix);
    var rows = Spec.Parity(s.Params(), s.Fixes(client));
    return Results.Ok(new { mismatches = rows.Count(r => !r.Match), total = rows.Length });
});

app.MapPost("/api/reset", (HttpContext ctx, Store s) =>
{
    s.Add(Client(ctx), "reset", "-");
    return Results.Ok(new { ok = true });
});

app.MapGet("/api/log", (HttpContext ctx, Store s) => s.Log(Client(ctx)));
app.MapGet("/api/sql", () => SqlScripts.All);
app.MapGet("/api/params", (Store s) => s.Params());

app.Run();

public record NoteIn(string? Text);
public partial class Program;
