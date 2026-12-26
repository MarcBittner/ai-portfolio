namespace EditReview;

/// <summary>A problem in what the visitor sent. The text is shown as it is.</summary>
public sealed class InputException(string message) : Exception(message);

public sealed class BusyException() : Exception("Three other reviews are running or waiting. Try again in a few seconds.");

public sealed record Change(string? Ticket, string? Before, string? After, string? Tests, string? Method = null);

public sealed record Hunk(int Id, int BeforeStart, string[] Removed, int AfterStart, string[] Added);

/// <summary>Hunks that only compile when taken out together count as one edit.</summary>
public sealed record Edit(int Id, IReadOnlyList<Hunk> Hunks);

public sealed record TypeSpec(
    string Kind, string Cs, string Clr, bool Nullable = false,
    IReadOnlyList<string>? Names = null, IReadOnlyList<FieldSpec>? Fields = null, TypeSpec? Elem = null);

public sealed record FieldSpec(string Name, TypeSpec Type, bool Ctor);

public sealed record Signature(
    string TypeCs, string TypeClr, string Method, bool Static, IReadOnlyList<FieldSpec> Params, TypeSpec Returns);

public sealed record Leaf(string Path, string Kind, bool Nullable, IReadOnlyList<string>? Names)
{
    public string Name => Path[(Path.LastIndexOf('.') + 1)..];
}

public sealed record Pool(IReadOnlyList<string?> Typical, IReadOnlyList<string?> Own, IReadOnlyList<string?> Other);

public sealed record Variant(string Name, string Image, Signature Signature);

public sealed record Decision(string Id, bool Asked);

public sealed record Job(
    IReadOnlyList<Variant> Variants, IReadOnlyList<Leaf> Leaves, IReadOnlyList<Pool> Pools, int Edits, int MaxCases,
    IReadOnlyList<TestImage> Tests, IReadOnlyList<Decision>? Decisions = null, bool Trace = false);

public sealed record TestImage(string Name, string Image);

public sealed record TestResult(string Test, bool Passed, string? Message);

public sealed record Condition(string Path, string Name, string Value, string When, bool Unusual, bool Matters);

public sealed record Outcome(string Text, IReadOnlyList<Part> Parts, string? Throws = null);

public sealed record Part(string Path, string Literal);

/// <summary>Instead is the result without the leading edit: what turning that edit down gives while the other edits stay.</summary>
public sealed record Example(IReadOnlyList<string?> Values, Outcome Before, Outcome After, Outcome Instead);

/// <summary>Lead is the one edit whose removal changes the result. Edits also names those that act on the same input behind it.</summary>
public sealed record Behaviour(
    string Id, int? Lead, IReadOnlyList<int> Edits, string From, string To, IReadOnlyList<Condition> Facts, Example Example,
    IReadOnlyList<Example> Edges, bool Overlap);

public sealed record Tally(int Count, Example? Example);

public sealed record Judgement(int Cases, Tally StillThere, Tally Lost, Tally New, int NotJudged);

public sealed record Stuck(string Variant, string What, string Problem);

public sealed record JobResult(
    int Cases, bool Partial, IReadOnlyList<Behaviour> Behaviours, IReadOnlyDictionary<string, IReadOnlyList<TestResult>> Tests,
    Judgement? Judgement, Stuck? Stuck);

public sealed record EditView(
    int Id, IReadOnlyList<Hunk> Hunks, IReadOnlyList<Behaviour> Behaviours, int? TestsThatNotice, IReadOnlyList<string> PinnedBy);

public sealed record Review(
    int Cases, bool Partial, IReadOnlyList<EditView> Edits, IReadOnlyList<Behaviour> Shared, IReadOnlyList<Behaviour> Overlaps,
    IReadOnlyList<TestResult> AgentTests, string? TestsProblem, Stuck? Stuck)
{
    public IEnumerable<Behaviour> ToDecide => Edits.SelectMany(e => e.Behaviours).Concat(Shared);
}
