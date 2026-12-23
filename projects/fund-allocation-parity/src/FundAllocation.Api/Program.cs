using FundAllocation;

var builder = WebApplication.CreateBuilder(args);
builder.Services.AddSingleton(sp => new Desk(
    sp.GetRequiredService<IConfiguration>()["DatabasePath"] ?? Path.Combine(Path.GetTempPath(), "fund-allocation.db")));
var app = builder.Build();

app.Use(async (context, next) =>
{
    try { await next(); }
    catch (Refused e)
    {
        context.Response.StatusCode = e.Status;
        await context.Response.WriteAsJsonAsync(new { error = e.Message });
    }
});
app.UseDefaultFiles();
app.UseStaticFiles();

app.MapGet("/health", () => new { status = "ok" });
app.MapGet("/api/state", (Desk desk) => desk.State());
app.MapPost("/api/decisions", (DecisionRequest r, Desk desk) => { desk.Decide(r.Cause, r.Adopt, r.Reason); return desk.State(); });
app.MapPost("/api/calls/{id}/post", (string id, Desk desk) => { desk.Post(id); return desk.State(); });
app.MapPost("/api/records/{id:long}/replay", (long id, Desk desk) => desk.Replay(id));
app.MapPost("/api/records/{id:long}/overwrite", (long id, Desk desk) => new { refusal = desk.Overwrite(id) });
app.MapPost("/api/investors/{id}/commitment", (string id, CommitmentRequest r, Desk desk) => { desk.SetCommitment(id, r.Amount); return desk.State(); });
app.MapPost("/api/reset", (Desk desk) => { desk.Reset(); return desk.State(); });

app.Run();

record DecisionRequest(string Cause, bool Adopt, string? Reason);
record CommitmentRequest(decimal Amount);

public partial class Program;
