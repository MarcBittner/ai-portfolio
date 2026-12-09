using System.Buffers.Binary;
using System.Security.Cryptography;
using System.Text;

namespace Underwriting.Api.Pulls;

public sealed class FakeCreditBureau(ProviderControls controls) : ICreditBureau
{
    public async Task<BureauReport> Fetch(PullSubject subject, CancellationToken ct)
    {
        await controls.Simulate(Sources.CreditBureau, ct);
        return FakeData.Bureau(subject.Ssn);
    }
}

public sealed class FakeIncomeVerifier(ProviderControls controls) : IIncomeVerifier
{
    public async Task<IncomeReport> Fetch(PullSubject subject, CancellationToken ct)
    {
        await controls.Simulate(Sources.Income, ct);
        return FakeData.Income(subject.Ssn);
    }
}

public sealed class FakeIdentityCheck(ProviderControls controls) : IIdentityCheck
{
    public async Task<IdentityReport> Fetch(PullSubject subject, CancellationToken ct)
    {
        await controls.Simulate(Sources.Identity, ct);
        return FakeData.Identity(subject.Ssn);
    }
}

/// <summary>The preset table in docs/api.md; any other SSN gets data derived from its SHA-256.</summary>
internal static class FakeData
{
    public static BureauReport Bureau(string ssn) => LastFour(ssn) switch
    {
        "0001" => new(765, 9, 0, 0, 90_000),
        "0002" => new(null, 1, 0, 0, 15_000),
        "0003" => new(700, 7, 0, 0, 320_000),
        "0004" => throw new TransientProviderException("Simulated provider failure") { ApplicantOnly = true },
        "0005" => new(720, 8, 0, 0, 80_000),
        _ => DerivedBureau(Hash(ssn)),
    };

    public static IncomeReport Income(string ssn) => LastFour(ssn) switch
    {
        "0001" => new(700_000, 48),
        "0002" => new(700_000, 30),
        "0003" => new(700_000, 60),
        "0004" => new(700_000, 40),
        "0005" => new(700_000, 36),
        _ => DerivedIncome(Hash(ssn)),
    };

    public static IdentityReport Identity(string ssn) => LastFour(ssn) switch
    {
        "0001" or "0002" or "0003" or "0004" => new(IdentityMatch.Match, 0),
        "0005" => new(IdentityMatch.Mismatch, 1),
        _ => DerivedIdentity(Hash(ssn)),
    };

    private static BureauReport DerivedBureau(byte[] h)
    {
        int? score = h[0] < 12 ? null : 560 + Number(h, 1) % 261;
        return new BureauReport(
            score,
            TradelineCount: score is null ? h[3] % 2 : 2 + h[3] % 14,
            DerogatoryCount: h[4] < 200 ? 0 : 1 + h[4] % 4,
            BankruptcyCount: h[5] < 248 ? 0 : 1,
            MonthlyDebtCents: 20_000 + Number(h, 6) % 200 * 1_000);
    }

    private static IncomeReport DerivedIncome(byte[] h) =>
        new(400_000 + Number(h, 8) % 81 * 10_000, EmploymentMonths: 2 + Number(h, 10) % 180);

    private static IdentityReport DerivedIdentity(byte[] h)
    {
        var match = h[12] < 235 ? IdentityMatch.Match : h[12] < 248 ? IdentityMatch.Partial : IdentityMatch.Mismatch;
        return new IdentityReport(match, match == IdentityMatch.Mismatch || h[13] >= 250 ? 1 : 0);
    }

    private static int Number(byte[] h, int at) => BinaryPrimitives.ReadUInt16BigEndian(h.AsSpan(at));

    // Digits only, so the same SSN with or without dashes gets the same data.
    private static string Digits(string ssn) => string.Concat(ssn.Where(char.IsAsciiDigit));

    private static byte[] Hash(string ssn) => SHA256.HashData(Encoding.ASCII.GetBytes(Digits(ssn)));

    private static string LastFour(string ssn)
    {
        var digits = Digits(ssn);
        return digits.Length < 4 ? digits : digits[^4..];
    }
}
