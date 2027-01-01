using System.IdentityModel.Tokens.Jwt;
using System.Security.Claims;
using System.Security.Cryptography;
using Microsoft.IdentityModel.Tokens;

namespace Platform.Api;

/// <summary>Short-lived tokens, each for one class session. Without a key from outside, one lives as long as the process.</summary>
public sealed class Tokens(byte[]? key = null)
{
    private readonly SymmetricSecurityKey _key = new(key ?? RandomNumberGenerator.GetBytes(32));

    public TokenValidationParameters Validation => new()
    {
        IssuerSigningKey = _key,
        ValidIssuer = "platform",
        ValidAudience = "platform",
        ClockSkew = TimeSpan.Zero,
    };

    public string Headset(string sessionId, int headset) => Issue(new("sid", sessionId), new("role", "headset"), new("headset", headset.ToString()));

    public string Instructor(string sessionId) => Issue(new("sid", sessionId), new("role", "instructor"));

    private string Issue(params Claim[] claims) => new JwtSecurityTokenHandler().WriteToken(new JwtSecurityToken(
        "platform", "platform", claims, expires: DateTime.UtcNow.AddHours(1),
        signingCredentials: new SigningCredentials(_key, SecurityAlgorithms.HmacSha256)));
}
