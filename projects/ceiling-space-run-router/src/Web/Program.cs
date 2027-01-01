using System.Text.Json;
using System.Text.Json.Serialization;
using Web;

if (args is ["read" or "bench", ..])
{
    Tools.Run(args);
    return;
}

var web = Path.Combine(AppContext.BaseDirectory, "wwwroot");
var builder = WebApplication.CreateSlimBuilder(new WebApplicationOptions { Args = args, WebRootPath = web });
builder.Logging.SetMinimumLevel(LogLevel.Warning);
builder.Services.ConfigureHttpJsonOptions(o => o.SerializerOptions.Converters.Add(new JsonStringEnumConverter()));
builder.Services.AddSingleton(new Drawings(Path.Combine(web, "drawings")));
builder.WebHost.UseUrls($"http://0.0.0.0:{Environment.GetEnvironmentVariable("PORT") ?? "8080"}");
builder.WebHost.ConfigureKestrel(k => k.Limits.MaxRequestBodySize = 4096);
var app = builder.Build();
var drawings = app.Services.GetRequiredService<Drawings>();
var oneSearch = new SemaphoreSlim(1);

app.UseDefaultFiles();
app.UseStaticFiles();
app.MapGet("/health", () => Results.Text("ok"));
app.MapPost("/api/route", async (HttpContext http) =>
{
    RouteRequest? request;
    try
    {
        request = await http.Request.ReadFromJsonAsync<RouteRequest>(http.RequestAborted);
    }
    catch (Exception e) when (e is JsonException or BadHttpRequestException or InvalidOperationException)
    {
        return Results.Json(new { error = "The request could not be read." }, statusCode: 422);
    }
    if (request is null) return Results.Json(new { error = "The request was empty." }, statusCode: 422);
    // One search at a time keeps the memory within its bound.
    if (!await oneSearch.WaitAsync(TimeSpan.FromSeconds(15), http.RequestAborted))
        return Results.Json(new { error = "Other searches are running. Press Route again in a moment." }, statusCode: 409);
    try
    {
        var (answer, refused) = Api.Route(request, drawings);
        return refused is null ? Results.Json(answer) : Results.Json(new { error = refused }, statusCode: 422);
    }
    catch (Exception e) when (e is System.ComponentModel.Win32Exception or InvalidOperationException or InvalidDataException)
    {
        app.Logger.LogError(e, "the drawing could not be read");
        return Results.Json(new { error = "The drawing could not be read by Tesseract." }, statusCode: 424);
    }
    finally
    {
        oneSearch.Release();
    }
});

// Read the first drawing before anyone asks for it.
_ = Task.Run(() => drawings.Read("A", "clean"));

app.Run();

public partial class Program;
