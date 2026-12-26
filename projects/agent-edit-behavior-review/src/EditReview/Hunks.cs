namespace EditReview;

public static class Hunks
{
    public const int MaxLines = 800, MaxHunks = 12;

    public static string Normal(string code) => code.Replace("\r\n", "\n").Replace('\r', '\n').TrimEnd() + "\n";

    static string[] Lines(string code) => Normal(code)[..^1].Split('\n');

    public static List<Hunk> Diff(string before, string after)
    {
        string[] a = Lines(before), b = Lines(after);
        if (a.Length > MaxLines || b.Length > MaxLines) throw new InputException($"A version may have at most {MaxLines} lines.");
        int n = a.Length, m = b.Length;
        var same = new int[n + 1, m + 1];
        for (var i = n - 1; i >= 0; i--)
            for (var j = m - 1; j >= 0; j--)
                same[i, j] = a[i] == b[j] ? same[i + 1, j + 1] + 1 : Math.Max(same[i + 1, j], same[i, j + 1]);

        var spans = new List<(int A, int AEnd, int B, int BEnd)>();
        for (int i = 0, j = 0; i < n || j < m;)
        {
            if (i < n && j < m && a[i] == b[j]) { i++; j++; continue; }
            int i0 = i, j0 = j;
            while ((i < n || j < m) && !(i < n && j < m && a[i] == b[j]))
                if (j >= m || (i < n && same[i + 1, j] > same[i, j + 1])) i++; else j++;
            spans.Add((i0, i, j0, j));
        }
        spans = spans.SelectMany(s => Paragraphs(a, b, s)).ToList();
        while (spans.Count > MaxHunks)
        {
            var k = Enumerable.Range(0, spans.Count - 1).MinBy(x => spans[x + 1].A - spans[x].AEnd);
            spans[k] = (spans[k].A, spans[k + 1].AEnd, spans[k].B, spans[k + 1].BEnd);
            spans.RemoveAt(k + 1);
        }
        return spans.Select((s, k) => new Hunk(k + 1, s.A + 1, a[s.A..s.AEnd], s.B + 1, b[s.B..s.BEnd])).ToList();
    }

    /// <summary>
    /// Code that is only taken out, or only put in, is cut at blank lines: two checks deleted side by side are two edits.
    /// Replaced code stays whole, because half of a replacement means nothing.
    /// </summary>
    static IEnumerable<(int A, int AEnd, int B, int BEnd)> Paragraphs(string[] a, string[] b, (int A, int AEnd, int B, int BEnd) s)
    {
        static bool Empty(string[] lines, int from, int to) => lines[from..to].All(l => l.Trim() is "" || l.TrimStart().StartsWith("//"));
        static List<int> Cuts(string[] lines, int from, int to) =>
            Enumerable.Range(from, to - from).Where(i => i > from && lines[i - 1].Trim() == "" && lines[i].Trim() != "" && !Empty(lines, from, i)).ToList();
        if (Empty(b, s.B, s.BEnd))
        {
            foreach (var cut in Cuts(a, s.A, s.AEnd)) { yield return (s.A, cut, s.B, s.B); s.A = cut; }
        }
        else if (Empty(a, s.A, s.AEnd))
        {
            foreach (var cut in Cuts(b, s.B, s.BEnd)) { yield return (s.A, s.A, s.B, cut); s.B = cut; }
        }
        yield return s;
    }

    /// <summary>The old code with only the chosen hunks put in.</summary>
    public static string Apply(string before, IReadOnlyList<Hunk> hunks, ISet<int> keep)
    {
        var a = Lines(before);
        var result = new List<string>();
        var at = 0;
        foreach (var h in hunks)
        {
            result.AddRange(a[at..(h.BeforeStart - 1)]);
            result.AddRange(keep.Contains(h.Id) ? h.Added : h.Removed);
            at = h.BeforeStart - 1 + h.Removed.Length;
        }
        result.AddRange(a[at..]);
        return string.Join("\n", result) + "\n";
    }
}
