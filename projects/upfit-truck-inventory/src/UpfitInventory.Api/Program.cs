using UpfitInventory.Api;

var builder = WebApplication.CreateBuilder(args);
var port = Environment.GetEnvironmentVariable("PORT");
if (port is not null) builder.WebHost.UseUrls($"http://+:{port}");

var sql = builder.Configuration["SQLSERVER_CONNECTION"];
builder.Services.AddSingleton<IStore>(_ => string.IsNullOrWhiteSpace(sql) ? new MemoryStore() : new SqlStore(sql));
builder.Services.AddSingleton<Search>();
builder.Services.AddHttpClient<Listing>(c => c.Timeout = TimeSpan.FromSeconds(20));
builder.Services.AddControllers();
builder.WebHost.ConfigureKestrel(k => k.Limits.MaxRequestBodySize = 16 * 1024);

var app = builder.Build();
if (app.Services.GetRequiredService<IStore>() is SqlStore database) await database.Initialize();

app.UseDefaultFiles();
app.UseStaticFiles();
app.MapGet("/health", (IStore store) => Results.Ok(new { status = "ok", store = store.Kind }));
app.MapControllers();
app.MapMcp();
app.Run();

public partial class Program;
