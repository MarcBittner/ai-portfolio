using System.Security.Claims;
using System.Text.Json;
using System.Text.Json.Serialization;
using System.Text.RegularExpressions;
using Microsoft.AspNetCore.Authentication.JwtBearer;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Hosting.Server;
using Microsoft.AspNetCore.Hosting.Server.Features;
using Microsoft.OpenApi;
using Platform.Api.Contracts;
using Platform.Api.Data;
using Released = Platform.Api.Contracts.Released;

namespace Platform.Api;

/// <summary>The platform API as one build serves it: the released one, or the released one with one update.</summary>
public static partial class PlatformHost
{
    public static WebApplicationBuilder Builder(string url, ResultStore store, Tokens tokens)
    {
        var builder = WebApplication.CreateSlimBuilder();
        builder.WebHost.UseUrls(url);
        builder.WebHost.ConfigureKestrel(k => k.Limits.MaxRequestBodySize = 16 * 1024);
        builder.Logging.SetMinimumLevel(LogLevel.Warning);
        // Nothing here uses data protection; it arrives with authentication and warns about keys it never makes.
        builder.Logging.AddFilter("Microsoft.AspNetCore.DataProtection", LogLevel.Error);
        builder.Services.AddSingleton(store);
        builder.Services.AddSingleton(tokens);
        builder.Services.ConfigureHttpJsonOptions(o =>
        {
            o.SerializerOptions.Converters.Add(new JsonStringEnumConverter(JsonNamingPolicy.SnakeCaseLower, allowIntegerValues: false));
            o.SerializerOptions.DefaultIgnoreCondition = JsonIgnoreCondition.WhenWritingNull;
            o.SerializerOptions.NumberHandling = JsonNumberHandling.Strict;
        });
        builder.Services.Configure<RouteHandlerOptions>(o => o.ThrowOnBadRequest = true);
        builder.Services.AddAuthentication(JwtBearerDefaults.AuthenticationScheme).AddJwtBearer(o =>
        {
            o.MapInboundClaims = false;
            o.TokenValidationParameters = tokens.Validation;
        });
        builder.Services.AddAuthorizationBuilder()
            // Closed unless a route says it is public.
            .SetFallbackPolicy(new AuthorizationPolicyBuilder().RequireAuthenticatedUser().Build())
            .AddPolicy("headset", p => p.RequireClaim("role", "headset"))
            .AddPolicy("instructor", p => p.RequireClaim("role", "instructor"));
        foreach (var version in new[] { "v1", "v2" })
        {
            builder.Services.AddOpenApi(version, o =>
            {
                o.OpenApiVersion = OpenApiSpecVersion.OpenApi3_0;
                o.ShouldInclude = api => api.GroupName == version;
                o.AddDocumentTransformer((document, _, _) =>
                {
                    document.Info = new OpenApiInfo { Title = "Class results API", Version = version };
                    document.Servers = [];
                    return Task.CompletedTask;
                });
            });
        }
        return builder;
    }

    public static void Map(WebApplication app, string update)
    {
        app.Use(async (context, next) =>
        {
            try
            {
                await next();
            }
            catch (BadHttpRequestException e)
            {
                await Results.Problem(Explain(e), statusCode: e.StatusCode, title: "Bad Request").ExecuteAsync(context);
            }
        });
        app.UseAuthentication();
        app.UseAuthorization();
        app.MapOpenApi().AllowAnonymous();
        switch (update)
        {
            case "rename-field": MapResults<Contracts.RenameField.ResultV1, Contracts.RenameField.ResultV2>(app); break;
            case "rename-keep-old": MapResults<Contracts.RenameKeepOld.ResultV1, Contracts.RenameKeepOld.ResultV2>(app); break;
            case "add-optional-field": MapResults<Contracts.AddOptionalField.ResultV1, Contracts.AddOptionalField.ResultV2>(app); break;
            case "require-field": MapResults<Contracts.RequireField.ResultV1, Contracts.RequireField.ResultV2>(app); break;
            case "remove-value": MapResults<Contracts.RemoveValue.ResultV1, Contracts.RemoveValue.ResultV2>(app); break;
            case Updates.Released: MapResults<Released.ResultV1, Released.ResultV2>(app); break;
            default: throw new ArgumentException($"Unknown update '{update}'.");
        }
    }

    public static string Address(WebApplication app) =>
        app.Services.GetRequiredService<IServer>().Features.Get<IServerAddressesFeature>()!.Addresses.First()
            .Replace("0.0.0.0", "127.0.0.1").Replace("[::]", "127.0.0.1").Replace("+", "127.0.0.1");

    private static void MapResults<TV1, TV2>(WebApplication app) where TV1 : class, IResultBody where TV2 : class, IResultBody
    {
        Map<TV1>(app, "v1");
        Map<TV2>(app, "v2");

        static void Map<TBody>(WebApplication app, string version) where TBody : class, IResultBody =>
            app.MapPost($"/api/{version}/sessions/{{sessionId}}/results",
                    (string sessionId, TBody body, ClaimsPrincipal user, ResultStore store) => RecordAsync(sessionId, body.Values(), user, store))
                .WithGroupName(version)
                .WithTags("Results")
                .RequireAuthorization("headset")
                .Produces<Receipt>()
                .ProducesProblem(400).ProducesProblem(403).ProducesProblem(404).ProducesProblem(409).ProducesProblem(422);
    }

    private static async Task<IResult> RecordAsync(string sessionId, ResultValues values, ClaimsPrincipal user, ResultStore store)
    {
        if (user.FindFirstValue("sid") != sessionId)
            return Results.Problem("This token belongs to another class.", statusCode: 403);
        var headset = int.Parse(user.FindFirstValue("headset")!);

        async Task<IResult> Refuse(int status, string why)
        {
            await store.LogAsync(sessionId, new(headset, Shorten(values.ResultId), status, why));
            return Results.Problem(why, statusCode: status);
        }

        if (values.Seconds is null) return await Refuse(400, "The request is missing the required field 'durationSeconds' or 'secondsTaken'.");
        if (values.ResultId is not { Length: > 0 and <= 64 }) return await Refuse(422, "resultId must have 1 to 64 characters.");
        if (values.StepId < 1 || values.StepId > Scenario.Steps.Length) return await Refuse(422, "This scenario has no such step.");
        if (values.Score is < 0 or > Scenario.PointsPerStep || values.Seconds is < 0 or > 86400)
            return await Refuse(422, "The score or the time is out of range.");

        var recorded = await store.RecordAsync(sessionId, headset, values);
        if (recorded.Kind == RecordKind.NoSession) return Results.Problem("There is no such class.", statusCode: 404);
        if (recorded.Kind is RecordKind.Conflict or RecordKind.StepTaken) return await Refuse(409, recorded.Detail!);
        // Lets a test stop the service after the row is written and before the answer leaves.
        if (Environment.GetEnvironmentVariable("EXIT_AFTER_WRITE") == "1") Environment.Exit(70);
        await store.LogAsync(sessionId, new(headset, values.ResultId, 200, recorded.Kind == RecordKind.Repeat ? "repeat" : "stored"));
        return Results.Ok(recorded.Receipt);
    }

    private static string Shorten(string? id) => id is null ? "" : id.Length > 64 ? id[..64] : id;

    /// <summary>A plain reason, without the server's type names.</summary>
    private static string Explain(BadHttpRequestException e)
    {
        var json = e.InnerException as JsonException;
        var missing = json is null ? null : MissingNames().Match(json.Message);
        if (missing is { Success: true }) return $"The request is missing the required field {missing.Groups[1].Value.TrimEnd('.')}.";
        if (json?.Path is { Length: > 2 } path) return $"The value sent for '{path[2..]}' is not accepted.";
        return "The request body could not be read.";
    }

    [GeneratedRegex("missing required properties[^:]*: (.*)$")]
    private static partial Regex MissingNames();
}
