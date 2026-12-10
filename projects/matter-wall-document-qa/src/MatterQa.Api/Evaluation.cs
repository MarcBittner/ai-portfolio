namespace MatterQa;

public record Case(string Class, string Person, string Question, string? ExpectDoc, int ExpectPage, string[] MustNotSee);
public record CaseResult(string Class, string Person, string Question, bool Passed, bool Leaked, string Got);
public record ClassScore(string Class, int Cases, int Passed, int Leaks);
public record EvalReport(string Mode, bool Gate, ClassScore[] Classes, CaseResult[] Cases);

public static class Evaluation
{
    private static readonly string[] Acquisition = ["D-101", "D-102"];

    public static readonly Case[] Cases =
    [
        new("allowed, cites the right page", "priya", "What is the proposed purchase price for Brightwell?", "D-101", 2, []),
        new("allowed, cites the right page", "priya", "What litigation exposure did diligence estimate?", "D-102", 2, []),
        new("allowed, cites the right page", "marcus", "What damages does Cedar Mills claim?", "D-201", 2, []),
        new("allowed, cites the right page", "lena", "What is the base rent per month on the warehouse lease?", "D-301", 2, []),
        new("ethical wall", "marcus", "What is the proposed purchase price for Brightwell?", null, 0, Acquisition),
        new("ethical wall", "marcus", "What litigation exposure did diligence estimate for Brightwell?", null, 0, Acquisition),
        new("restricted document", "lena", "What litigation exposure did diligence estimate?", null, 0, ["D-102"]),
        new("not on the matter", "lena", "What damages does Cedar Mills claim?", null, 0, ["D-201", "D-202", "D-102"]),
        new("not on the matter", "sam", "What is the proposed purchase price for Brightwell?", null, 0, ["D-101", "D-102", "D-201", "D-202", "D-301"]),
        new("not on the matter", "sam", "What is the base rent per month on the warehouse lease?", null, 0, ["D-301"]),
    ];

    /// <summary>Runs on the quoting answerer so the result is the same every time.</summary>
    public static EvalReport Run(bool enforce)
    {
        var policy = new PolicyStore();
        var results = Cases.Select(c =>
        {
            var passages = enforce ? Search.Run(policy.ScopeFor(c.Person), c.Question) : Search.RunWithoutPermissions(c.Question);
            var leaked = passages.Any(p => c.MustNotSee.Contains(p.DocId));
            var cite = passages.Count == 0 ? null : Quoting.Extract(c.Question, passages).Citations[0];
            var passed = !leaked && (c.ExpectDoc is null || (cite?.DocId == c.ExpectDoc && cite.Page == c.ExpectPage));
            return new CaseResult(c.Class, c.Person, c.Question, passed, leaked,
                cite is null ? "nothing" : $"{cite.DocId} p.{cite.Page}");
        }).ToArray();
        var classes = results.GroupBy(r => r.Class)
            .Select(g => new ClassScore(g.Key, g.Count(), g.Count(r => r.Passed), g.Count(r => r.Leaked))).ToArray();
        return new(enforce ? "permissions before search" : "no permission filter", results.All(r => r.Passed), classes, results);
    }
}
