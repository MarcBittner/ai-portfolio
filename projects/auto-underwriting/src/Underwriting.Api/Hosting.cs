using System.Text.Json.Serialization;
using System.Threading.RateLimiting;
using Microsoft.AspNetCore.HttpOverrides;

namespace Underwriting.Api;

public sealed record ApiOptions(bool Demo, TimeSpan Lease, IReadOnlyList<string> Reviewers)
{
    public static readonly IReadOnlyList<string> DemoReviewers = ["alex", "blair", "casey"];

    public static ApiOptions From(IConfiguration config, string storeKind)
    {
        // The demo controls are anonymous and destructive, so a database-backed deployment has them only when asked for.
        var demo = config.GetValue("Demo:Enabled", storeKind == "memory");
        var seconds = config.GetValue("Review:LeaseSeconds", 300);
        if (seconds is < 1 or > 86_400) throw new InvalidOperationException("Review:LeaseSeconds must be 1 to 86400");
        // X-Reviewer is not authentication: anyone can send it, so four-eyes would mean nothing. Outside the demo
        // there are no reviewers until real sign-in replaces the header.
        return new ApiOptions(demo, TimeSpan.FromSeconds(seconds), demo ? DemoReviewers : []);
    }
}

public static class Hosting
{
    public const int MaxBodyBytes = 16 * 1024;

    public static void AddJsonAndErrors(this IServiceCollection services)
    {
        services.ConfigureHttpJsonOptions(o => o.SerializerOptions.Converters.Add(new JsonStringEnumConverter(namingPolicy: null, allowIntegerValues: false)));
        services.Configure<RouteHandlerOptions>(o => o.ThrowOnBadRequest = false);
        services.AddProblemDetails();
    }

    /// <summary>Per-client fixed windows: writes are tighter than reads. Static files are not limited.</summary>
    public static void AddApiRateLimiter(this IServiceCollection services, IConfiguration config)
    {
        var writes = config.GetValue("RateLimit:PerMinute", 120);
        var reads = config.GetValue("RateLimit:ReadsPerMinute", 600);
        services.AddRateLimiter(o =>
        {
            o.RejectionStatusCode = StatusCodes.Status429TooManyRequests;
            o.GlobalLimiter = PartitionedRateLimiter.Create<HttpContext, string>(ctx =>
            {
                var client = ctx.Connection.RemoteIpAddress?.ToString() ?? "unknown";
                if (HttpMethods.IsPost(ctx.Request.Method)) return Window("write:" + client, writes);
                if (ctx.Request.Path.StartsWithSegments("/api")) return Window("read:" + client, reads);
                return RateLimitPartition.GetNoLimiter("static");
            });
        });

        static RateLimitPartition<string> Window(string key, int permits) =>
            RateLimitPartition.GetFixedWindowLimiter(key, _ => new FixedWindowRateLimiterOptions { PermitLimit = permits, Window = TimeSpan.FromMinutes(1), QueueLimit = 0 });
    }

    /// <summary>Only for deployments where the app is reachable solely through a reverse proxy: the forwarded headers are then trusted.</summary>
    public static void UseTrustedProxy(this IApplicationBuilder app, IConfiguration config)
    {
        if (!config.GetValue("Proxy:Trusted", false)) return;
        var options = new ForwardedHeadersOptions { ForwardedHeaders = ForwardedHeaders.XForwardedFor | ForwardedHeaders.XForwardedProto };
        options.KnownNetworks.Clear();
        options.KnownProxies.Clear();
        app.UseForwardedHeaders(options);
    }

    public static void UseSecurityHeaders(this IApplicationBuilder app) => app.Use(async (ctx, next) =>
    {
        // OnStarting, so the headers survive the exception handler clearing the response.
        ctx.Response.OnStarting(() =>
        {
            var h = ctx.Response.Headers;
            h.XContentTypeOptions = "nosniff";
            h.XFrameOptions = "DENY";
            h["Referrer-Policy"] = "no-referrer";
            h["Permissions-Policy"] = "camera=(), microphone=(), geolocation=(), payment=()";
            h.ContentSecurityPolicy = "default-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'";
            if (ctx.Request.IsHttps) h.StrictTransportSecurity = "max-age=31536000";
            if (ctx.Request.Path.StartsWithSegments("/api")) h.CacheControl = "no-store";
            return Task.CompletedTask;
        });
        await next(ctx);
    });

    /// <summary>Refuses a declared oversize body up front; Kestrel's own limit covers chunked ones.</summary>
    public static void UseBodyLimit(this IApplicationBuilder app) => app.Use(async (ctx, next) =>
    {
        if (ctx.Request.ContentLength > MaxBodyBytes)
        {
            ctx.Response.StatusCode = StatusCodes.Status413PayloadTooLarge;
            return;
        }
        await next(ctx);
    });
}
