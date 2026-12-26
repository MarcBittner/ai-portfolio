namespace SafeRepro;

public static class Diff
{
    /// <summary>Lines with "+ ", "- " or two spaces in front, by the longest common part.</summary>
    public static IReadOnlyList<string> Lines(string before, string after)
    {
        string[] a = before.Split('\n'), b = after.Split('\n');
        var n = new int[a.Length + 1, b.Length + 1];
        for (var i = a.Length - 1; i >= 0; i--)
        {
            for (var j = b.Length - 1; j >= 0; j--)
            {
                n[i, j] = a[i] == b[j] ? n[i + 1, j + 1] + 1 : Math.Max(n[i + 1, j], n[i, j + 1]);
            }
        }
        var lines = new List<string>();
        for (int i = 0, j = 0; i < a.Length || j < b.Length;)
        {
            if (i < a.Length && j < b.Length && a[i] == b[j])
            {
                lines.Add("  " + a[i++]);
                j++;
            }
            else if (i < a.Length && (j == b.Length || n[i + 1, j] >= n[i, j + 1]))
            {
                lines.Add("- " + a[i++]);
            }
            else
            {
                lines.Add("+ " + b[j++]);
            }
        }
        return lines;
    }
}
