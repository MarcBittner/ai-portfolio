using System.Text.RegularExpressions;

namespace MatterQa;

public record Passage(string DocId, string MatterId, string Title, int Page, string Text, double Score);

public static partial class Search
{
    [GeneratedRegex("[a-z0-9]+")]
    private static partial Regex Word();

    private static readonly HashSet<string> Stop = new(
        ("a an and are at be by can did do does for from has have how i in is it its much many me of on or our " +
         "that the their there this to was we what when where which who will with you your about tell any under " +
         "give please summarize").Split(' '));

    public static HashSet<string> Terms(string text) =>
        Word().Matches(text.ToLowerInvariant().Replace("'s", ""))
            .Select(m => m.Value.Length > 3 && m.Value.EndsWith('s') ? m.Value[..^1] : m.Value)
            .Where(w => !Stop.Contains(w)).ToHashSet();

    private static readonly (string DocId, string MatterId, string Title, int Page, string Text, HashSet<string> Terms)[] Pages =
        Corpus.Documents.SelectMany(d => d.Pages.Select((p, i) =>
            (d.Id, d.MatterId, d.Title, i + 1, p, Terms(d.Title + " " + Corpus.Matters.First(m => m.Id == d.MatterId).Name + " " + p)))).ToArray();

    public static List<Passage> Run(Scope scope, string question, int top = 3)
    {
        var allowed = scope.Documents.Select(d => d.Id).ToHashSet();
        return Rank(question, allowed.Contains, top);
    }

    /// <summary>The mistake this design avoids, kept so the evaluation can show it leaking.</summary>
    public static List<Passage> RunWithoutPermissions(string question, int top = 3) => Rank(question, _ => true, top);

    // Document frequencies come from the permitted pages only: ranking must not move because of a page the person cannot see.
    private static List<Passage> Rank(string question, Func<string, bool> allowed, int top)
    {
        var q = Terms(question);
        var visible = Pages.Where(p => allowed(p.DocId)).ToArray();
        if (q.Count == 0 || visible.Length == 0) return [];
        double Weight(string t) => Math.Log(1 + (double)visible.Length / (1 + visible.Count(p => p.Terms.Contains(t))));
        var total = q.Sum(Weight);
        return visible
            .Select(p => new Passage(p.DocId, p.MatterId, p.Title, p.Page, p.Text,
                Math.Round(q.Where(p.Terms.Contains).Sum(Weight) / total, 3)))
            .Where(p => p.Score >= 0.34)
            .OrderByDescending(p => p.Score).ThenBy(p => p.DocId, StringComparer.Ordinal).ThenBy(p => p.Page)
            .Take(top).ToList();
    }
}
