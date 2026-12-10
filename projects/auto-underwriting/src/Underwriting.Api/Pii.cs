using System.Security.Cryptography;
using System.Text;
using System.Text.RegularExpressions;

namespace Underwriting.Api;

/// <summary>
/// Keyed hashes of anything derived from an SSN. A plain or salted hash would not do: there are only 10^9 SSNs,
/// so without a secret key every one can be tried.
/// </summary>
public sealed partial class PiiHasher
{
    public const int MinPepperLength = 32;

    readonly byte[] key;

    PiiHasher(byte[] key, bool ephemeral) => (this.key, Ephemeral) = (key, ephemeral);

    public bool Ephemeral { get; }

    public static PiiHasher From(string? pepper, bool demo)
    {
        if (string.IsNullOrEmpty(pepper))
            return demo
                ? new PiiHasher(RandomNumberGenerator.GetBytes(32), true)
                : throw new InvalidOperationException($"Pii:Pepper is required ({MinPepperLength} characters or more)");
        return pepper.Length >= MinPepperLength
            ? new PiiHasher(Encoding.UTF8.GetBytes(pepper), false)
            : throw new InvalidOperationException($"Pii:Pepper must be at least {MinPepperLength} characters");
    }

    public string SsnHash(string ssnDigits) => Hmac("ssn\n" + ssnDigits);

    /// <summary>Identifies a submission body, for telling a retry from a reused Idempotency-Key.</summary>
    public string RequestHash(Submission s) => Hmac(FormattableString.Invariant(
        $"request\n{s.ApplicantName}\n{s.Ssn}\n{s.Loan.LoanAmountCents}\n{s.Loan.TermMonths}\n{s.Loan.CollateralValueCents}\n{s.Loan.StatedMonthlyIncomeCents}"));

    string Hmac(string text) => Convert.ToHexString(HMACSHA256.HashData(key, Encoding.UTF8.GetBytes(text))).ToLowerInvariant();

    public static bool ContainsSsnLikeNumber(string text) => SsnLike().IsMatch(text);

    [GeneratedRegex(@"(?<!\d)\d{3}[-. ]?\d{2}[-. ]?\d{4}(?!\d)")]
    private static partial Regex SsnLike();
}
