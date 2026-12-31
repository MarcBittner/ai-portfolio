using System.Globalization;
using Licence.Api;

SQLitePCL.Batteries_V2.Init();
var builder = WebApplication.CreateBuilder(args);
builder.WebHost.ConfigureKestrel(o => o.Limits.MaxRequestBodySize = 4096);
var app = builder.Build();
app.Use(async (ctx, next) =>
{
    ctx.Response.Headers.CacheControl = "no-store";
    ctx.Response.Headers.XContentTypeOptions = "nosniff";
    await next();
});
app.UseDefaultFiles();
app.UseStaticFiles();

app.MapGet("/health", () => "ok");

app.MapGet("/api/parity", (bool? age, bool? residency, bool? waived, bool? length) =>
    Parity.Run(new Fixes(age ?? false, residency ?? false, waived ?? false, length ?? false)));

app.MapPost("/api/move", (Move move) =>
{
    if (move.Product is null || !Sales.Products.Contains(move.Product))
        return Results.ValidationProblem(new Dictionary<string, string[]> { ["product"] = ["fishing, hunting or boat."] });
    var product = Parity.Run(new Fixes(move.Age, move.Residency, move.Waived, move.Length)).Products.Single(p => p.Name == move.Product);
    var moved = product.Differing == 0;
    var message = moved
        ? $"{product.Name}: all {product.Sales} sales match. New sales go to the new code; the old path stays for rollback."
        : $"{product.Name}: refused. {product.Differing} of {product.Sales} sales would be charged differently.";
    return Results.Json(new { moved, message }, statusCode: moved ? 200 : 409);
});

app.MapGet("/api/sale", (string? product, string? born, string? residentSince, string? soldOn, string? boatFeet,
    bool? veteran, bool? agent, bool? age, bool? residency, bool? waived, bool? length) =>
{
    var errors = new Dictionary<string, string[]>();
    if (product is null || !Sales.Products.Contains(product)) errors["product"] = ["fishing, hunting or boat."];
    DateOnly Day(string name, string? value)
    {
        if (DateOnly.TryParseExact(value, "yyyy-MM-dd", CultureInfo.InvariantCulture, DateTimeStyles.None, out var day) && day.Year is >= 1900 and <= 2100) return day;
        errors[name] = ["A date as YYYY-MM-DD, 1900 to 2100."];
        return default;
    }
    var b = Day("born", born);
    var r = Day("residentSince", residentSince);
    var s = Day("soldOn", soldOn);
    var feet = 0;
    if (product == "boat" && (!int.TryParse(boatFeet, out feet) || feet is < 8 or > 60)) errors["boatFeet"] = ["A whole number of feet from 8 to 60."];
    if (errors.Count == 0 && b > s) errors["born"] = ["Cannot be after the day of sale."];
    if (errors.Count == 0 && r > s) errors["residentSince"] = ["Cannot be after the day of sale."];
    if (errors.Count > 0) return Results.ValidationProblem(errors);
    var sale = new Sale(0, product!, b, r, s, feet, veteran ?? false, agent ?? false);
    return Results.Ok(Parity.Compare(sale, new Fixes(age ?? false, residency ?? false, waived ?? false, length ?? false)));
});

app.MapGet("/api/replay", (bool? guarded) => Ledger.Run(guarded ?? false));

app.MapGet("/api/source", () =>
{
    static string Read(string name)
    {
        using var reader = new StreamReader(typeof(Sales).Assembly.GetManifestResourceStream(name)!);
        return reader.ReadToEnd();
    }
    return new { legacy = Read("legacy.cs"), next = Read("new.cs"), ledger = Read("ledger.sql") };
});

app.Run();

public record Move(string? Product, bool Age, bool Residency, bool Waived, bool Length);
public partial class Program;
