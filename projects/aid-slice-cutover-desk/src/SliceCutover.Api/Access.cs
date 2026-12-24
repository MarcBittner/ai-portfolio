using System.Security.Claims;
using System.Security.Cryptography;
using Microsoft.AspNetCore.Authentication.JwtBearer;
using Microsoft.IdentityModel.JsonWebTokens;
using Microsoft.IdentityModel.Tokens;
using SliceCutover.Domain;

namespace SliceCutover;

/// <summary>
/// The API trusts signed bearer tokens and nothing else. The issuer below stands in for the agency's OpenID Connect
/// provider, so a visitor can take any role without an account.
/// </summary>
public static class Access
{
    public const string ReleaseLead = "release-lead", PolicyOfficer = "policy-officer", CampusOfficer = "campus-officer";
    const string Issuer = "sample-issuer", Audience = "slice-cutover-api";
    static readonly SymmetricSecurityKey Key = new(RandomNumberGenerator.GetBytes(32));

    public static void AddAccess(this IServiceCollection services)
    {
        services.AddAuthentication(JwtBearerDefaults.AuthenticationScheme).AddJwtBearer(o =>
        {
            o.MapInboundClaims = false;
            o.TokenValidationParameters = new()
            {
                ValidIssuer = Issuer, ValidAudience = Audience, IssuerSigningKey = Key, ValidAlgorithms = [SecurityAlgorithms.HmacSha256],
                RoleClaimType = "role", ClockSkew = TimeSpan.FromSeconds(5),
            };
        });
        services.AddAuthorizationBuilder()
            .AddPolicy(ReleaseLead, p => p.RequireRole(ReleaseLead))
            .AddPolicy(PolicyOfficer, p => p.RequireRole(PolicyOfficer))
            .AddPolicy(CampusOfficer, p => p.RequireRole(CampusOfficer).RequireClaim("campus"));
    }

    public static string Issue(string? role, string? campus, DateTime now)
    {
        if (role is not (ReleaseLead or PolicyOfficer or CampusOfficer)) throw new InputError("Unknown role.");
        var claims = new List<Claim> { new("role", role) };
        if (role == CampusOfficer)
            claims.Add(new("campus", campus is not null && Sample.Campuses.ContainsKey(campus) ? campus : throw new InputError("Unknown campus.")));
        return new JsonWebTokenHandler().CreateToken(new SecurityTokenDescriptor
        {
            Issuer = Issuer, Audience = Audience, Subject = new(claims), NotBefore = now, IssuedAt = now, Expires = now.AddMinutes(15),
            SigningCredentials = new(Key, SecurityAlgorithms.HmacSha256),
        });
    }
}
