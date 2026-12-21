namespace SearchDesk;

public sealed class TrigramIndex
{
    readonly Dictionary<string, List<int>> _postings = new();

    public int Terms => _postings.Count;
    public long Postings => _postings.Values.Sum(l => (long)l.Count);

    public void Add(int doc, string norm)
    {
        for (var i = 0; i + 3 <= norm.Length; i++)
        {
            var g = norm.Substring(i, 3);
            if (!_postings.TryGetValue(g, out var list)) _postings[g] = list = new List<int>();
            if (list.Count == 0 || list[^1] != doc) list.Add(doc);
        }
    }

    public List<int> Candidates(string q, out int lists)
    {
        var grams = new HashSet<string>();
        for (var i = 0; i + 3 <= q.Length; i++) grams.Add(q.Substring(i, 3));
        var found = new List<List<int>>();
        lists = grams.Count;
        foreach (var g in grams)
        {
            if (!_postings.TryGetValue(g, out var l)) return new List<int>();
            found.Add(l);
        }
        found.Sort((a, b) => a.Count.CompareTo(b.Count));
        var result = new List<int>(found[0]);
        for (var k = 1; k < found.Count && result.Count > 0; k++)
        {
            var other = found[k];
            result = result.FindAll(d => other.BinarySearch(d) >= 0);
        }
        return result;
    }

    public IEnumerable<(string Gram, int Count)> Hottest(int n) =>
        _postings.OrderByDescending(p => p.Value.Count).Take(n).Select(p => (p.Key, p.Value.Count));
}
