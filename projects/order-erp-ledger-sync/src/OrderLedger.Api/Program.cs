using OrderLedger.Api;

var builder = WebApplication.CreateBuilder(args);
var config = builder.Configuration;

var kind = config["Store:Kind"] ?? "memory";
var orderCap = config.GetValue("Orders:Cap", MemoryStore.DefaultOrderCap);
// The demo controls are anonymous and destructive, so a database-backed deployment has them only when asked for.
var demo = new DemoOptions(config.GetValue("Demo:Enabled", kind == "memory"));

builder.WebHost.ConfigureKestrel(k =>
{
    k.AddServerHeader = false;
    k.Limits.MaxRequestBodySize = ShopifyIntake.MaxBodyBytes;
});

builder.Services.AddSingleton(TimeProvider.System);
builder.Services.AddSingleton(demo);
builder.Services.AddSingleton(new SyncOptions(
    BackoffBaseSeconds: config.GetValue("Sync:BackoffBaseSeconds", 2.0),
    StaleSeconds: config.GetValue("Sync:StaleSeconds", 20),
    IdlePollSeconds: config.GetValue("Sync:IdlePollSeconds", 60.0)));
builder.Services.AddSingleton<ErpFaults>();

string? connectionString = null;
if (kind == "sqlserver")
{
    connectionString = config.GetConnectionString("Sql") ?? throw new InvalidOperationException("ConnectionStrings:Sql is required for Store:Kind=sqlserver");
    builder.Services.AddStore(_ => new SqlStore(connectionString, orderCap));
}
else
{
    builder.Services.AddStore(_ => new MemoryStore(orderCap));
}

var webhookSecret = config["Shopify:WebhookSecret"];
builder.Services.AddSingleton(new ShopifyOptions(string.IsNullOrEmpty(webhookSecret) ? (demo.Enabled ? ShopifyOptions.PublicDemoSecret : null) : webhookSecret));
builder.Services.AddProblemDetails();
builder.Services.AddApiRateLimiter(config);
builder.Services.AddSingleton<ShopifyIntake>();
builder.Services.AddSingleton<SampleWebhooks>();
builder.Services.AddSingleton(GlAccountMap.Default());
builder.Services.AddSingleton<OutboxSignal>();
builder.Services.AddSingleton<DashboardCache>();
builder.Services.AddSingleton<OutboxProcessor>();
builder.Services.AddSingleton<LedgerRepair>();
builder.Services.AddSingleton<Views>();
builder.Services.AddHostedService<SyncWorker>();

var app = builder.Build();

if (string.IsNullOrEmpty(webhookSecret))
    app.Logger.LogWarning(demo.Enabled
        ? "Shopify:WebhookSecret is not set; using the public demo secret. Set it before accepting real webhooks."
        : "Shopify:WebhookSecret is not set; the webhook endpoint is disabled.");

if (connectionString is not null && config.GetValue("Db:Migrate", true))
    await DbBootstrap.Apply(connectionString);

app.UseTrustedProxy(config);
app.UseExceptionHandler();
app.UseSecurityHeaders();
app.UseRateLimiter();
app.UseDefaultFiles();
app.UseStaticFiles();

app.MapShopApi();
app.MapReadApi();
if (demo.Enabled) app.MapDemoApi();
app.MapFallbackToFile("index.html");

app.Run();

public partial class Program;
