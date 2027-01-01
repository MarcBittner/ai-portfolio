using System.Security.Claims;
using Microsoft.Extensions.FileProviders;
using Platform.Api.Data;

namespace Platform.Api;

public sealed record ServerOptions(
    Provider Provider, string ConnectionString, string Url, string ContractsDir, string Oasdiff, string? WebRoot = null, byte[]? TokenKey = null)
{
    public static ServerOptions FromEnvironment(string url, string throwaway = "headset-platform")
    {
        static string? Env(string name) => Environment.GetEnvironmentVariable(name) is { Length: > 0 } v ? v : null;
        var sqlServer = Env("SQLSERVER_CONNECTION");
        var file = Env("SQLITE_PATH");
        if (sqlServer is null && file is null)
        {
            // A throwaway database: emptied at every start.
            var folder = Path.Combine(Path.GetTempPath(), throwaway);
            if (Directory.Exists(folder)) Directory.Delete(folder, recursive: true);
            Directory.CreateDirectory(folder);
            file = Path.Combine(folder, "classes.db");
        }
        return new(sqlServer is null ? Provider.Sqlite : Provider.SqlServer, sqlServer ?? $"Data Source={file}", url,
            Env("CONTRACTS_DIR") ?? Path.Combine(AppContext.BaseDirectory, "contracts"), Env("OASDIFF") ?? "oasdiff", Env("WEB_DIST"),
            Env("TOKEN_KEY") is { } key ? Convert.FromBase64String(key) : null);
    }
}

public sealed record CheckRequest(string Update);

public sealed record ActionRequest(int? Headset);

/// <summary>The released platform API, plus the page that checks an update and runs a simulated class.</summary>
public sealed class PlatformServer : IAsyncDisposable
{
    public required WebApplication App { get; init; }
    public required UpdateCheck Check { get; init; }
    public required ResultStore Store { get; init; }
    public required Tokens Tokens { get; init; }
    public required Classes Classes { get; init; }
    public string Address => PlatformHost.Address(App);

    public static async Task<PlatformServer> StartAsync(ServerOptions options)
    {
        var db = new Database(options.Provider, options.ConnectionString);
        await Migrations.ApplyAsync(db);
        var store = new ResultStore(db);
        var tokens = new Tokens(options.TokenKey);
        var check = new UpdateCheck(store, tokens, options.ContractsDir, options.Oasdiff);
        var classes = new Classes(store, tokens);

        var builder = PlatformHost.Builder(options.Url, store, tokens);
        var app = builder.Build();
        // Files are served ahead of authorization; everything that is a route is not.
        if (options.WebRoot is { } root && Directory.Exists(root))
        {
            var files = new PhysicalFileProvider(Path.GetFullPath(root));
            app.UseDefaultFiles(new DefaultFilesOptions { FileProvider = files });
            app.UseStaticFiles(new StaticFileOptions { FileProvider = files });
        }
        app.UseRouting();
        PlatformHost.Map(app, Updates.Released);

        var server = new PlatformServer { App = app, Check = check, Store = store, Tokens = tokens, Classes = classes };
        app.MapGet("/health", () => Results.Text("ok")).AllowAnonymous();
        app.MapGet("/api/demo/updates", () => Updates.All.Select(u => new { u.Id, u.Name })).AllowAnonymous();
        app.MapPost("/api/demo/check", async (CheckRequest request) =>
            Updates.Find(request.Update) is not { } update ? Results.Problem("Choose one of the listed updates.", statusCode: 422)
            : await check.TryRunAsync(update) is { } report ? Results.Ok(report)
            : Results.Problem("Many checks are running. Press the button again in a moment.", statusCode: 429)).AllowAnonymous();
        app.MapPost("/api/demo/classes", async (CheckRequest request) =>
        {
            if (Updates.Find(request.Update) is not { } update) return Results.Problem("Choose one of the listed updates.", statusCode: 422);
            // A class runs on the update only if it may ship; otherwise on the platform that is live.
            var ships = await check.ShipsAsync(update);
            var address = ships ? await check.AddressOfAsync(update.Id) : server.Address;
            var run = await classes.CreateAsync(address, ships
                ? $"This class runs on the platform with your update: {update.Name}."
                : "Your update would not ship, so this class runs on the platform that is live now.");
            return Results.Ok(new { token = tokens.Instructor(run.Id), view = await classes.ViewAsync(run) });
        }).AllowAnonymous();

        app.MapGet("/api/demo/classes/{classId}", (string classId, ClaimsPrincipal user) => WithClass(classId, user, null, 0))
            .RequireAuthorization("instructor");
        app.MapPost("/api/demo/classes/{classId}/{action}", (string classId, string action, ActionRequest request, ClaimsPrincipal user) =>
                WithClass(classId, user, action, request.Headset ?? 5))
            .RequireAuthorization("instructor");

        async Task<IResult> WithClass(string classId, ClaimsPrincipal user, string? action, int headset)
        {
            if (user.FindFirstValue("sid") != classId) return Results.Problem("This token belongs to another class.", statusCode: 403);
            if (classes.Find(classId) is not { } run) return Results.Problem("This class was cleared. Press 'Reset sample data'.", statusCode: 404);
            await run.Lock.WaitAsync();
            try
            {
                run.Used = DateTimeOffset.UtcNow;
                if (action is not null)
                {
                    if (headset < 1 || headset > Scenario.Class.Length) return Results.Problem("There is no such headset.", statusCode: 422);
                    if (Classes.Blocked(run, action) is { } why) return Results.Problem(why, statusCode: 409);
                    await classes.ActAsync(run, action, headset);
                }
                return Results.Ok(await classes.ViewAsync(run));
            }
            finally
            {
                run.Lock.Release();
            }
        }

        await app.StartAsync();
        return server;
    }

    public async ValueTask DisposeAsync()
    {
        await Check.DisposeAsync();
        await App.DisposeAsync();
    }
}
