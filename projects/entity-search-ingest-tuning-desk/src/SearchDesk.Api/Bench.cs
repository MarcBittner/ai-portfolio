using System.Diagnostics;

namespace SearchDesk;

public sealed record BenchRow(string Query, double ScanP50, double ScanP95, double IndexP50, double IndexP95,
    int ScanExamined, int IndexExamined, double Speedup, bool SameMatches);

public static class Bench
{
    public static readonly string[] Queries =
    {
        "mohammed al rashid", "garcia hernandez", "sergei petrov", "okafor", "lindqvist",
        "nikolaevich ivanov", "jose", "al", "zzzz unknown",
    };

    public static List<BenchRow> Run(Engine e, int reps = 15)
    {
        var rows = new List<BenchRow>();
        foreach (var q in Queries)
        {
            e.Search(q, "scan"); e.Search(q, "index");
            var scan = Time(e, q, "scan", reps, out var sr);
            var idx = Time(e, q, "index", reps, out var ir);
            rows.Add(new BenchRow(q, P(scan, .5), P(scan, .95), P(idx, .5), P(idx, .95),
                sr.Examined, ir.Examined, Math.Round(P(scan, .5) / Math.Max(P(idx, .5), 0.001), 1), sr.Matches == ir.Matches));
        }
        return rows;
    }

    static List<double> Time(Engine e, string q, string mode, int reps, out SearchResult last)
    {
        var t = new List<double>();
        last = e.Search(q, mode);
        for (var i = 0; i < reps; i++)
        {
            var sw = Stopwatch.StartNew();
            last = e.Search(q, mode);
            t.Add(sw.Elapsed.TotalMilliseconds);
        }
        t.Sort();
        return t;
    }

    static double P(List<double> sorted, double p) =>
        Math.Round(sorted[Math.Min(sorted.Count - 1, (int)Math.Ceiling(p * sorted.Count) - 1)], 3);
}
