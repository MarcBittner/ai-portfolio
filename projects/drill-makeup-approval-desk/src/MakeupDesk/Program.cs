using System.Globalization;
using System.Text.Json;
using System.Text.Json.Serialization;
using MakeupDesk.Data;
using MakeupDesk.Domain;
using Microsoft.AspNetCore.Diagnostics;
using Microsoft.AspNetCore.Mvc;

var builder = WebApplication.CreateBuilder(args);
if (Environment.GetEnvironmentVariable("PORT") is { Length: > 0 } port) builder.WebHost.UseUrls($"http://+:{port}");
builder.Logging.SetMinimumLevel(LogLevel.Warning);
const int maxBody = 64 * 1024;
builder.WebHost.ConfigureKestrel(k => k.Limits.MaxRequestBodySize = maxBody);

builder.Services.AddHttpContextAccessor();
builder.Services.AddSingleton<Desks>();
builder.Services.AddScoped<Store>(s => s.GetRequiredService<Desks>().For(s.GetRequiredService<IHttpContextAccessor>().HttpContext!));
builder.Services.AddScoped<Desk>();
builder.Services.AddControllers().AddJsonOptions(o => o.JsonSerializerOptions.Converters.Add(new ClockTime()))
    .ConfigureApiBehaviorOptions(o => o.InvalidModelStateResponseFactory = _ =>
    new ObjectResult(new { kind = "input", message = "A date, a time or a number is missing or cannot be read." }) { StatusCode = 422 });

var app = builder.Build();
app.Services.GetRequiredService<Desks>();     // creates the tables before the first visitor

app.UseExceptionHandler(errors => errors.Run(async http =>
{
    var error = http.Features.Get<IExceptionHandlerFeature>()?.Error;
    var refusal = error as DeskException;
    if (error is BadHttpRequestException { StatusCode: 413 }) refusal = TooLong();
    http.Response.StatusCode = refusal?.Status ?? 500;
    await http.Response.WriteAsJsonAsync(new { kind = refusal?.Kind ?? "fault", message = refusal?.Message ?? "The desk could not do that. Nothing was changed." });
}));
app.Use(async (http, next) =>
{
    http.Response.Headers.CacheControl = "no-store";
    http.Response.Headers.XContentTypeOptions = "nosniff";
    http.Response.Headers.ContentSecurityPolicy = "default-src 'self'; frame-ancestors 'none'";
    if (http.Request.ContentLength > maxBody) throw TooLong();
    await next();
});
app.UseDefaultFiles();
app.UseStaticFiles();
app.UseRouting();     // after the files, or the fallback below would answer for the page itself
app.MapControllers();
app.MapGet("/health", (Desk desk) => new { status = "ok", store = desk.StoreName, requests = desk.Load().Requests.Count });
app.MapFallback("/api/{**rest}", () => Results.Json(new { kind = "missing", message = "There is nothing at this address." }, statusCode: 404));
app.MapFallback(() => Results.Redirect("/"));
app.Run();

static DeskException TooLong() => new(413, "lines", $"That is too much text. Paste at most {RequestLines.MaxLines} lines at a time.");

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
