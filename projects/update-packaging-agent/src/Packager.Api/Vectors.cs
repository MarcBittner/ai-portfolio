using System.Text.RegularExpressions;

namespace Packager;

/// <summary>Hashed word and character-trigram vectors, computed in process. Not a learned embedding model.</summary>
public static partial class Vectors
{
    private const int Size = 512;

    [GeneratedRegex("[a-z0-9]+")]
    private static partial Regex Word();

    public static float[] Embed(string text)
    {
        var v = new float[Size];
        foreach (Match m in Word().Matches(text.ToLowerInvariant()))
        {
            Add(v, m.Value, 1f);
            var padded = $"^{m.Value}$";
            for (var i = 0; i + 3 <= padded.Length; i++) Add(v, "#" + padded.Substring(i, 3), 0.3f);
        }
        var norm = MathF.Sqrt(v.Sum(x => x * x));
        if (norm > 0) for (var i = 0; i < Size; i++) v[i] /= norm;
        return v;
    }

    private static void Add(float[] v, string token, float weight)
    {
        var h = 2166136261u;
        foreach (var c in token) h = (h ^ c) * 16777619u;
        v[h % Size] += weight;
    }

    public static double Cosine(float[] a, float[] b)
    {
        double s = 0;
        for (var i = 0; i < a.Length; i++) s += a[i] * b[i];
        return s;
    }
}
