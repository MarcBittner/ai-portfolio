using System.Text.RegularExpressions;

namespace ReplyDesk;

public sealed record SentenceCheck(string Text, string? Source, bool Ok, string Reason);
public sealed record Verdict(bool Ok, SentenceCheck[] Sentences);

public static partial class Checks
{
    private static readonly string[] Courtesies = ["thanks for writing", "hello", "hi", "best regards", "kind regards", "thank you"];
    private static readonly string[] Promises = ["refund", "free", "guarantee", "guaranteed", "discount", "credit", "compensate", "waive", "always", "unlimited"];
    private static readonly string[] NumberWords = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve"];
    private static readonly string[] Tens = ["twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"];
    private static readonly HashSet<string> Units = ["minute", "hour", "day", "week", "month", "year", "cent", "dollar", "reminder"];
    private static readonly HashSet<string> Stop = ["the", "a", "an", "of", "to", "in", "on", "at", "is", "are", "be", "you", "your", "we", "our", "it", "and", "or", "for", "from", "as", "with", "will", "can", "this", "that", "i"];

    [GeneratedRegex(@"(?<=[.!?])\s+|\n+")] private static partial Regex Split();
    [GeneratedRegex(@"[a-z0-9]+(?:[.,][0-9]+)*(?:'[a-z]+)?")] private static partial Regex Word();
    [GeneratedRegex(@"\b(not|no|never|cannot|without|nobody|none)\b|n't\b")] private static partial Regex Negation();

    public static DraftSentence[] Sentences(string text) =>
        Split().Split(text.Trim()).Where(s => s.Length > 0).Select(s => new DraftSentence(s.Trim(), null)).ToArray();

    private static string[] Words(string s) => Word().Matches(s.ToLowerInvariant().Replace('’', '\'')).Select(m =>
    {
        var w = m.Value.Replace(",", "");
        var n = Array.IndexOf(NumberWords, w);
        if (n >= 0) return n.ToString();
        var t = Array.IndexOf(Tens, w);
        if (t >= 0) return ((t + 2) * 10).ToString();
        return w.Length > 3 && w.EndsWith('s') && !w.EndsWith("ss") ? w[..^1] : w;
    }).ToArray();

    private static bool IsNumber(string w) => char.IsDigit(w[0]);

    private static double Overlap(string[] sentence, string[] source)
    {
        var content = sentence.Where(w => !Stop.Contains(w)).Distinct().ToArray();
        return content.Length == 0 ? 0 : content.Count(source.Contains) / (double)content.Length;
    }

    public static SentenceCheck Check(DraftSentence s, IReadOnlyList<Passage> passages)
    {
        var words = Words(s.Text);
        if (Courtesies.Contains(s.Text.Trim().TrimEnd('.', '!', ',').ToLowerInvariant()))
            return new(s.Text, null, true, "Greeting, states no fact.");
        var best = s.Source is null
            ? passages.OrderByDescending(p => Overlap(words, Words(p.Text))).FirstOrDefault()
            : passages.FirstOrDefault(p => p.Id == s.Source);
        if (best is null) return new(s.Text, s.Source, false, "It cites a help page that does not exist.");
        var page = Words(best.Text);
        var badNumber = words.FirstOrDefault(w => IsNumber(w) && !page.Contains(w));
        if (badNumber is not null) return new(s.Text, best.Id, false, $"The number {badNumber} is not on the help page.");
        for (var i = 0; i + 1 < words.Length; i++)
            if (IsNumber(words[i]) && Units.Contains(words[i + 1]) && !Enumerable.Range(0, page.Length - 1).Any(j => page[j] == words[i] && page[j + 1] == words[i + 1]))
                return new(s.Text, best.Id, false, $"The help page does not say {words[i]} {words[i + 1]}s.");
        var badPromise = words.FirstOrDefault(w => Promises.Any(p => w == p || w == p + "d" || w == p + "ed") && !page.Contains(w));
        if (badPromise is not null) return new(s.Text, best.Id, false, $"It promises something (“{badPromise}”) that the help page does not.");
        if (Overlap(words, page) < 0.6) return new(s.Text, best.Id, false, "The help pages do not say this.");
        var closest = Split().Split(best.Text).OrderByDescending(x => Overlap(words, Words(x))).First();
        if (Negation().IsMatch(s.Text.ToLowerInvariant().Replace('’', '\'')) != Negation().IsMatch(closest.ToLowerInvariant()))
            return new(s.Text, best.Id, false, "It turns the help page around: one says no, the other yes.");
        return new(s.Text, best.Id, true, $"Found in “{best.Title}”.");
    }

    public static Verdict Run(IEnumerable<DraftSentence> draft)
    {
        var all = draft.Select(s => Check(s, Data.Passages)).ToArray();
        return new(all.Length > 0 && all.All(c => c.Ok) && all.Any(c => c.Source is not null), all);
    }
}
