namespace ColumnProof;

using Row = Dictionary<string, string>;

public sealed record LoadRequest(string? Column, bool Loaded);

public static class Api
{
    sealed record Partner(PartnerConfig Config, Table Records, Table File, FileCheck Check);

    public static WebApplication Build(string[] args)
    {
        var builder = WebApplication.CreateSlimBuilder(new WebApplicationOptions
        {
            Args = args,
            ContentRootPath = AppContext.BaseDirectory,
            WebRootPath = "wwwroot",
        });
        if (!args.Contains("--urls")) builder.WebHost.UseUrls($"http://0.0.0.0:{Environment.GetEnvironmentVariable("PORT") ?? "8080"}");
        builder.WebHost.ConfigureKestrel(k => k.Limits.MaxRequestBodySize = 4096);
        var app = builder.Build();

        var data = Path.Combine(AppContext.BaseDirectory, "data");
        var partners = Directory.GetFiles(Path.Combine(data, "config"), "*.json")
            .Select(f => PartnerConfig.Read(System.IO.File.ReadAllText(f)))
            .OrderBy(c => c.Order)
            .Select(c =>
            {
                var records = Table.Read(Path.Combine(data, "today", c.Partner + ".records.csv"));
                var file = Table.Read(Path.Combine(data, "today", c.Partner + ".file.csv"));
                return new Partner(c, records, file, Comparison.Check(c, records, file));
            })
            .ToList();
        var view = new HeldView(partners.First(p => p.Check.Held).Config, partners.First(p => p.Check.Held).Records,
            partners.First(p => p.Check.Held).File, partners.First(p => p.Check.Held).Check);
        var score = new Lazy<Score>(() => Count.Run(data));

        app.Use((context, next) =>
        {
            context.Response.Headers.CacheControl = "no-store";
            context.Response.Headers.ContentSecurityPolicy = "default-src 'self'; img-src 'self' data:; base-uri 'none'; frame-ancestors 'self' https://*.tanglement.dev";
            context.Response.Headers.XContentTypeOptions = "nosniff";
            return next(context);
        });
        app.UseDefaultFiles();
        app.UseStaticFiles();

        app.MapGet("/health", () => Results.Ok(new { status = "ok" }));
        app.MapGet("/api/today", () => Results.Ok(new
        {
            files = partners.Select(p => new
            {
                label = p.Config.Label,
                owner = p.Config.Owner,
                rows = p.File.Rows.Count,
                rowWord = p.Config.RowWord,
                status = p.Check.Held ? "held" : "loaded",
                columns = p.Check.Fields.Count,
                repeated = p.Check.Repeated,
            }),
            held = view.Summary(),
        }));
        app.MapPost("/api/compare", () => Results.Ok(view.Compare()));
        app.MapPost("/api/load", (LoadRequest request) => view.Load(request));
        app.MapGet("/api/count", () => Results.Ok(score.Value));
        return app;
    }
}
