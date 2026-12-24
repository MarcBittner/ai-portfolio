using System.Collections.Concurrent;
using Grants.Plugins;
using Grants.Web;
using Microsoft.Xrm.Sdk;

var builder = WebApplication.CreateBuilder(args);
builder.WebHost.ConfigureKestrel(o => o.Limits.MaxRequestBodySize = 8 * 1024);
var app = builder.Build();

var visitors = new ConcurrentDictionary<string, (Platform Platform, DateTime Seen)>();

Platform Visitor(HttpContext http)
{
    var id = http.Request.Cookies["sid"];
    if (id is not null && visitors.TryGetValue(id, out var found))
    {
        visitors[id] = (found.Platform, DateTime.UtcNow);
        return found.Platform;
    }
    while (visitors.Count >= 200) visitors.TryRemove(visitors.MinBy(v => v.Value.Seen).Key, out _);
    id = Guid.NewGuid().ToString("N");
    var platform = Seed.New(DateTime.UtcNow.Date);
    visitors[id] = (platform, DateTime.UtcNow);
    http.Response.Cookies.Append("sid", id, new CookieOptions { HttpOnly = true, SameSite = SameSiteMode.Strict });
    return platform;
}

app.Use(async (http, next) =>
{
    var h = http.Response.Headers;
    h["Content-Security-Policy"] = "default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'";
    h["X-Content-Type-Options"] = "nosniff";
    h["Referrer-Policy"] = "no-referrer";
    if (http.Request.Path.StartsWithSegments("/api")) h["Cache-Control"] = "private, no-store";
    await next();
});
app.UseDefaultFiles();
app.UseStaticFiles();

app.MapGet("/health", () => new { status = "ok" });
app.MapGet("/api/state", (HttpContext http) => View(Visitor(http), Who(http)));
app.MapGet("/api/fitgap", () => FitGap.All);
app.MapGet("/api/checks", () => Checks.Run(DateTime.UtcNow.Date));

app.MapPost("/api/approve/{id:guid}", (HttpContext http, Guid id) => Reply(Visitor(http).ApproveAward(Who(http), id)));
app.MapPost("/api/submit/{id:guid}", (HttpContext http, Guid id) => Reply(Visitor(http).Submit(Who(http), id)));
app.MapPost("/api/applications", (HttpContext http, NewApplication form) =>
{
    var platform = Visitor(http);
    var bad = form.Name is null || form.TaxId is null || form.Name.Length > 80 || form.TaxId.Length > 20
        || form.Requested is < 0 or > 10_000_000 || form.Match is < 0 or > 10_000_000
        || !platform.Table(Tables.Opportunity).Any(o => o.Id == form.Opportunity);
    if (bad) return Results.BadRequest(new { message = "Check the field lengths and amounts." });
    if (platform.Table(Tables.Application).Count() >= 30)
        return Results.Json(new { message = "This demo holds 30 applications. Press Reset sample data." }, statusCode: 409);
    return Reply(platform.Create(Who(http), Checks.New(form.Opportunity, form.Requested, form.Match, form.TaxId!.Trim(), form.Name!.Trim())));
});
app.MapPost("/api/extensions", (HttpContext http, Toggle t) =>
{
    Visitor(http).CustomCode = t.On;
    return Results.Ok();
});
app.MapPost("/api/reset", (HttpContext http) =>
{
    if (http.Request.Cookies["sid"] is { } id && visitors.TryGetValue(id, out _))
        visitors[id] = (Seed.New(DateTime.UtcNow.Date), DateTime.UtcNow);
    return Results.Ok();
});

app.Run();

static User Who(HttpContext http) =>
    Platform.Users.FirstOrDefault(u => u.Key == http.Request.Headers["X-Demo-User"].ToString()) ?? Platform.Users[1];

static IResult Reply(Outcome o) => Results.Json(o, statusCode: o.Ok ? 200 : 422);

static object View(Platform p, User user)
{
    lock (p)
    {
        var awards = p.Table(Tables.Award).ToList();
        return new
        {
            customCode = p.CustomCode,
            users = Platform.Users.Select(u => new { u.Key, u.Name, u.Role, u.Unit }),
            opportunities = p.Table(Tables.Opportunity).OrderBy(o => o.Id).Select(o =>
            {
                var budget = o.GetAttributeValue<Money>("grt_budget").Value;
                var committed = awards.Where(a => a.GetAttributeValue<EntityReference>("grt_opportunityid").Id == o.Id)
                    .Sum(a => a.GetAttributeValue<Money>("grt_amount").Value);
                return new
                {
                    id = o.Id,
                    name = o.GetAttributeValue<string>("grt_name"),
                    budget,
                    committed,
                    ceiling = o.GetAttributeValue<Money>("grt_ceiling").Value,
                    closes = o.GetAttributeValue<DateTime>("grt_closeson").ToString("yyyy-MM-dd"),
                };
            }).ToList(),
            applications = p.Table(Tables.Application)
                .Where(a => a.GetAttributeValue<string>("grt_unit") == user.Unit)
                .OrderBy(a => a.Id.ToString().StartsWith("33333333") ? 0 : 1).ThenBy(a => a.Id)
                .Select(a =>
                {
                    var award = awards.FirstOrDefault(w => w.GetAttributeValue<EntityReference>("grt_applicationid").Id == a.Id);
                    var author = a.GetAttributeValue<EntityReference>("createdby").Id;
                    return new
                    {
                        id = a.Id,
                        name = a.GetAttributeValue<string>("grt_name"),
                        requested = a.GetAttributeValue<Money>("grt_requestedamount").Value,
                        status = a.GetAttributeValue<OptionSetValue>("statuscode").Value,
                        enteredBy = Platform.Users.First(u => u.Id == author).Name,
                        payments = award is null ? [] : p.Table(Tables.Disbursement)
                            .Where(d => d.GetAttributeValue<EntityReference>("grt_awardid").Id == award.Id)
                            .OrderBy(d => d.GetAttributeValue<int>("grt_quarter"))
                            .Select(d => d.GetAttributeValue<Money>("grt_amount").Value).ToList(),
                    };
                }).ToList(),
        };
    }
}

public sealed record NewApplication(string? Name, string? TaxId, Guid Opportunity, decimal Requested, decimal Match);
public sealed record Toggle(bool On);
public partial class Program;
