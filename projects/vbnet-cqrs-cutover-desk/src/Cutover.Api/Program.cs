using System.Security.Claims;
using System.Security.Cryptography;
using System.Text.RegularExpressions;
using Cutover.Api;
using Microsoft.AspNetCore.Authentication.JwtBearer;
using Microsoft.IdentityModel.JsonWebTokens;
using Microsoft.IdentityModel.Tokens;

const string Issuer = "https://demo-identity.invalid";
const string Audience = "orders-api";
var key = new SymmetricSecurityKey(RandomNumberGenerator.GetBytes(32));
var roles = new Dictionary<string, (string Name, string Scope)>
{
    ["developer"] = ("Dana Developer (made up)", "orders.read"),
    ["release-manager"] = ("Rui Release (made up)", "orders.read release.approve"),
};

var builder = WebApplication.CreateBuilder(args);
builder.Services.AddAuthentication(JwtBearerDefaults.AuthenticationScheme).AddJwtBearer(o =>
{
    o.MapInboundClaims = false;
    o.TokenValidationParameters = new TokenValidationParameters
    {
        ValidIssuer = Issuer, ValidAudience = Audience, IssuerSigningKey = key,
        ValidAlgorithms = [SecurityAlgorithms.HmacSha256], ClockSkew = TimeSpan.FromSeconds(30),
    };
});
builder.Services.AddAuthorization(o => o.AddPolicy("release.approve", p => p.RequireAssertion(c =>
    c.User.FindFirstValue("scope")?.Split(' ').Contains("release.approve") == true)));
builder.Services.AddSingleton<IQueryHandler<PriceOrderQuery, Price>, PriceOrderHandler>();
builder.Services.AddSingleton<ParityHandler>();
builder.Services.AddSingleton<IQueryHandler<RunParityQuery, ParityReport>>(s => s.GetRequiredService<ParityHandler>());
builder.Services.AddSingleton<ICommandHandler<ApproveReleaseCommand, ReleaseDecision>, ApproveReleaseHandler>();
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
app.UseAuthentication();
app.UseAuthorization();

app.MapGet("/health", () => "ok");

app.MapGet("/api/parity", (bool? rounding, bool? codes, bool? weight, IQueryHandler<RunParityQuery, ParityReport> handler) =>
    handler.Handle(new RunParityQuery(new Fixes(rounding ?? false, codes ?? false, weight ?? false))));

app.MapGet("/api/price", (string? quantity, string? unitPrice, string? weightKg, string? customerCode,
    bool? rounding, bool? codes, bool? weight, ParityHandler handler) =>
{
    var errors = new Dictionary<string, string[]>();
    var inv = System.Globalization.CultureInfo.InvariantCulture;
    const System.Globalization.NumberStyles Plain = System.Globalization.NumberStyles.AllowDecimalPoint;
    if (!int.TryParse(quantity, out var q) || q is < 1 or > 10000) errors["quantity"] = ["A whole number from 1 to 10000."];
    if (!decimal.TryParse(unitPrice, Plain, inv, out var u) || u < 0.01m || u > 10000m) errors["unitPrice"] = ["A price from 0.01 to 10000."];
    if (!decimal.TryParse(weightKg, Plain, inv, out var w) || w < 0.1m || w > 1000m) errors["weightKg"] = ["A weight from 0.1 to 1000 kg."];
    if (customerCode is null || !Regex.IsMatch(customerCode, "^[A-Za-z0-9-]{1,12}$")) errors["customerCode"] = ["1 to 12 letters, digits or dashes."];
    if (errors.Count > 0) return Results.ValidationProblem(errors);
    return Results.Ok(handler.Compare(0, new Order(q, u, w, customerCode!), new Fixes(rounding ?? false, codes ?? false, weight ?? false)));
});

app.MapPost("/api/token", (TokenRequest request) =>
{
    if (request.Role is null || !roles.TryGetValue(request.Role, out var role))
        return Results.ValidationProblem(new Dictionary<string, string[]> { ["role"] = ["developer or release-manager."] });
    var claims = new Dictionary<string, object> { ["sub"] = role.Name, ["scope"] = role.Scope };
    var token = new JsonWebTokenHandler().CreateToken(new SecurityTokenDescriptor
    {
        Issuer = Issuer, Audience = Audience, Claims = claims, Expires = DateTime.UtcNow.AddMinutes(10),
        SigningCredentials = new SigningCredentials(key, SecurityAlgorithms.HmacSha256),
    });
    return Results.Ok(new { token, name = role.Name, scope = role.Scope });
});

app.MapPost("/api/release", (ReleaseRequest r, ClaimsPrincipal user, ICommandHandler<ApproveReleaseCommand, ReleaseDecision> handler) =>
{
    if (r.Stage is null || !ApproveReleaseHandler.Stages.Contains(r.Stage))
        return Results.ValidationProblem(new Dictionary<string, string[]> { ["stage"] = ["UAT, Pre-production or Production."] });
    var decision = handler.Handle(new ApproveReleaseCommand(r.Stage, new Fixes(r.Rounding, r.Codes, r.Weight), user.FindFirstValue("sub") ?? ""));
    return decision.Approved ? Results.Ok(decision) : Results.Json(decision, statusCode: 409);
}).RequireAuthorization("release.approve");

app.MapGet("/api/source", () =>
{
    static string Read(string name)
    {
        using var reader = new StreamReader(typeof(PriceOrderHandler).Assembly.GetManifestResourceStream(name)!);
        return reader.ReadToEnd();
    }
    return new { legacy = Read("legacy.vb"), ported = Read("port.cs") };
});

app.Run();

public record TokenRequest(string? Role);
public record ReleaseRequest(string? Stage, bool Rounding, bool Codes, bool Weight);
public partial class Program;
