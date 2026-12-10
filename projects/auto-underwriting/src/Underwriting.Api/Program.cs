using Underwriting.Api;
using Underwriting.Api.Pulls;

var builder = WebApplication.CreateBuilder(args);
var config = builder.Configuration;

var kind = config["Store:Kind"] ?? "memory";
if (kind is not ("memory" or "sqlserver"))
    throw new InvalidOperationException("Store:Kind must be 'memory' or 'sqlserver'");
var options = ApiOptions.From(config, kind);
// A database outlives the process, so its SSN hashes need a pepper that does too.
var pii = PiiHasher.From(config["Pii:Pepper"], options.Demo && kind == "memory");
// Only the demo is capped: it is open to anyone and can be reset.
var cap = options.Demo ? config.GetValue("Applications:Cap", MemoryStore.DefaultCap) : int.MaxValue;

builder.WebHost.ConfigureKestrel(k =>
{
    k.AddServerHeader = false;
    k.Limits.MaxRequestBodySize = Hosting.MaxBodyBytes;
});
// Hosted in-process by IIS, Kestrel's limit does not apply.
builder.Services.Configure<IISServerOptions>(o => o.MaxRequestBodySize = Hosting.MaxBodyBytes);

string? connectionString = null;
if (kind == "sqlserver")
{
    connectionString = config.GetConnectionString("Sql") ?? throw new InvalidOperationException("ConnectionStrings:Sql is required for Store:Kind=sqlserver");
    builder.Services.AddSingleton<IUnderwritingStore>(_ => new SqlStore(connectionString, cap));
}
else
{
    builder.Services.AddSingleton<IUnderwritingStore>(_ => new MemoryStore(cap));
}

builder.Services.AddSingleton(TimeProvider.System);
builder.Services.AddSingleton(options);
builder.Services.AddSingleton(pii);
builder.Services.AddDataPulls(config);
builder.Services.AddSingleton<RuleSetCache>();
builder.Services.AddSingleton<DecisionService>();
builder.Services.AddSingleton<ReviewService>();
builder.Services.AddSingleton<Views>();
builder.Services.AddJsonAndErrors();
builder.Services.AddApiRateLimiter(config);

var app = builder.Build();

if (pii.Ephemeral)
    app.Logger.LogWarning("Pii:Pepper is not set; using a random pepper for this process. SSN hashes and idempotency checks will not survive a restart.");

if (connectionString is not null && config.GetValue("Db:Migrate", true))
    await DbBootstrap.Apply(connectionString);

app.UseTrustedProxy(config);
app.UseExceptionHandler();
app.UseSecurityHeaders();
app.UseStatusCodePages();
app.UseRateLimiter();
app.UseBodyLimit();
app.UseDefaultFiles();
app.UseStaticFiles();

app.MapReadApi();
app.MapWriteApi();
if (options.Demo) app.MapDemoApi();
// Without this an unknown API path would fall through to the single-page app and answer 200.
app.Map("/api/{**path}", () => Results.NotFound());
app.MapFallbackToFile("index.html");

app.Run();

public partial class Program;
