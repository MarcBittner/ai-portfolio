using System.Text.Json;
using System.Text.Json.Nodes;

namespace FlowDesk;

public sealed record Diagnosis(string Cause, string Explanation, string Fix, string Owner);

public sealed record QueueRow(string Id, string Customer, string Kind, string Flow, string Reported, int HoursOpen, int FailedRuns);

public sealed record DiffLine(string Mark, string Text);

public sealed record CaseView(QueueRow Case, string Environment, FlowError Error, Diagnosis Diagnosis,
    List<Finding> Findings, List<DiffLine> Diff, string[] EnvironmentChanges, FailedRun[] Runs);

public sealed record ReplayView(bool Fixed, int Succeeded, int Failed, int Duplicates, List<RunResult> Runs);

public sealed record Release(bool Promoted, List<string> Blockers, List<string> ReleaseNote, string CustomerUpdate);

public static class Desk
{
    public static IEnumerable<QueueRow> Queue() => Cases.All.OrderByDescending(c => c.HoursOpen).Select(Row);

    private static QueueRow Row(SupportCase c) => new(c.Id, c.Customer, c.Kind, c.Flow, c.Reported, c.HoursOpen, c.Runs.Length);

    public static Diagnosis Diagnose(FlowError error) => error.Status switch
    {
        429 => new("The accounting API is throttling the flow",
            "The batch sends invoices faster than the API allows and the action does not retry. The Dataverse row is written before the call, so pressing Resubmit would write each invoice twice.",
            "Retry with exponential backoff, and update the row by invoice number instead of always creating one.", "Our team"),
        401 => new("The connection has expired",
            "The flow signs in to SharePoint as one person. That sign in no longer works, so every run stops at the first SharePoint step.",
            "Move the connection reference to a service account, then resubmit.", "Our team with the customer's admin"),
        403 => new("The security role is missing a Dataverse privilege",
            "The account can read the table but may not add rows to it.",
            "Add the Create privilege to the role. The flow itself does not change.", "Customer's admin"),
        400 => new("A SharePoint column was renamed",
            "The flow still writes to the old column name, which the list no longer has.",
            "Map the action to the new column.", "Our team"),
        404 => new("The flow gives the agent no reply when the order is not found",
            "The only reply step waits for the lookup to succeed. A mistyped number leaves the agent with nothing to say.",
            "Add a reply that runs when the lookup fails and tells the customer what a valid number looks like.", "Our team"),
        _ => new("Unrecognised failure", error.Message, "Escalate with the run history.", "Our team"),
    };

    public static ReplayView Replay(SupportCase c, bool fix)
    {
        var (definition, environment) = fix ? c.Fixed() : (c.Definition, c.Environment);
        var runs = c.Runs.Select(r => Runner.Run(definition, environment, r)).ToList();
        return new(fix, runs.Count(r => r.Succeeded), runs.Count(r => !r.Succeeded), runs.Sum(r => r.Duplicates), runs);
    }

    public static CaseView Open(SupportCase c)
    {
        var error = Replay(c, false).Runs.First(r => r.Error is not null).Error!;
        var (definition, environment) = c.Fixed();
        return new(Row(c), c.Environment.Name, error, Diagnose(error), Checker.Check(c.Definition, c.Environment),
            Diff(c.Definition, definition), c.EnvironmentChanges, c.Runs);
    }

    public static Release Promote(SupportCase c, bool fix)
    {
        var (definition, environment) = fix ? c.Fixed() : (c.Definition, c.Environment);
        var replay = Replay(c, fix);
        var blockers = Checker.Check(definition, environment).Where(f => f.Level == "Error")
            .Select(f => $"{f.Action}: {f.Text}").ToList();
        if (replay.Failed > 0) blockers.Add($"{replay.Failed} of {replay.Runs.Count} replayed runs still fail.");
        if (replay.Duplicates > 0) blockers.Add($"The replay wrote {replay.Duplicates} duplicate rows.");
        if (blockers.Count > 0) return new(false, blockers, [], "");

        var diagnosis = Diagnose(Replay(c, false).Runs.First(r => r.Error is not null).Error!);
        var note = new List<string>
        {
            $"Environment: {c.Environment.Name}",
            $"Flow: {c.Flow}",
            $"Change: {diagnosis.Fix}",
            $"Verified in Test: {replay.Succeeded} of {replay.Runs.Count} failed runs replayed, no duplicate rows.",
        };
        note.AddRange(c.EnvironmentChanges.Select(x => $"Manual step after import: {x}"));
        var update = $"Hello, we found the cause of the problem with {c.Flow.ToLowerInvariant()}: {Lower(diagnosis.Cause)}. "
            + $"The fix is tested and in Production, and we will now resubmit the {replay.Runs.Count} affected run{(replay.Runs.Count == 1 ? "" : "s")}. "
            + "Please tell us if you still see it.";
        return new(true, [], note, update);
    }

    private static string Lower(string s) => char.ToLowerInvariant(s[0]) + s[1..];

    private static readonly JsonSerializerOptions Pretty = new()
    {
        WriteIndented = true,
        Encoder = System.Text.Encodings.Web.JavaScriptEncoder.UnsafeRelaxedJsonEscaping,
    };

    /// <summary>Line diff by longest common subsequence, keeping two lines of context.</summary>
    public static List<DiffLine> Diff(JsonNode before, JsonNode after)
    {
        var a = before.ToJsonString(Pretty).Split('\n');
        var b = after.ToJsonString(Pretty).Split('\n');
        var common = new int[a.Length + 1, b.Length + 1];
        for (var i = a.Length - 1; i >= 0; i--)
            for (var j = b.Length - 1; j >= 0; j--)
                common[i, j] = a[i] == b[j] ? common[i + 1, j + 1] + 1 : Math.Max(common[i + 1, j], common[i, j + 1]);

        var all = new List<DiffLine>();
        for (int i = 0, j = 0; i < a.Length || j < b.Length;)
        {
            if (i < a.Length && j < b.Length && a[i] == b[j]) { all.Add(new(" ", a[i])); i++; j++; }
            else if (j >= b.Length || (i < a.Length && common[i + 1, j] >= common[i, j + 1])) all.Add(new("-", a[i++]));
            else all.Add(new("+", b[j++]));
        }
        return all.Where((_, i) => all.Skip(Math.Max(0, i - 2)).Take(Math.Min(i, 2) + 3).Any(l => l.Mark != " ")).ToList();
    }
}
