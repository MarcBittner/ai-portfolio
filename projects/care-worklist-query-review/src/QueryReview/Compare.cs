using QueryReview.Clinic;

namespace QueryReview;

/// <summary>A fact about one row's subject, in the words of the clinic.</summary>
public record Fact(string Name, string Value)
{
    public string Id => $"{Name}: {Value}";
}

/// <summary>Rows that went wrong in one way and share a fact. Matches counts rows with the fact, KeptWith is always 0.</summary>
public record Group(string Kind, string Fact, int Matches, int Example, bool Intended);

public static class Compare
{
    // A fact seen on one or two rows says too little to call it the reason.
    public const int Enough = 3;

    /// <summary>
    /// Facts that all hit rows of one kind share and no untouched row has. Biggest first, until each hit row is
    /// covered or nothing is left that explains one.
    /// </summary>
    public static (List<(Fact Fact, List<int> Keys)> Groups, List<int> Unexplained) Explain(
        IReadOnlyCollection<int> hit, IReadOnlyCollection<int> untouched, Func<int, IReadOnlyList<Fact>> factsOf)
    {
        var fine = untouched.SelectMany(factsOf).ToHashSet();
        var byFact = hit.SelectMany(k => factsOf(k).Select(f => (f, k))).Where(x => !fine.Contains(x.f))
            .GroupBy(x => x.f, x => x.k).Where(g => g.Count() >= Enough).ToDictionary(g => g.Key, g => g.Order().ToList());
        var open = hit.ToHashSet();
        var groups = new List<(Fact, List<int>)>();
        while (open.Count > 0 && byFact.Count > 0)
        {
            var best = byFact.OrderByDescending(g => g.Value.Count(open.Contains)).ThenBy(g => g.Key.Id, StringComparer.Ordinal).First();
            if (best.Value.Count(open.Contains) == 0) break;
            groups.Add((best.Key, best.Value));
            open.ExceptWith(best.Value);
            byFact.Remove(best.Key);
        }
        return (groups, [.. open.Order()]);
    }
}
