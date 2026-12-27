using Microsoft.AspNetCore.Http.Features;
using SafeRepro;
using SafeRepro.Clinic;

var builder = WebApplication.CreateBuilder(args);
builder.Logging.SetMinimumLevel(LogLevel.Warning);
builder.WebHost.ConfigureKestrel(o => o.Limits.MaxRequestBodySize = 60_000);
builder.Services.Configure<FormOptions>(o => o.ValueCountLimit = 20);
// In development too, a request that cannot be read is an answer and not an exception page.
builder.Services.Configure<RouteHandlerOptions>(o => o.ThrowOnBadRequest = false);
builder.Services.AddRazorPages();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen(o => o.SwaggerDoc("v1", new() { Title = "Patient-free lab bug repro", Version = "v1" }));
builder.Services.AddHttpClient<Agent>();

var app = builder.Build();
app.Use(async (context, next) =>
{
    context.Response.Headers.CacheControl = "no-store";
    context.Response.Headers.XContentTypeOptions = "nosniff";
    await next();
});
app.UseExceptionHandler("/Wrong");
app.UseWhen(c => !c.Request.Path.StartsWithSegments("/api"), pages => pages.UseStatusCodePagesWithReExecute("/Wrong"));
app.UseWhen(c => c.Request.Path.StartsWithSegments("/api"), api => api.UseStatusCodePages(c => c.HttpContext.Response.WriteAsJsonAsync(
    new HandoffError("POST JSON to /api/handoff: a message of up to 8000 characters, and signed, which is true or false."))));
// After the pages for errors, so that a page shown for a wrong address is routed again.
app.UseRouting();
app.UseStaticFiles();
app.UseSwagger();
app.UseSwaggerUI();
app.MapRazorPages();
app.MapGet("/health", () => new { status = "ok" }).ExcludeFromDescription();
app.MapPost("/api/handoff", (HandoffRequest request) =>
{
    Handoff h;
    try
    {
        h = new Handoff(request.Message, request.Signed);
    }
    catch (BadInput e)
    {
        return Results.UnprocessableEntity(new HandoffError(e.Message));
    }
    return h.State switch
    {
        State.Ready => Results.Ok(new HandoffAnswer(h.Outcome!.Where, h.Kept, h.Runs, h.Pack)),
        State.NeedsPrivacy => Results.Conflict(new HandoffError("A privacy reviewer has to sign first. Kept: "
            + string.Join("; ", h.Kept.Where(k => k.NeedsPrivacy).Select(k => $"{k.Field}, {k.Trait}")) + ".")),
        State.Leak => Results.Conflict(new HandoffError($"{h.Leaks.Count} words or numbers of the patient stand in fields that are kept. Nothing was handed over.")),
        State.NotPossible => Results.UnprocessableEntity(new HandoffError("No stand-in fails in the same way.")),
        _ => Results.UnprocessableEntity(new HandoffError("The intake files this message. There is no failure to hand over.")),
    };
})
.Produces<HandoffAnswer>().Produces<HandoffError>(409).Produces<HandoffError>(422)
.WithSummary("Turns a lab message that fails into a bug report without the patient");
app.Run();

public sealed record HandoffRequest(string? Message, bool Signed);

public sealed record HandoffAnswer(string Failure, IReadOnlyList<Kept> Kept, int Runs, string Pack);

public sealed record HandoffError(string Error);

public partial class Program;
