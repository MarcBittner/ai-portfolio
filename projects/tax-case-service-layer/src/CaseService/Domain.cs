namespace CaseService;

public sealed record User(string Id, string Name, string Role);

public static class Users
{
    public static readonly User[] All =
    [
        new("rivera", "Agent Rivera", "agent"),
        new("okafor", "Agent Okafor", "agent"),
        new("chen", "Manager Chen", "manager"),
        new("audit", "Compliance auditor", "auditor"),
    ];

    public static User? Find(string? id) => All.FirstOrDefault(u => u.Id == id);
}

public sealed record CaseRecord(
    string Id, long LegacyCaseId, string Client, string Program, decimal BalanceOwed, string Stage,
    string Assignee, bool PoaSigned, bool FinancialsReceived, int UnfiledReturns, long Version);

public sealed record FieldError(string Code, string Field, string Message);

public sealed class ApiError(int status, string code, string title, params FieldError[] errors) : Exception(title)
{
    public int Status { get; } = status;
    public string Code { get; } = code;
    public IReadOnlyList<FieldError> Errors { get; } = errors;
}

public static class Rules
{
    public static readonly string[] Stages = ["Intake", "Investigation", "Filing", "IRS review", "Resolved"];

    public static void RequireRead(User user, CaseRecord c)
    {
        if (user.Role == "agent" && c.Assignee != user.Id)
            throw new ApiError(403, "NOT_YOUR_CASE", "Agents can only open cases assigned to them.");
    }

    public static void RequireWrite(User user, CaseRecord c)
    {
        if (user.Role == "auditor")
            throw new ApiError(403, "READ_ONLY_ROLE", "Auditors can read cases but not change them.");
        RequireRead(user, c);
    }

    // Returns every broken rule at once, so the caller can fix them in one pass.
    public static void CheckStageChange(User user, CaseRecord c, string next)
    {
        var from = Array.IndexOf(Stages, c.Stage);
        var to = Array.IndexOf(Stages, next);
        var broken = new List<FieldError>();
        if (to < 0)
            throw new ApiError(400, "VALIDATION_FAILED", "The request is not valid.",
                new FieldError("UNKNOWN_STAGE", "stage", $"Stage must be one of: {string.Join(", ", Stages)}."));
        if (to != from + 1)
            broken.Add(new("STAGE_ORDER", "stage", $"A case moves one stage at a time. It is at {c.Stage}."));
        if (to >= 1 && !c.PoaSigned)
            broken.Add(new("POA_REQUIRED", "poaSigned", "A signed Form 2848 (power of attorney) is needed before anyone contacts the IRS."));
        if (to >= 2 && !c.FinancialsReceived && c.Program is "Offer in compromise" or "Installment agreement")
            broken.Add(new("FINANCIALS_REQUIRED", "financialsReceived", $"{c.Program} needs the Form 433-A financial statement before filing."));
        if (to >= 2 && c.UnfiledReturns > 0 && c.Program == "Offer in compromise")
            broken.Add(new("UNFILED_RETURNS", "unfiledReturns", $"{c.UnfiledReturns} tax return(s) are still unfiled. The IRS will not consider an offer until all are filed."));
        if (next == "Resolved" && user.Role != "manager")
            broken.Add(new("MANAGER_CLOSES", "stage", "Only a manager can mark a case resolved."));
        if (broken.Count > 0)
            throw new ApiError(422, "RULES_NOT_MET", "The case cannot move to that stage yet.", [.. broken]);
    }
}
