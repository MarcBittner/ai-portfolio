using System.Globalization;
using System.Text.Json;
using System.Text.Json.Serialization;
using MakeupDesk.Data;
using MakeupDesk.Domain;
using Microsoft.AspNetCore.Diagnostics;
using Microsoft.AspNetCore.Mvc;

var builder = WebApplication.CreateBuilder(args);
if (Environment.GetEnvironmentVariable("PORT") is { Length: > 0 } port) builder.WebHost.UseUrls($"http://+:{port}");
builder.WebHost.ConfigureKestrel(k => k.Limits.MaxRequestBodySize = 64 * 1024);

var sqlServer = builder.Configuration["MAKEUP_SQL"];
var file = builder.Configuration["MAKEUP_FILE"] ?? Path.Combine(Path.GetTempPath(), "makeup-desk.db");
builder.Services.AddSingleton<Store>(string.IsNullOrWhiteSpace(sqlServer) ? new SqliteStore(file) : new SqlServerStore(sqlServer));
builder.Services.AddSingleton<Desk>();
builder.Services.AddControllers().AddJsonOptions(o => o.JsonSerializerOptions.Converters.Add(new ClockTime()))
    .ConfigureApiBehaviorOptions(o => o.InvalidModelStateResponseFactory = _ =>
    new ObjectResult(new { kind = "input", message = "A date, a time or a number is missing or cannot be read." }) { StatusCode = 422 });

var app = builder.Build();
app.Services.GetRequiredService<Store>().Prepare();

app.UseExceptionHandler(errors => errors.Run(async http =>
{
    var error = http.Features.Get<IExceptionHandlerFeature>()?.Error;
    var refusal = error as DeskException;
    http.Response.StatusCode = refusal?.Status ?? 500;
    await http.Response.WriteAsJsonAsync(new { kind = refusal?.Kind ?? "fault", message = refusal?.Message ?? "The desk could not do that. Nothing was changed." });
}));
app.Use(async (http, next) =>
{
    http.Response.Headers.CacheControl = "no-store";
    http.Response.Headers.XContentTypeOptions = "nosniff";
    http.Response.Headers.ContentSecurityPolicy = "default-src 'self'; frame-ancestors 'none'";
    await next();
});
app.UseDefaultFiles();
app.UseStaticFiles();
app.MapControllers();
app.MapGet("/health", (Desk desk) => new { status = "ok", store = desk.StoreName, requests = desk.Load().Requests.Count });
app.Run();

public partial class Program;

/// <summary>Browsers send a time field as 08:00, without seconds.</summary>
public sealed class ClockTime : JsonConverter<TimeOnly>
{
    public override TimeOnly Read(ref Utf8JsonReader reader, Type type, JsonSerializerOptions options) =>
        reader.TokenType == JsonTokenType.String
        && TimeOnly.TryParseExact(reader.GetString(), ["HH:mm", "HH:mm:ss"], CultureInfo.InvariantCulture, DateTimeStyles.None, out var time)
            ? time : throw new JsonException("not a time");

    public override void Write(Utf8JsonWriter writer, TimeOnly value, JsonSerializerOptions options) =>
        writer.WriteStringValue(value.ToString("HH:mm", CultureInfo.InvariantCulture));
}
