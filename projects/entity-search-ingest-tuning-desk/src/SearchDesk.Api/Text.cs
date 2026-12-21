using System.Text;

namespace SearchDesk;

public static class Text
{
    static readonly Dictionary<char, char> Fold = Build(
        ("aàáâãäåā", 'a'), ("eèéêëē", 'e'), ("iìíîïī", 'i'), ("oòóôõöōø", 'o'),
        ("uùúûüū", 'u'), ("yýÿ", 'y'), ("cçč", 'c'), ("nñń", 'n'), ("sšś", 's'),
        ("zžźż", 'z'), ("rř", 'r'), ("lł", 'l'));

    static Dictionary<char, char> Build(params (string chars, char to)[] groups)
    {
        var d = new Dictionary<char, char>();
        foreach (var (chars, to) in groups)
            foreach (var c in chars) d[c] = to;
        return d;
    }

    public static string Norm(string s)
    {
        var sb = new StringBuilder(s.Length);
        var gap = false;
        foreach (var raw in s.ToLowerInvariant())
        {
            if (raw == 'ß') { Put(sb, 's', ref gap); Put(sb, 's', ref gap); continue; }
            var c = Fold.TryGetValue(raw, out var f) ? f : raw;
            if (char.IsLetterOrDigit(c)) Put(sb, c, ref gap);
            else gap = true;
        }
        return sb.ToString();
    }

    static void Put(StringBuilder sb, char c, ref bool gap)
    {
        if (gap && sb.Length > 0) sb.Append(' ');
        sb.Append(c);
        gap = false;
    }
}
