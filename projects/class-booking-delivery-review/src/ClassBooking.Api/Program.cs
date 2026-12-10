using ClassBooking.Api;

var builder = WebApplication.CreateBuilder(args);
var app = builder.Build();
var http = new HttpClient { Timeout = TimeSpan.FromSeconds(60) };
var gateway = Environment.GetEnvironmentVariable("LLM_GATEWAY_URL");

app.UseDefaultFiles();
app.UseStaticFiles();

app.MapGet("/health", () => Results.Ok(new { status = "ok" }));

app.MapPost("/api/scenarios/{name}", (string name) => name switch
{
    "retry-unprotected" => Results.Ok(Scenarios.Retry(protect: false)),
    "retry-protected" => Results.Ok(Scenarios.Retry(protect: true)),
    "rush" => Results.Ok(Scenarios.Rush()),
    "cancel" => Results.Ok(Scenarios.Cancel()),
    _ => Results.NotFound(),
});

app.MapGet("/api/teams", () => Delivery.Teams.Select(Delivery.Evaluate));

app.MapPost("/api/teams/{id}/coach", async (string id, HttpContext ctx) =>
{
    var team = Delivery.Teams.FirstOrDefault(t => t.Id == id);
    if (team is null) return Results.NotFound();
    var visitor = ctx.Request.Headers["x-forwarded-for"].ToString().Split(',')[0].Trim();
    return Results.Ok(await Coach.Ask(http, gateway, Delivery.Evaluate(team), visitor, ctx.RequestAborted));
});

app.MapPost("/api/teams/{id}/bad-draft", (string id) =>
{
    var team = Delivery.Teams.FirstOrDefault(t => t.Id == id);
    if (team is null) return Results.NotFound();
    var review = Delivery.Evaluate(team);
    var bad = new Draft(review.Misses.Count == 0 ? "none" : review.Misses[0].Key,
        "Your team's failure rate has climbed to 63 percent.", ["Why is this happening?"]);
    return Results.Ok(new { bad, rejected = Coach.Check(review, bad) });
});

app.Run();
