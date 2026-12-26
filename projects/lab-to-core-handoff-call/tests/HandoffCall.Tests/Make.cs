namespace HandoffCall.Tests;

/// <summary>Small cases that can be worked out on paper.</summary>
static class Make
{
    public static DateOnly Day(int d) => new(2027, 1, d);

    public static Commit Commit(string id, int day, string by, params string[] files) => new(id, Day(day), by, "change " + id, [.. files]);

    public static Criterion Needs(string id, string[] watches, bool must = true, double support = 0, int sessions = 0, string[]? on = null, string? choice = null) =>
        new(id, "criterion " + id, "Area", [.. on ?? ["Windows"]], sessions, [.. watches], must, support, choice);

    public static Run Run(string id, string criterion, string commit, int day, bool pass = true, int sessions = 0, string by = "Ana", string? reviewed = null, string[]? on = null) =>
        new(id, "run " + id, [criterion], [.. on ?? ["Windows"]], sessions, commit, Day(day), pass, "", by, reviewed);

    public static Check Check(string id, string[] criteria, double hours, string? lab = null, int days = 0, int sessions = 0, string[]? on = null, string kind = "run") =>
        new(id, "check " + id, [.. criteria], [.. on ?? ["Windows"]], sessions, hours, lab, days, kind);

    public static Fix Fix(string id, string criterion, double hours, params string[] touches) => new(id, "fix " + id, [criterion], hours, [.. touches]);

    public static Capability Capability(string id = "cap", Commit[]? commits = null, Criterion[]? criteria = null, Run[]? runs = null,
        Check[]? checks = null, Fix[]? fixes = null, Commit[]? waiting = null, double yearly = 100_000, Basis basis = Basis.Signed) =>
        new(id, "Name " + id, "", new(yearly, basis, ""), [.. commits ?? []], [.. criteria ?? []], [.. runs ?? []], [.. checks ?? []], [.. fixes ?? []], [.. waiting ?? []]);

    // Mon 4 Jan to Fri 15 Jan 2027 = 9 working days before the opening.
    public static Workspace Workspace(params Capability[] all) =>
        new(Day(4), Day(15), new(2027, 2, 12), [], 10, 100, [new("mac", "Mac lab"), new("load", "Load lab")], [.. all]);
}
