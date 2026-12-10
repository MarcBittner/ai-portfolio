using System.Globalization;
using System.Text.RegularExpressions;

namespace Underwriting.Api;

// The numbers are nullable so that an omitted one is refused rather than read as 0.
public sealed record SubmitRequest(string? ApplicantName, string? Ssn, long? LoanAmountCents, int? TermMonths, long? CollateralValueCents, long? StatedMonthlyIncomeCents)
{
    // A record prints every property by default; this one must never reach a log that way.
    public override string ToString() => "SubmitRequest(redacted)";
}

/// <summary>A validated, normalised submission: name trimmed with single spaces, SSN as nine digits.</summary>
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
    public const long MinCollateralCents = 1;
    public const long MaxCollateralCents = 1_000_000_000;
    public const long MinIncomeCents = 100;
    public const long MaxIncomeCents = 100_000_000;
    public const int MaxFailNext = 20;
    public const int MaxLatencyMs = 10_000;

    public static bool IsIdempotencyKey(string key) => IdempotencyKey().IsMatch(key);

    /// <summary>Null and a message when invalid. Messages never repeat the submitted value.</summary>
    public static (Submission? Submission, string? Problem) Check(SubmitRequest r, bool demo)
    {
        var typed = r.ApplicantName?.Trim() ?? "";
        if (typed.Any(IsUnprintable)) return Fail("applicantName must not contain control characters");
        var name = Whitespace().Replace(typed, " ");
        if (name.Length is < MinNameLength or > MaxNameLength) return Fail($"applicantName must be {MinNameLength} to {MaxNameLength} characters");
        if (PiiHasher.ContainsSsnLikeNumber(name)) return Fail("applicantName must not contain a Social Security number");

        if (r.Ssn is null || !Ssn().IsMatch(r.Ssn)) return Fail("ssn must be nine digits, with or without dashes");
        var ssn = r.Ssn.Replace("-", "");
        if (demo && ssn[0] != '9') return Fail("This is a demo: use a made-up SSN starting with 9, never a real one");

        if (r.LoanAmountCents is not (long loan and >= MinLoanCents and <= MaxLoanCents)) return Fail($"loanAmountCents is required, {MinLoanCents} to {MaxLoanCents}");
        if (r.TermMonths is not (int term and >= 1 and <= Calculations.MaxTermMonths)) return Fail($"termMonths is required, 1 to {Calculations.MaxTermMonths}");
        if (r.CollateralValueCents is not (long collateral and >= MinCollateralCents and <= MaxCollateralCents)) return Fail($"collateralValueCents is required, {MinCollateralCents} to {MaxCollateralCents}");
        if (r.StatedMonthlyIncomeCents is not (long income and >= MinIncomeCents and <= MaxIncomeCents)) return Fail($"statedMonthlyIncomeCents is required, {MinIncomeCents} to {MaxIncomeCents}");

        return (new Submission(name, ssn, new LoanRequest(loan, term, collateral, income)), null);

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
        if (PiiHasher.ContainsSsnLikeNumber(text) || Names(text, applicantName))
            throw Invalid("Leave the applicant's name and Social Security number out of the reason");
        return text;

        static ReviewRuleException Invalid(string message) => new(ReviewWorkflow.InvalidReason, message);
    }

    /// <summary>Whether the text has the whole name, or any part of it of two characters or more, as a word.</summary>
    static bool Names(string text, string name)
    {
        var spaced = Whitespace().Replace(text, " ");
        var whole = Whitespace().Replace(name, " ");
        return whole.Split([' ', '-', ',', '.'], StringSplitOptions.RemoveEmptyEntries).Append(whole)
            .Where(part => part.Length >= 2)
            .Any(part => Regex.IsMatch(spaced, $@"(?<![\p{{L}}\p{{N}}]){Regex.Escape(part)}(?![\p{{L}}\p{{N}}])", RegexOptions.IgnoreCase | RegexOptions.CultureInvariant));
    }

    // Format characters include the bidirectional overrides that can disguise text on screen.
    static bool IsUnprintable(char c) =>
        char.IsControl(c) || char.GetUnicodeCategory(c) is UnicodeCategory.Format or UnicodeCategory.LineSeparator or UnicodeCategory.ParagraphSeparator;

    [GeneratedRegex(@"\A[A-Za-z0-9_-]{8,100}\z")]
    private static partial Regex IdempotencyKey();

    [GeneratedRegex(@"\A([0-9]{9}|[0-9]{3}-[0-9]{2}-[0-9]{4})\z")]
    private static partial Regex Ssn();

    [GeneratedRegex(@"\s+")]
    private static partial Regex Whitespace();
}
