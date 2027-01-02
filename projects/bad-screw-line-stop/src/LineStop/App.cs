using System.Text.RegularExpressions;

namespace LineStop;

public static partial class App
{
    public sealed record Press(string? Choice, string? Key);
    public sealed record Repair(string? Key, decimal? Tightness, decimal? Turn);

    [GeneratedRegex("^[A-Za-z0-9-]{1,64}$")]
    private static partial Regex KeyForm();

    public static WebApplication Build(string[] args)
    {
        var builder = WebApplication.CreateBuilder(new WebApplicationOptions
        {
            Args = args,
            ContentRootPath = AppContext.BaseDirectory,
        });
        builder.Logging.SetMinimumLevel(LogLevel.Warning);
        builder.WebHost.ConfigureKestrel(k => k.Limits.MaxRequestBodySize = 4096);
        if (builder.Configuration["urls"] is null)
            builder.WebHost.UseUrls($"http://0.0.0.0:{Environment.GetEnvironmentVariable("PORT") ?? "8080"}");
        builder.Services.AddSingleton(new Sessions(TimeProvider.System));

        var app = builder.Build();

        // The 300 orders run once, on real connections to a file that is thrown away.
        var orders = new Lazy<Task<OrdersCount?>>(() => Task.Run<OrdersCount?>(() =>
        {
            try
            {
                return Orders.Run(Path.Combine(Path.GetTempPath(), $"orders-{Guid.NewGuid():N}.db"));
            }
            catch (Exception e)
            {
                app.Logger.LogError(e, "the 300 orders did not run");
                return null;
            }
        }));
        app.Lifetime.ApplicationStarted.Register(() => _ = orders.Value);

        app.Use(async (context, next) =>
        {
            context.Response.Headers.ContentSecurityPolicy = "default-src 'self'; frame-ancestors 'self'";
            context.Response.Headers.XContentTypeOptions = "nosniff";
            context.Response.Headers.CacheControl = "no-cache";
            await next();
        });
        app.UseDefaultFiles();
        app.UseStaticFiles();

        app.MapGet("/health", () => Results.Text("ok"));

        app.MapGet("/api/state", async (HttpContext http, Sessions sessions) =>
            await With(http, sessions, orders, _ => null));

        app.MapPost("/api/press", async (HttpContext http, Sessions sessions, Press press) =>
        {
            if (!View.IsChoice(press.Choice)) return Refuse(422, "Choose A, B or C.");
            if (!KeyForm().IsMatch(press.Key ?? "")) return Refuse(422, "This press has no usable key.");
            return await With(http, sessions, orders, session =>
            {
                if (session.Store.Seen(press.Key!)) return null;
                if (View.Phase(session.Store) != "ready")
                {
                    if (session.Choice == press.Choice)
                        return Refuse(409, "This unit is recorded. Choose another way, or reset the sample data.");
                    session.Reset();
                }
                var rule = session.Store.CurrentRule(press.Choice!);
                var result = session.Store.RecordReadings(press.Key!, Line0412.Unit, 3, Store.Worker, rule.Choice,
                    Line0412.First, rule.NewScrew ? Line0412.NewScrew : Line0412.SameScrewAgain);
                if (!result.Written) return Refuse(409, result.Message);
                session.Choice = press.Choice;
                return null;
            });
        });

        app.MapPost("/api/release", async (HttpContext http, Sessions sessions, Repair repair) =>
        {
            if (!KeyForm().IsMatch(repair.Key ?? "")) return Refuse(422, "This press has no usable key.");
            var reading = repair.Tightness is null && repair.Turn is null ? Line0412.Repair : new Reading(repair.Tightness, repair.Turn);
            return await With(http, sessions, orders, session =>
            {
                if (session.Store.Seen(repair.Key!)) return null;
                var result = session.Store.Release(repair.Key!, Line0412.Unit, 3, Store.Supervisor, reading);
                // A repair that does not pass is a reading problem; anything else is a clash with the record.
                return result.Written ? null : Refuse(result.Verdict is null ? 409 : 422, result.Message);
            });
        });

        app.MapPost("/api/reset", async (HttpContext http, Sessions sessions) =>
            await With(http, sessions, orders, session =>
            {
                session.Reset();
                return null;
            }));

        app.MapGet("/api/record.csv", (HttpContext http, Sessions sessions) =>
        {
            var session = Visitor(http, sessions);
            lock (session)
                return Results.File(System.Text.Encoding.UTF8.GetBytes(View.Csv(session.Store)), "text/csv", "unit-0412.csv");
        });

        return app;
    }

    static IResult Refuse(int status, string message) => Results.Json(new { message }, statusCode: status);

    static Session Visitor(HttpContext http, Sessions sessions)
    {
        var id = http.Request.Cookies["line"];
        var session = sessions.Get(id);
        if (session.Id != id)
            http.Response.Cookies.Append("line", session.Id, new CookieOptions { HttpOnly = true, SameSite = SameSiteMode.Lax });
        return session;
    }

    /// <summary>One visitor's requests run one after the other; the answer is the line as it then stands.</summary>
    static async Task<IResult> With(HttpContext http, Sessions sessions, Lazy<Task<OrdersCount?>> orders, Func<Session, IResult?> act)
    {
        // The first screen does not wait for the 300 orders; a press, which shows their result, does.
        var counted = HttpMethods.IsGet(http.Request.Method) && !orders.Value.IsCompleted ? null : await orders.Value;
        var session = Visitor(http, sessions);
        lock (session)
        {
            if (session.Dropped) return Refuse(409, "Your line was dropped to make room. Reload the page.");
            return act(session) ?? Results.Json(View.State(session, counted));
        }
    }
}
