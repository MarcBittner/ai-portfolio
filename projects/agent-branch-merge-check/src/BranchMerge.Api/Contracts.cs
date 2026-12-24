namespace BranchMerge;

public record Branch(string Name, string Ticket, string Code, string Tests);

/// <param name="Merged">The merged file after a repair. Null: take the text merge.</param>
/// <param name="Choices">Key of a finding, and the outcome a person chose for it.</param>
public record CheckRequest(string Base, List<Branch> Branches, string? Merged = null,
    Dictionary<string, string>? Choices = null);

public record Problem(string Where, int Line, string Message);

public record TestResult(string Branch, string Name, bool Alone, bool Merged, string? Message);

public record Change(string Branch, string From, string To, int Count, Dictionary<string, string> Example);

public record Finding(string Key, string Kind, int Count, Dictionary<string, string> Example, string Base,
    Dictionary<string, string> Branches, string Merged, string? Expected, string? Choice, int? Line, bool Open, string? Plain);

public record Pair(string A, string B, string Status, int Count);

public record Report(string Verdict, Problem? Problem, string Entry, int Cases, bool Sampled, string MergedText,
    List<TextConflict> Conflicts, List<TestResult> Tests, List<Change> Changes, List<Finding> Findings,
    List<Pair> Pairs, List<string> MergeNow, string PinnedTests)
{
    public static Report Failed(Problem p, string merged = "", List<TextConflict>? conflicts = null) =>
        new("stuck", p, "", 0, false, merged, conflicts ?? [], [], [], [], [], [], "");
}

public class InputException(string where, int line, string message) : Exception(message)
{
    public Problem Problem { get; } = new(where, line, message);
}
