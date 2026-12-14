using System.Text.Json;
using PayerDoc.Api;

var builder = WebApplication.CreateBuilder(args);
builder.Services.ConfigureHttpJsonOptions(o => o.SerializerOptions.PropertyNamingPolicy = JsonNamingPolicy.SnakeCaseLower);
var app = builder.Build();
var gateway = new Gateway(new HttpClient { Timeout = TimeSpan.FromSeconds(100) }, Environment.GetEnvironmentVariable("LLM_GATEWAY_URL"));

app.UseDefaultFiles();
app.UseStaticFiles();

app.MapGet("/health", () => Results.Ok(new { status = "ok", docs = Core.Docs.Count }));
app.MapGet("/api/config", () => new { llm_gateway = gateway.Configured, tiers = Core.Tiers });
app.MapGet("/api/docs", () => Core.Docs.Select(d => new { d.Id, d.Kind, d.Title, d.Text }));

app.MapPost("/api/process", async Task<IResult> (ProcessIn body, HttpContext ctx) =>
{
    var doc = !string.IsNullOrEmpty(body.DocId) ? Core.Docs.FirstOrDefault(d => d.Id == body.DocId)
        : !string.IsNullOrWhiteSpace(body.Text) ? new Doc("custom", body.Kind ?? "claim-note", "Pasted text", body.Text[..Math.Min(body.Text.Length, 4000)])
        : null;
    if (doc is null) return Results.UnprocessableEntity(new { detail = "doc_id or text required" });
    var visitor = ctx.Request.Headers["x-forwarded-for"].ToString().Split(',')[0].Trim();
    var r = await Core.Process(doc, body.Engine, (s, p) => gateway.Chat(s, p, visitor, ctx.RequestAborted));
    return Results.Ok(new
    {
        doc = new { r.Doc.Id, r.Doc.Kind, r.Doc.Title, r.Doc.Text },
        scrubbed = r.Scrubbed, hits = r.Hits.Select(h => new { h.Token, h.Type, h.Original }), leak = r.Leak,
        route = r.Route, summary = r.Summary, source = r.Source, audit = r.Audit,
    });
});

app.MapGet("/api/batch", async () =>
{
    var rows = new List<object>();
    decimal routed = 0, large = 0;
    foreach (var d in Core.Docs)
    {
        var r = await Core.Process(d, "offline", null);
        if (r.Route is null) continue;
        routed += r.Route.Cost; large += r.Route.LargeCost;
        rows.Add(new { d.Id, d.Title, tier = r.Route.Tier, model = r.Route.Model, r.Route.InTokens, r.Route.OutTokens, cost = r.Route.Cost, large_cost = r.Route.LargeCost, redactions = r.Hits.Count });
    }
    return new { rows, routed_cost = routed, all_large_cost = large, saved_pct = large == 0 ? 0 : Math.Round((double)((large - routed) / large) * 100, 1) };
});

app.Run();

public record ProcessIn(string? DocId, string? Text, string? Kind, string Engine = "offline");

public partial class Program;
