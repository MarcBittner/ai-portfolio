namespace RequestDesk.Api.Domain;

public sealed record ServiceRequest
{
    public required int Id { get; init; }
    public required string Participant { get; init; }
    public required string Service { get; init; }
    public required string Ask { get; init; }
    public required DateOnly Received { get; init; }
    public required string[] Required { get; init; }
    public List<string> Signed { get; init; } = [];
    public string? ExtensionReason { get; set; }
    public string Status { get; set; } = "open";
    public string? DenialReason { get; set; }
    public DateOnly? DecidedOn { get; set; }
    public string? Letter { get; set; }
    public bool LetterApproved { get; set; }
    public List<string> Audit { get; init; } = [];
}

public sealed class RuleException(string message) : Exception(message);

public static class Rules
{
    public static readonly string[] Disciplines = ["Primary care", "Nursing", "Social work", "Physical therapy", "Dietitian"];

    public static string[] Missing(ServiceRequest r) => r.Required.Except(r.Signed).ToArray();

    public static void Sign(ServiceRequest r, string discipline)
    {
        Open(r);
        if (!r.Required.Contains(discipline)) throw new RuleException($"{discipline} review is not required for this request.");
        if (r.Signed.Contains(discipline)) throw new RuleException($"{discipline} has already signed.");
        r.Signed.Add(discipline);
        r.Audit.Add($"{discipline} review signed");
    }

    public static void Extend(ServiceRequest r, string? reason, DateOnly today)
    {
        Open(r);
        if (r.ExtensionReason is not null) throw new RuleException("This request has already been extended once.");
        if (string.IsNullOrWhiteSpace(reason)) throw new RuleException("An extension needs a written reason.");
        if (today > Clock.Due(r.Received, false)) throw new RuleException("The first deadline has passed, so it cannot be extended now.");
        r.ExtensionReason = reason.Trim();
        r.Audit.Add($"Deadline extended: {r.ExtensionReason}");
    }

    public static void Decide(ServiceRequest r, bool approve, string? reason, DateOnly today)
    {
        Open(r);
        if (Missing(r) is { Length: > 0 } missing)
            throw new RuleException($"Still waiting on: {string.Join(", ", missing)}.");
        if (!approve && string.IsNullOrWhiteSpace(reason)) throw new RuleException("A denial needs a plain-language reason.");
        r.Status = approve ? "approved" : "denied";
        r.DenialReason = approve ? null : reason!.Trim();
        r.DecidedOn = today;
        var late = today > Clock.Due(r.Received, r.ExtensionReason is not null);
        r.Audit.Add($"Request {r.Status}{(late ? " after the deadline" : "")}");
    }

    private static void Open(ServiceRequest r)
    {
        if (r.Status != "open") throw new RuleException($"This request is already {r.Status}.");
    }
}
