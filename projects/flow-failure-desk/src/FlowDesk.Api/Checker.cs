using System.Text.Json.Nodes;

namespace FlowDesk;

public sealed record Finding(string Level, string Action, string Text);

/// <summary>Static checks on a definition before it may move to Production. An "Error" blocks promotion.</summary>
public static class Checker
{
    public static List<Finding> Check(JsonObject definition, Tenant tenant)
    {
        var findings = new List<Finding>();
        var actions = definition["actions"]!.AsObject();
        var fromAgent = definition["triggers"]!.AsObject().Any(t => (string?)t.Value!["kind"] == "Skills");

        foreach (var (name, node) in actions)
        {
            var inputs = node!["inputs"]!;
            var operation = (string?)inputs["host"]?["operationId"];
            var parameters = inputs["parameters"]?.AsObject();

            if (operation == "PostInvoice" && inputs["retryPolicy"] is null)
                findings.Add(new("Error", name, "Calls a rate limited API with no retry policy."));
            if (operation == "CreateRecord" && actions.Any(a => (string?)a.Value!["inputs"]!["host"]?["operationId"] == "PostInvoice"))
                findings.Add(new("Error", name, "Creates a row before a call that can fail, so a resubmitted run writes it twice."));
            if (operation == "PostItem" && parameters is not null)
                foreach (var column in parameters.Select(p => p.Key).Where(k => k.StartsWith("item/")).Select(k => k[5..]))
                    if (!tenant.ListColumns[(string)parameters["table"]!].Contains(column))
                        findings.Add(new("Error", name, $"Writes to column '{column}', which the list does not have."));
        }

        var handlesFailure = actions.Any(a => a.Value!["runAfter"]!.AsObject()
            .Any(d => d.Value!.AsArray().Any(s => (string?)s == "Failed")));
        if (!handlesFailure)
            findings.Add(fromAgent
                ? new("Error", "(flow)", "An agent calls this flow and nothing replies when a step fails.")
                : new("Warning", "(flow)", "No step runs on failure, so the customer finds out before the desk does."));
        return findings;
    }
}
