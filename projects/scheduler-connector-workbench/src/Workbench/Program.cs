using Workbench;

var builder = WebApplication.CreateBuilder(args);
builder.WebHost.UseUrls($"http://0.0.0.0:{Environment.GetEnvironmentVariable("PORT") ?? "8080"}");
builder.WebHost.ConfigureKestrel(k => k.Limits.MaxRequestBodySize = 16 * 1024);
var app = builder.Build();
var gatewayUrl = builder.Configuration["LLM_GATEWAY_URL"];
var gateway = string.IsNullOrEmpty(gatewayUrl) ? null : new Gateway(new HttpClient { Timeout = TimeSpan.FromSeconds(45) }, gatewayUrl);

app.UseDefaultFiles();
app.UseStaticFiles();
app.MapGet("/health", () => Results.Ok(new { status = "ok" }));
app.MapGet("/api/catalog", () => new
{
    connectors = Connector.All.Select(c => new { c.Id, c.Name, c.KeyNote, settings = Settings.Default(c.Id) }),
    faults = Faults.All.Select(f => new { id = f.Key, name = f.Value }),
    customers = Product.Customers,
    findings = Product.Findings()
});
app.MapPost("/api/run", async (RunRequest r) =>
{
    if (Connector.All.FirstOrDefault(c => c.Id == r.System) is not { } connector || !Faults.All.ContainsKey(r.Fault ?? ""))
        return Results.BadRequest(new { error = "Choose a system and a situation from the lists." });
    var settings = Product.Customers.FirstOrDefault(c => c.Name == r.Customer && c.System == connector.Id)?.Settings
        ?? Settings.Default(connector.Id);
    return Results.Ok(new
    {
        settings,
        script = await Engine.QuickScript(connector, settings, r.Fault!, "2026-12-24"),
        connector = await Engine.Run(connector, settings, r.Fault!, "2026-12-24")
    });
});
app.MapPost("/api/chain", async (ChainRequest r) =>
    r.FailAt is >= 0 and <= 3 && Faults.All.ContainsKey(r.Fault ?? "")
        ? Results.Ok(await Chain.Run(r.FailAt, r.Fault!))
        : Results.BadRequest(new { error = "Choose a step and a situation from the lists." }));
app.MapPost("/api/draft", async (DraftRequest r, HttpContext ctx) =>
{
    var note = r.Note?.Trim() ?? "";
    if (note.Length is < 10 or > 1500) return Results.BadRequest(new { error = "Write a note of 10 to 1500 characters." });
    var visitor = ctx.Request.Headers["cf-connecting-ip"].FirstOrDefault() ?? ctx.Connection.RemoteIpAddress?.ToString() ?? "visitor";
    var hashed = Convert.ToHexString(System.Security.Cryptography.SHA256.HashData(System.Text.Encoding.UTF8.GetBytes(visitor)))[..16];
    return Results.Ok(await Drafting.Make(note, gateway is null ? null : (s, p) => gateway.Chat(s, p, hashed)));
});
app.Run();

record RunRequest(string? System, string? Fault, string? Customer);
record ChainRequest(int FailAt, string? Fault);
record DraftRequest(string? Note);

public partial class Program;
