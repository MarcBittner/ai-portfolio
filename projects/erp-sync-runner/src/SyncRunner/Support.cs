namespace SyncRunner;

public record Replay(string Role, string? Code, decimal? Amount);

/// <summary>What support and account managers may do with a record a sync could not write.</summary>
public class Support(Store store, Engine engine)
{
    public const string Agent = "Support";
    public const string Manager = "Account manager";

    public async Task<string> Fix(int id, Replay replay)
    {
        RequireRole(replay.Role);
        var issue = await store.OpenIssue(id);
        if (issue.Status != "rejected") throw new Refused("A held price is approved or declined, not edited.");
        var row = new Row(issue.ExternalId, (replay.Code ?? issue.Code).Trim().ToUpperInvariant(), issue.Tier,
            replay.Amount ?? issue.Amount, issue.Version);
        var pipeline = engine.Find(issue.Pipeline);
        var check = await store.Preview(pipeline, row);
        if (check.Outcome == Outcome.Rejected) throw new Refused($"Still not valid. {check.Reason}");
        if (check.Outcome == Outcome.Held)
            throw new Refused("This fix is a large price drop. Ask an account manager to correct it in the ERP.");
        var decision = await store.Apply(pipeline, row, issue.RunId, approved: false);
        var result = decision.Outcome == Outcome.Applied
            ? $"Replayed {issue.ExternalId} as {row.Code}, value {row.Amount:0.##}."
            : $"Closed {issue.ExternalId}: a newer version is already on the platform.";
        await store.Close(id, "resolved", result);
        await store.Audit(replay.Role, result);
        return result;
    }

    public async Task<string> Decide(int id, string role, bool approve)
    {
        RequireRole(role);
        if (role != Manager) throw new Refused("Only an account manager can approve or decline a price change.");
        var issue = await store.OpenIssue(id);
        if (issue.Status != "held") throw new Refused("Only a held price can be approved or declined.");
        var result = $"Declined {issue.ExternalId}. The old price stays.";
        if (approve)
        {
            var row = new Row(issue.ExternalId, issue.Code, issue.Tier, issue.Amount, issue.Version);
            var decision = await store.Apply(engine.Find(issue.Pipeline), row, issue.RunId, approved: true);
            result = decision.Outcome == Outcome.Applied
                ? $"Approved {issue.ExternalId}: {issue.Code} tier {issue.Tier} is now {issue.Amount:0.00}."
                : $"Closed {issue.ExternalId}: a newer version is already on the platform.";
        }
        await store.Close(id, approve ? "resolved" : "declined", result);
        await store.Audit(role, result);
        return result;
    }

    private static void RequireRole(string role)
    {
        if (role is not (Agent or Manager)) throw new Refused("Choose who you are acting as.");
    }
}
