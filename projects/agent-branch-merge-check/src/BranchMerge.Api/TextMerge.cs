namespace BranchMerge;

public record TextConflict(int BaseLine, string Ours, string Theirs);

public record MergeResult(string Text, List<TextConflict> Conflicts);

/// <summary>Three-way merge by line, with git's rule: changes that overlap or touch are a conflict.</summary>
public static class TextMerge
{
    record Hunk(int Start, int End, string[] Lines);

    public static string[] Lines(string text) => text.Replace("\r\n", "\n").TrimEnd('\n').Split('\n');

    public static MergeResult Merge(string baseText, string ours, string theirs)
    {
        string[] b = Lines(baseText);
        List<Hunk> x = Diff(b, Lines(ours)), y = Diff(b, Lines(theirs));
        var output = new List<string>();
        var conflicts = new List<TextConflict>();
        int at = 0, i = 0, j = 0;
        while (i < x.Count || j < y.Count)
        {
            Hunk first = j == y.Count || (i < x.Count && x[i].Start <= y[j].Start) ? x[i] : y[j];
            int start = first.Start, end = first.End, i0 = i, j0 = j;
            for (bool grown = true; grown;)
            {
                grown = false;
                while (i < x.Count && x[i].Start <= end) { end = Math.Max(end, x[i++].End); grown = true; }
                while (j < y.Count && y[j].Start <= end) { end = Math.Max(end, y[j++].End); grown = true; }
            }
            output.AddRange(b[at..start]);
            string[] mine = Apply(b, x[i0..i], start, end), other = Apply(b, y[j0..j], start, end);
            if (j == j0 || mine.SequenceEqual(other)) output.AddRange(mine);
            else if (i == i0) output.AddRange(other);
            else
            {
                conflicts.Add(new(start + 1, string.Join('\n', mine), string.Join('\n', other)));
                output.AddRange(mine);
            }
            at = end;
        }
        output.AddRange(b[at..]);
        return new(string.Join('\n', output) + "\n", conflicts);
    }

    static string[] Apply(string[] b, List<Hunk> hunks, int start, int end)
    {
        var lines = new List<string>();
        foreach (Hunk h in hunks)
        {
            lines.AddRange(b[start..h.Start]);
            lines.AddRange(h.Lines);
            start = h.End;
        }
        lines.AddRange(b[start..end]);
        return lines.ToArray();
    }

    static List<Hunk> Diff(string[] a, string[] b)
    {
        var common = new int[a.Length + 1, b.Length + 1];
        for (int i = a.Length - 1; i >= 0; i--)
            for (int j = b.Length - 1; j >= 0; j--)
                common[i, j] = a[i] == b[j] ? common[i + 1, j + 1] + 1 : Math.Max(common[i + 1, j], common[i, j + 1]);
        var hunks = new List<Hunk>();
        int x = 0, y = 0;
        while (x < a.Length || y < b.Length)
        {
            if (x < a.Length && y < b.Length && a[x] == b[y]) { x++; y++; continue; }
            int x0 = x, y0 = y;
            while ((x < a.Length || y < b.Length) && !(x < a.Length && y < b.Length && a[x] == b[y]))
            {
                if (y == b.Length || (x < a.Length && common[x + 1, y] >= common[x, y + 1])) x++;
                else y++;
            }
            hunks.Add(new(x0, x, b[y0..y]));
        }
        return hunks;
    }
}
