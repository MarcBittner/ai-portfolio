using System.Security.Cryptography;
using System.Text.Json;
using System.Text.Json.Serialization;
using Microsoft.Data.Sqlite;

namespace Gate.Api;

public record Part(
    string Id, string Site, bool Leak,
    [property: JsonPropertyName("chamber_temp")] double ChamberTemp,
    double[] Trace);

public record Model(
    string Key, string Name, string[] Features, double[] Mean, double[] Scale,
    double[] Weights, double Bias, bool Repeatable, double[] Python);

public record ModelFile(
    int Seed,
    [property: JsonPropertyName("data_sha256")] string DataSha256,
    [property: JsonPropertyName("rule_limit")] double RuleLimit,
    Model[] Models);

public record Site(string Name, int Schema, string[] Columns);

public record Check(string Key, string Title, bool Pass, string Detail);

public record SiteRow(string Site, int Schema, int Leaks, int MissedNow, int Missed, int Good, double FalseNowPct, double FalsePct);

public record Report(string Model, string Name, double Cut, double Limit, bool Pass, Check[] Checks, SiteRow[] Sites, string[] Disagreements);

public sealed class Release
{
    public const string SiteSql = """
        SELECT site,
               SUM(leak)                                AS leaks,
               SUM(leak = 1 AND rule_flag = 0)          AS missed_now,
               SUM(leak = 1 AND model_flag = 0)         AS missed,
               SUM(leak = 0)                            AS good,
               100.0 * SUM(leak = 0 AND rule_flag = 1)  / SUM(leak = 0) AS false_now_pct,
               100.0 * SUM(leak = 0 AND model_flag = 1) / SUM(leak = 0) AS false_pct
        FROM result GROUP BY site ORDER BY site
        """;

    public const double Tolerance = 1e-9;

    public static readonly Site[] Sites =
    [
        new("Plant Coast", 2, ["trace", "chamber_temp"]),
        new("Plant North", 2, ["trace", "chamber_temp"]),
        new("Plant Old Line", 1, ["trace"]),
    ];

    public Part[] Parts { get; }
    public ModelFile File { get; }
    public bool DataMatches { get; }

    public Release(string dir)
    {
        var data = System.IO.File.ReadAllBytes(Path.Combine(dir, "holdout.json"));
        var web = new JsonSerializerOptions(JsonSerializerDefaults.Web);
        Parts = JsonSerializer.Deserialize<Part[]>(data, web)!;
        File = JsonSerializer.Deserialize<ModelFile>(System.IO.File.ReadAllText(Path.Combine(dir, "models.json")), web)!;
        DataMatches = Convert.ToHexString(SHA256.HashData(data)).Equals(File.DataSha256, StringComparison.OrdinalIgnoreCase);
    }

    static double Time(int i) => (i + 1) * 0.5;

    static double Slope(double[] y, int from, int count)
    {
        double mx = 0, my = 0, top = 0, bottom = 0;
        for (var i = from; i < from + count; i++) { mx += Time(i); my += y[i]; }
        mx /= count;
        my /= count;
        for (var i = from; i < from + count; i++)
        {
            top += (Time(i) - mx) * (y[i] - my);
            bottom += (Time(i) - mx) * (Time(i) - mx);
        }
        return top / bottom;
    }

    public static double Feature(Part p, string name) => name switch
    {
        "early_slope" => Slope(p.Trace, 0, 10),
        "late_slope" => Slope(p.Trace, p.Trace.Length - 14, 14),
        "total_slope" => p.Trace[^1] / Time(p.Trace.Length - 1),
        "chamber_temp" => p.ChamberTemp,
        _ => throw new ArgumentException($"unknown feature {name}"),
    };

    public static double Score(Model m, Part p)
    {
        var z = m.Bias;
        for (var i = 0; i < m.Features.Length; i++)
            z += m.Weights[i] * (Feature(p, m.Features[i]) - m.Mean[i]) / m.Scale[i];
        return 1 / (1 + Math.Exp(-z));
    }

    public bool RuleFlags(Part p) => Feature(p, "total_slope") > File.RuleLimit;

    public Model? Find(string? key) => File.Models.FirstOrDefault(m => m.Key == key);

    public Report Run(Model m, double cut, double limit)
    {
        var scores = Parts.Select(p => Score(m, p)).ToArray();
        var flags = scores.Select(s => s > cut).ToArray();
        var rows = PerSite(flags);

        var gap = scores.Zip(m.Python, (a, b) => Math.Abs(a - b)).Max();
        var off = scores.Zip(m.Python).Count(x => Math.Abs(x.First - x.Second) > Tolerance);
        var worse = rows.Where(r => r.Missed > r.MissedNow).Select(r => r.Site).ToArray();
        var noisy = rows.Where(r => r.FalsePct > limit).Select(r => r.Site).ToArray();
        var lacking = Sites.Where(s => m.Features.Contains("chamber_temp") && !s.Columns.Contains("chamber_temp"))
            .Select(s => $"{s.Name} (schema v{s.Schema}) has no chamber_temp column").ToArray();

        Check[] checks =
        [
            new("parity", "C# gives the same score as Python", off == 0,
                off == 0 ? $"All {scores.Length} parts agree to within 1e-9."
                         : $"{off} of {scores.Length} parts differ, by up to {gap:0.000}. The export lost something on the way to C#."),
            new("misses", "No site misses more leaks than it does today", worse.Length == 0,
                worse.Length == 0 ? "Every site catches at least as many leaking parts as the shipped rule."
                                  : $"Worse than today at: {string.Join(", ", worse)}."),
            new("alarms", $"Good parts rejected stays at or under {limit:0.#}% at every site", noisy.Length == 0,
                noisy.Length == 0 ? "Every site is within the limit." : $"Over the limit at: {string.Join(", ", noisy)}."),
            new("schema", "Runs on every installed database version", lacking.Length == 0,
                lacking.Length == 0 ? "Every column the model reads exists at every site." : string.Join("; ", lacking) + "."),
            new("repeat", "Training can be repeated", m.Repeatable && DataMatches,
                m.Repeatable && DataMatches ? $"Seed {File.Seed}, data {File.DataSha256[..12]}: a second training run gave the same numbers."
                                            : "A second training run or the data fingerprint does not match."),
        ];

        var differ = Parts.Select((p, i) => (p, i))
            .Where(x => RuleFlags(x.p) != flags[x.i])
            .GroupBy(x => (x.p.Site, x.p.Leak))
            .SelectMany(g => g.Take(4)).Select(x => x.p.Id).ToArray();

        return new(m.Key, m.Name, cut, limit, checks.All(c => c.Pass), checks, rows, differ);
    }

    SiteRow[] PerSite(bool[] flags)
    {
        using var db = new SqliteConnection("Data Source=:memory:");
        db.Open();
        using (var create = db.CreateCommand())
        {
            create.CommandText = "CREATE TABLE result(site TEXT, leak INTEGER, rule_flag INTEGER, model_flag INTEGER)";
            create.ExecuteNonQuery();
        }
        using (var tx = db.BeginTransaction())
        {
            using var insert = db.CreateCommand();
            insert.Transaction = tx;
            insert.CommandText = "INSERT INTO result VALUES($s,$l,$r,$m)";
            var s = insert.Parameters.Add("$s", SqliteType.Text);
            var l = insert.Parameters.Add("$l", SqliteType.Integer);
            var r = insert.Parameters.Add("$r", SqliteType.Integer);
            var m = insert.Parameters.Add("$m", SqliteType.Integer);
            for (var i = 0; i < Parts.Length; i++)
            {
                s.Value = Parts[i].Site;
                l.Value = Parts[i].Leak;
                r.Value = RuleFlags(Parts[i]);
                m.Value = flags[i];
                insert.ExecuteNonQuery();
            }
            tx.Commit();
        }
        using var query = db.CreateCommand();
        query.CommandText = SiteSql;
        using var read = query.ExecuteReader();
        var rows = new List<SiteRow>();
        while (read.Read())
        {
            var name = read.GetString(0);
            rows.Add(new(name, Sites.First(x => x.Name == name).Schema, read.GetInt32(1), read.GetInt32(2),
                read.GetInt32(3), read.GetInt32(4), Math.Round(read.GetDouble(5), 2), Math.Round(read.GetDouble(6), 2)));
        }
        return [.. rows];
    }
}
