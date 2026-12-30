using System.Text.Json;
using ReplyDesk;

var builder = WebApplication.CreateBuilder(args);
builder.WebHost.ConfigureKestrel(o => o.Limits.MaxRequestBodySize = 16 * 1024);
var app = builder.Build();
var json = new JsonSerializerOptions(JsonSerializerDefaults.Web);

app.MapGet("/health", () => Results.Ok(new { status = "ok" }));
app.MapGet("/api/desk", () => new
{
    passages = Data.Passages,
    cases = Data.Cases.Select(c => new { c.Id, c.Title, c.From, c.Question }),
});

app.MapGet("/api/draft/{id}", async (string id, HttpContext ctx) =>
{
    var found = Data.Find(id);
    if (found is null) { ctx.Response.StatusCode = 404; return; }
    ctx.Response.ContentType = "text/event-stream";
    ctx.Response.Headers.CacheControl = "no-store";
    ctx.Response.Headers["X-Accel-Buffering"] = "no";
    async Task Send(string name, object data)
    {
        await ctx.Response.WriteAsync($"event: {name}\ndata: {JsonSerializer.Serialize(data, json)}\n\n", ctx.RequestAborted);
        await ctx.Response.Body.FlushAsync(ctx.RequestAborted);
    }
    foreach (var word in string.Join(' ', found.Draft.Select(s => s.Text)).Split(' ', StringSplitOptions.RemoveEmptyEntries))
    {
        await Send("token", new { text = word + " " });
        await Task.Delay(45, ctx.RequestAborted);
    }
    await Send("result", new { handoff = found.Draft.Length == 0, draft = found.Draft, verdict = Checks.Run(found.Draft) });
});

app.MapPost("/api/check", (ReplyRequest req) =>
    Desk.Validate(req) is { } error ? Results.BadRequest(new { error }) : Results.Ok(Checks.Run(Checks.Sentences(req.Text!))));

app.MapPost("/api/send", async (ReplyRequest req) =>
{
    if (Desk.Validate(req) is { } error) return Results.BadRequest(new { error });
    var (verdict, delivery) = await Desk.Send(req);
    return delivery is null ? Results.UnprocessableEntity(new { error = "the reply did not pass the checks", verdict }) : Results.Ok(delivery);
});

app.UseDefaultFiles();
app.UseStaticFiles();
app.Run();

public partial class Program;
