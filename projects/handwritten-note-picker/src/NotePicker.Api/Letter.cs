using System.Text.RegularExpressions;

namespace NotePicker.Api;

public record Problem(string Rule, string Detail);

public static partial class Letter
{
    /// <summary>What fits on one handwritten card.</summary>
    public const int MaxChars = 420;

    public static string Template(Account a) => Compose(a, $"I was thinking about {a.Company} this week.");

    public static string Compose(Account a, string opening)
    {
        var body = a.Play switch
        {
            "quote_stalled" => "The quote we put together is still open, and I would be glad to walk through any part of it with you.",
            "renewal_due" => "Your renewal is coming up, and I would like to hear what worked and what we should change first.",
            "lapsed" => "It has been a while. I would love to hear what you are working on now and whether we can help again.",
            _ => "I know things get busy. If the timing is better now, I would be happy to pick up where we left off.",
        };
        return $"Dear {a.FirstName},\n\n{opening} {body}\n\nCould we find twenty minutes?\n\nWarmly,\n{a.Rep}";
    }

    public static IReadOnlyList<Problem> Check(Account a, string text)
    {
        var problems = new List<Problem>();
        var t = text.Trim();
        if (t.Length > MaxChars) problems.Add(new("Fits the card", $"{t.Length} characters; the card holds {MaxChars}."));
        if (!t.Contains(a.FirstName, StringComparison.OrdinalIgnoreCase)) problems.Add(new("Right person", $"Does not address {a.FirstName}."));
        if (!t.Contains(a.Rep.Split(' ')[0], StringComparison.OrdinalIgnoreCase)) problems.Add(new("Signed by the rep", $"{a.Rep} has not signed it."));
        foreach (Match m in Offer().Matches(t)) problems.Add(new("No offers we did not approve", $"\"{m.Value.Trim()}\""));
        foreach (Match m in Surveillance().Matches(t)) problems.Add(new("Never reveal tracking", $"\"{m.Value.Trim()}\""));
        foreach (Match m in Number().Matches(t))
            if (!a.Fact.Contains(m.Value, StringComparison.Ordinal))
                problems.Add(new("No numbers that are not on file", $"\"{m.Value}\""));
        foreach (Match m in Records().Matches(t)) problems.Add(new("Reads like a note, not our records", $"\"{m.Value.Trim()}\""));
        if (Placeholder().IsMatch(t)) problems.Add(new("No blanks left", "A placeholder is still in the text."));
        return problems.Distinct().ToList();
    }

    [GeneratedRegex(@"\b(discount\w*|free|guarantee\w*|promise\w*|waive\w*|refund\w*|half price|best price)\b|\d+\s?%\s*off", RegexOptions.IgnoreCase)]
    private static partial Regex Offer();

    [GeneratedRegex(@"\b(i|we)\s+(saw|noticed|see|can see|tracked)\b[^.!?\n]*\b(open\w*|view\w*|click\w*|visit\w*|looked)\b[^.!?\n]*", RegexOptions.IgnoreCase)]
    private static partial Regex Surveillance();

    [GeneratedRegex(@"\b(i\s+(see|hear|heard|asked|understand)\b|(our|my)\s+(notes|records)\b)[^.!?\n]*", RegexOptions.IgnoreCase)]
    private static partial Regex Records();

    [GeneratedRegex(@"\$?\d[\d,.]*\d%?|\$?\d%?")]
    private static partial Regex Number();

    [GeneratedRegex(@"\[[^\]\n]*\]|\{[^}\n]*\}")]
    private static partial Regex Placeholder();
}
