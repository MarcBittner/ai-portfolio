using System.Diagnostics;
using System.Security.Cryptography;
using System.Text;

namespace SearchDesk;

public sealed class Row
{
    public required string Id { get; init; }
    public required string Name { get; init; }
    public required string Norm { get; init; }
    public string Country { get; init; } = "";
    public string Source { get; init; } = "";
    public bool Alive { get; set; } = true;
}

public sealed record Rejected(int Index, string Reason);
public sealed record IngestReport(int Received, int Added, int Updated, int Unchanged, List<Rejected> Rejected,
    double ValidateMs, double NormalizeMs, double IndexMs);
public sealed record Hit(string Id, string Name, string Country, string Source, double Score);
public sealed record SearchResult(string Query, string Normalized, string Requested, string Used, double Ms,
    int Examined, int Alive, int Matches, List<Hit> Hits, string Plan, List<string> Advice, string Sql, string Elasticsearch);

public sealed class Engine
{
    public const int MaxBatch = 5000;
    public const int MaxRows = 60000;

    readonly List<Row> _rows = new();
    readonly Dictionary<string, int> _byId = new();
    readonly TrigramIndex _index = new();
    readonly ReaderWriterLockSlim _lock = new();
    int _alive;
    int _sampleRound;

    public IngestReport InitialLoad { get; }

    public Engine(int seedRows = 20000)
    {
        var all = Seed.Planted.Concat(Seed.Generate(seedRows, 7, "E-")).ToList();
        var parts = all.Chunk(MaxBatch).Select(c => Ingest(c)).ToList();
        InitialLoad = new IngestReport(all.Count, parts.Sum(p => p.Added), 0, 0, new List<Rejected>(),
            Math.Round(parts.Sum(p => p.ValidateMs), 3), Math.Round(parts.Sum(p => p.NormalizeMs), 3), Math.Round(parts.Sum(p => p.IndexMs), 3));
    }

    public int AliveCount => _alive;

    public IngestReport Ingest(IReadOnlyList<RawRecord> batch)
    {
        if (batch.Count == 0) throw new ArgumentException("batch is empty");
        if (batch.Count > MaxBatch) throw new ArgumentException($"batch is limited to {MaxBatch} records");

        var rejected = new List<Rejected>();
        var sw = Stopwatch.StartNew();
        var valid = new List<(RawRecord Rec, int Pos)>();
        for (var i = 0; i < batch.Count; i++)
        {
            var reason = Validate(batch[i]);
            if (reason is null) valid.Add((batch[i], i)); else rejected.Add(new Rejected(i, reason));
        }
        var validateMs = Lap(ref sw);

        var prepared = valid.Select(v =>
        {
            var norm = Text.Norm(v.Rec.Name!);
            var country = (v.Rec.Country ?? "").Trim().ToUpperInvariant();
            var source = (v.Rec.Source ?? "").Trim();
            return (Id: string.IsNullOrWhiteSpace(v.Rec.Id) ? AutoId(norm, country) : v.Rec.Id!.Trim(),
                    Name: v.Rec.Name!.Trim(), Norm: norm, Country: country, Source: source);
        }).ToList();
        var normalizeMs = Lap(ref sw);

        int added = 0, updated = 0, unchanged = 0;
        _lock.EnterWriteLock();
        try
        {
            if (_rows.Count + prepared.Count > MaxRows)
                throw new ArgumentException($"the demo store is full ({MaxRows} rows)");
            foreach (var p in prepared)
            {
                if (_byId.TryGetValue(p.Id, out var old))
                {
                    var o = _rows[old];
                    if (o.Name == p.Name && o.Country == p.Country && o.Source == p.Source) { unchanged++; continue; }
                    o.Alive = false;
                    _alive--;
                    updated++;
                }
                else added++;
                var doc = _rows.Count;
                _rows.Add(new Row { Id = p.Id, Name = p.Name, Norm = p.Norm, Country = p.Country, Source = p.Source });
                _byId[p.Id] = doc;
                _index.Add(doc, p.Norm);
                _alive++;
            }
        }
        finally { _lock.ExitWriteLock(); }
        return new IngestReport(batch.Count, added, updated, unchanged, rejected, validateMs, normalizeMs, Lap(ref sw));
    }

    public IngestReport IngestSample()
    {
        var round = Interlocked.Increment(ref _sampleRound);
        var batch = Seed.Generate(500, 1000 + round, $"S{round}-").ToList();
        _lock.EnterReadLock();
        try
        {
            foreach (var live in _rows.Where(x => x.Alive).Take(5))
                batch.Add(new RawRecord(live.Id, live.Name, live.Country, live.Source));
            var changed = _rows.First(x => x.Alive && x.Id == "P-0001");
            batch.Add(new RawRecord(changed.Id, changed.Name, changed.Country == "EG" ? "AE" : "EG", changed.Source));
        }
        finally { _lock.ExitReadLock(); }
        batch.Add(new RawRecord("bad-1", "   ", "US", "news-feed"));
        batch.Add(new RawRecord("bad-2", new string('x', 300), "US", "news-feed"));
        return Ingest(batch);
    }

    public SearchResult Search(string q, string mode)
    {
        var qn = Text.Norm(q);
        var advice = new List<string>();
        var sw = Stopwatch.StartNew();
        var useIndex = mode == "index" && qn.Length >= 3;
        var examined = 0;
        var hits = new List<Row>();
        string plan;

        _lock.EnterReadLock();
        try
        {
            if (qn.Length == 0) plan = "empty after normalisation: nothing to look up";
            else if (useIndex)
            {
                var cand = _index.Candidates(qn, out var lists);
                examined = cand.Count;
                foreach (var d in cand)
                {
                    var r = _rows[d];
                    if (r.Alive && r.Norm.Contains(qn, StringComparison.Ordinal)) hits.Add(r);
                }
                plan = $"trigram index: intersected {lists} posting lists, then verified {examined} candidate rows";
                if (examined > _alive / 10)
                    advice.Add($"Low selectivity: {examined} of {_alive} rows survive the index. Add another word to the query, or weight rare grams first.");
            }
            else
            {
                foreach (var r in _rows)
                {
                    examined++;
                    if (r.Alive && r.Norm.Contains(qn, StringComparison.Ordinal)) hits.Add(r);
                }
                plan = $"full scan: read all {examined} rows and tested each with a substring match";
                if (mode == "index" && qn.Length > 0)
                    advice.Add("Query is under 3 characters, so it has no trigram: the planner fell back to a full scan. Cap short queries, or add an edge n-gram field for prefixes.");
                else if (_alive > 1000)
                    advice.Add($"This path costs O(rows): {examined} rows read. Switch to the index mode to compare.");
            }
        }
        finally { _lock.ExitReadLock(); }

        var ranked = hits.Select(r => (Row: r, Score: Score(r.Norm, qn)))
            .OrderByDescending(x => x.Score).ThenBy(x => x.Row.Norm.Length).ThenBy(x => x.Row.Id, StringComparer.Ordinal)
            .Take(20).Select(x => new Hit(x.Row.Id, x.Row.Name, x.Row.Country, x.Row.Source, x.Score)).ToList();
        var ms = Math.Round(sw.Elapsed.TotalMilliseconds, 3);
        return new SearchResult(q, qn, mode, useIndex ? "index" : "scan", ms, examined, _alive, hits.Count, ranked, plan, advice,
            $"SELECT TOP 20 Id, Name FROM dbo.Entities WHERE NameNorm LIKE N'%{qn.Replace("'", "''")}%';  -- leading wildcard: clustered index scan",
            "{\"query\":{\"match\":{\"name_norm\":{\"query\":" + System.Text.Json.JsonSerializer.Serialize(qn) + ",\"operator\":\"and\"}}},\"size\":20}  // name_norm uses a trigram analyzer");
    }

    public object Profile()
    {
        _lock.EnterReadLock();
        try
        {
            return new
            {
                rows = _rows.Count, alive = _alive, trigramTerms = _index.Terms, postings = _index.Postings,
                hottest = _index.Hottest(5).Select(h => new { gram = h.Gram, rows = h.Count }),
                initialLoad = InitialLoad,
            };
        }
        finally { _lock.ExitReadLock(); }
    }

    static string? Validate(RawRecord r)
    {
        if (string.IsNullOrWhiteSpace(r.Name)) return "name is empty";
        if (r.Name.Length > 200) return "name is longer than 200 characters";
        if (r.Id is { Length: > 64 }) return "id is longer than 64 characters";
        if (!string.IsNullOrEmpty(r.Country) && r.Country.Trim().Length != 2) return "country must be a 2-letter code";
        if (Text.Norm(r.Name).Length == 0) return "name has no letters or digits";
        return null;
    }

    static string AutoId(string norm, string country)
    {
        var h = SHA256.HashData(Encoding.UTF8.GetBytes(norm + "|" + country));
        return "H-" + Convert.ToHexString(h, 0, 6);
    }

    static double Score(string norm, string q)
    {
        if (norm == q) return 3;
        if (norm.StartsWith(q, StringComparison.Ordinal)) return 2;
        if (norm.Contains(" " + q, StringComparison.Ordinal)) return 1.5;
        return 1;
    }

    static double Lap(ref Stopwatch sw)
    {
        var ms = Math.Round(sw.Elapsed.TotalMilliseconds, 3);
        sw.Restart();
        return ms;
    }
}
