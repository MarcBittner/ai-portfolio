using System.Threading.RateLimiting;
using Microsoft.AspNetCore.HttpOverrides;

namespace OrderLedger.Api;

public record DemoOptions(bool Enabled);

public static class Hosting
{
    public static void AddStore<T>(this IServiceCollection services, Func<IServiceProvider, T> create)
        where T : class, IOrderStore, IErpLedger, IErpSandbox
    {
        services.AddSingleton(create);
        services.AddSingleton<IOrderStore>(sp => sp.GetRequiredService<T>());
        services.AddSingleton<IErpSandbox>(sp => sp.GetRequiredService<T>());
        services.AddSingleton<IErpLedger>(sp => new FaultInjectingLedger(sp.GetRequiredService<T>(), sp.GetRequiredService<ErpFaults>()));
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
}
