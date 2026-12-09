using System.Globalization;
using System.Text.RegularExpressions;

namespace Underwriting.Api;

public sealed record SubmitRequest(string? ApplicantName, string? Ssn, long LoanAmountCents, int TermMonths, long CollateralValueCents, long StatedMonthlyIncomeCents)
{
    // A record prints every property by default; this one must never reach a log that way.
    public override string ToString() => "SubmitRequest(redacted)";
}

/// <summary>A validated, normalised submission: name trimmed, SSN as nine digits.</summary>
public sealed record Submission(string ApplicantName, string Ssn, LoanRequest Loan)
{
    public override string ToString() => "Submission(redacted)";
}

public sealed record ActionRequest(ReviewActionKind? Action, string? Reason, IReadOnlyList<string?>? ReasonCodes);

public sealed record OverrideRequest(string? Reason);

public sealed record ProviderUpdate(bool? Outage, int? FailNext, int? LatencyMs);

public static partial class Validation
{
    public const int MinNameLength = 2;
    public const int MaxNameLength = 100;
    // Wider than the lending limits on purpose: the rules decline out-of-policy requests, with a reason.
    public const long MinLoanCents = 1;
    public const long MaxLoanCents = 100_000_000;
    public const long MaxCollateralCents = 1_000_000_000;
    public const long MinIncomeCents = 100;
    public const long MaxIncomeCents = 100_000_000;
    public const int MaxFailNext = 20;
    public const int MaxLatencyMs = 10_000;

    public static bool IsIdempotencyKey(string key) => IdempotencyKey().IsMatch(key);

    /// <summary>Null and a message when invalid. Messages never repeat the submitted value.</summary>
    public static (Submission? Submission, string? Problem) Check(SubmitRequest r, bool demo)
    {
        var name = r.ApplicantName?.Trim() ?? "";
        if (name.Length is < MinNameLength or > MaxNameLength) return Fail($"applicantName must be {MinNameLength} to {MaxNameLength} characters");
        if (name.Any(IsUnprintable)) return Fail("applicantName must not contain control characters");
        if (PiiHasher.ContainsSsnLikeNumber(name)) return Fail("applicantName must not contain a Social Security number");

        if (r.Ssn is null || !Ssn().IsMatch(r.Ssn)) return Fail("ssn must be nine digits, with or without dashes");
        var ssn = r.Ssn.Replace("-", "");
        if (demo && ssn[0] != '9') return Fail("This is a demo: use a made-up SSN starting with 9, never a real one");

        if (r.LoanAmountCents is < MinLoanCents or > MaxLoanCents) return Fail($"loanAmountCents must be {MinLoanCents} to {MaxLoanCents}");
        if (r.TermMonths is < 1 or > Calculations.MaxTermMonths) return Fail($"termMonths must be 1 to {Calculations.MaxTermMonths}");
        if (r.CollateralValueCents is < 0 or > MaxCollateralCents) return Fail($"collateralValueCents must be 0 to {MaxCollateralCents}");
        if (r.StatedMonthlyIncomeCents is < MinIncomeCents or > MaxIncomeCents) return Fail($"statedMonthlyIncomeCents must be {MinIncomeCents} to {MaxIncomeCents}");

        return (new Submission(name, ssn, new LoanRequest(r.LoanAmountCents, r.TermMonths, r.CollateralValueCents, r.StatedMonthlyIncomeCents)), null);

        static (Submission?, string?) Fail(string problem) => (null, problem);
    }

    /// <summary>
    /// The trimmed reason. It is copied into the audit trail, which must hold no personal data, so one that names
    /// the applicant or carries something shaped like an SSN is refused.
    /// </summary>
    public static string Reason(string? reason, string applicantName)
    {
        var text = reason?.Trim() ?? "";
        if (text.Length is < ReviewWorkflow.MinReasonLength or > ReviewWorkflow.MaxReasonLength)
            throw Invalid($"Give a reason of {ReviewWorkflow.MinReasonLength} to {ReviewWorkflow.MaxReasonLength} characters");
        if (text.Any(c => c is not ('\r' or '\n' or '\t') && IsUnprintable(c)))
            throw Invalid("The reason must not contain control characters");
        if (PiiHasher.ContainsSsnLikeNumber(text) || text.Contains(applicantName, StringComparison.OrdinalIgnoreCase))
            throw Invalid("Leave the applicant's name and Social Security number out of the reason");
        return text;

        static ReviewRuleException Invalid(string message) => new(ReviewWorkflow.InvalidReason, message);
    }

    // Format characters include the bidirectional overrides that can disguise text on screen.
    static bool IsUnprintable(char c) =>
        char.IsControl(c) || char.GetUnicodeCategory(c) is UnicodeCategory.Format or UnicodeCategory.LineSeparator or UnicodeCategory.ParagraphSeparator;

    [GeneratedRegex(@"\A[A-Za-z0-9_-]{8,100}\z")]
    private static partial Regex IdempotencyKey();

    [GeneratedRegex(@"\A([0-9]{9}|[0-9]{3}-[0-9]{2}-[0-9]{4})\z")]
    private static partial Regex Ssn();
}
