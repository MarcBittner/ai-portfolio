using System.Text.Json.Serialization;
using OfferDesk;
using OfferDesk.Domain;

const int MaxBody = 512 * 1024;
var builder = WebApplication.CreateBuilder(args);
var port = Environment.GetEnvironmentVariable("PORT") ?? "8080";
builder.WebHost.UseUrls($"http://0.0.0.0:{port}").ConfigureKestrel(k => k.Limits.MaxRequestBodySize = MaxBody);
builder.Logging.AddFilter("System.Net.Http.HttpClient", LogLevel.Warning).AddFilter("Microsoft.AspNetCore", LogLevel.Warning);
builder.Services.Configure<RouteHandlerOptions>(o => o.ThrowOnBadRequest = true);
builder.Services.ConfigureHttpJsonOptions(o => { o.SerializerOptions.Converters.Add(new JsonStringEnumConverter()); o.SerializerOptions.Converters.Add(new PlainText()); });
builder.Services.AddSingleton(_ => Db.Open(Environment.GetEnvironmentVariable("DATABASE_URL") ?? "Host=localhost;Username=postgres;Password=postgres;Database=app"));
builder.Services.AddHttpClient<SiteClient>(c => { c.BaseAddress = new($"http://127.0.0.1:{port}/"); c.Timeout = TimeSpan.FromSeconds(2); });
builder.Services.AddSingleton<DeliveryQueue>().AddTransient<DeskStore>().AddHostedService<DeliveryWorker>();

var app = builder.Build();
await app.Services.GetRequiredService<DeskStore>().CreateSchema();

app.Use(async (http, next) =>
{
    try
    {
        // Checked here because the framework answers an oversized body with an empty page.
        if (http.Request.ContentLength > MaxBody) throw new BadHttpRequestException("Too large", 413);
        await next();
    }
    catch (DeskProblem p) when (!http.Response.HasStarted)
    {
        http.Response.StatusCode = p.Status;
        await http.Response.WriteAsJsonAsync(new { p.Code, p.Message, p.Lines });
    }
    catch (BadHttpRequestException e) when (!http.Response.HasStarted)
    {
        http.Response.StatusCode = e.StatusCode;
        await http.Response.WriteAsJsonAsync(new { Code = "bad_request", Message = e.StatusCode == 413 ? "That is more than 512 KB. Paste or open less text." : "The request could not be read." });
    }
    catch (Exception e) when (!http.Response.HasStarted && !http.RequestAborted.IsCancellationRequested)
    {
        app.Logger.LogError(e, "Request failed");
        http.Response.StatusCode = 500;
        await http.Response.WriteAsJsonAsync(new { Code = "error", Message = "Something went wrong on the server. Nothing was changed." });
    }
});
app.UseDefaultFiles();
app.UseStaticFiles();
app.MapGet("/health", () => Results.Ok(new { status = "ok" }));
DealerSites.Map(app);
Api.Map(app);
app.Run();

public partial class Program;

/// <summary>PostgreSQL cannot store a NUL character in text, so it is refused at the door.</summary>
sealed class PlainText : JsonConverter<string>
{
    public override string? Read(ref System.Text.Json.Utf8JsonReader r, Type type, System.Text.Json.JsonSerializerOptions options)
    {
        var s = r.GetString();
        return s is not null && s.Contains('\0') ? throw new System.Text.Json.JsonException("NUL character") : s;
    }
    public override void Write(System.Text.Json.Utf8JsonWriter w, string value, System.Text.Json.JsonSerializerOptions options) => w.WriteStringValue(value);
}
