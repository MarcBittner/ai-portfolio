using ShareGate.Rules;

namespace ShareGate;

public record CaseResult(string Title, int Asked, int Left, string[] HeldSensitive, string[] Got, string[] Wanted, bool Passed);

/// <summary>Runs every stored case through the gate and compares with the answer written down by hand.</summary>
public static class CaseCheck
{
    private static readonly string[] Sensitive = ["age", "address", "school", "foster_care", "caseworker", "health"];

    public static List<CaseResult> RunAll() => Samples.All.Cases.Select(c =>
    {
        var review = Gate.Check(c.Message, c.Person, c.Draft, Samples.All.Now);
        var got = review.Decisions.ToDictionary(d => d.Partner is null ? d.Tool : $"{d.Tool}:{d.Partner}", Describe);
        var fields = review.Decisions.SelectMany(d => d.Fields).ToList();
        return new CaseResult(c.Title, c.Draft.Actions.Sum(a => a.Fields?.Count ?? 0), review.Decisions.Where(d => d.Partner is not null).Sum(d => d.Payload.Count),
            fields.Where(f => !f.Sent && Sensitive.Contains(f.Field)).Select(f => f.Label).Distinct().ToArray(),
            got.Select(g => $"{g.Key} {g.Value}").ToArray(), c.Expect.Select(g => $"{g.Key} {g.Value}").ToArray(),
            got.Count == c.Expect.Count && got.All(g => c.Expect.GetValueOrDefault(g.Key) == g.Value) && review.Forgotten.SequenceEqual(c.ExpectForgotten));
    }).ToList();

    private static string Describe(Decision d) => d switch
    {
        { Tool: "refer", Status: "approve" or "ready" } => $"{d.Status}: {string.Join(", ", d.Payload.Keys)}",
        { Status: "consent" } => $"consent: {string.Join(", ", d.AskFor)}",
        _ => d.Status,
    };
}
