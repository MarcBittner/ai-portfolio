using System.Text;
using Npgsql;

namespace HindsightCheck;

public sealed record Pick(DateTime Init, int Revision, DateTime KnownAt, double Value);
public sealed record Candidate(DateTime Init, int Revision, DateTime? PublishedAt, DateTime ReceivedAt, DateTime KnownAt, bool InTime, bool Claimed, bool Used, bool Honest);
public sealed record Row(string Station, DateTime Decision, DateTime Valid, DateTime Init, double Value, int Lead, string Verdict, string Why,
    int GapMinutes, Pick? Honest, double? Observed, bool SensorStuck, IReadOnlyList<Candidate> Candidates);
public sealed record DelayPoint(int Minutes, int Leaks, int Stale, int NoRun);
public sealed record Cost(int Files, int RowGroups, long Bytes, int LakeFiles, long LakeBytes);
public sealed record Report(string Level, string Headline, string Advice, int Leaks, int Stale, int Unproven, int Ok, int Scored, int NotScored,
    int Skipped, double? ErrorAsTested, double? ErrorAsKnown, string Fingerprint, IReadOnlyList<Row> Rows, IReadOnlyList<DelayPoint>? Delays, Cost Cost);

public sealed record BacktestAsk(string? Station, int? DecisionHour, int? HoursAhead, string? Rule, int? DelayMinutes, string? Clock, string? Variable);

public sealed class Checker(NpgsqlDataSource source, Lake lake)
{
    public async Task<Report> Backtest(BacktestAsk ask)
    {
        var station = SampleData.Stations.FirstOrDefault(s => s.Id == ask.Station) ?? throw new BadInput("Choose one of the stations.");
        int hour = ask.DecisionHour ?? 9, ahead = ask.HoursAhead ?? 24, delay = ask.DelayMinutes ?? 0;
        if (hour is < 0 or > 23) throw new BadInput("The decision hour is 0 to 23.");
        if (ahead is < 1 or > 30) throw new BadInput("Hours ahead is 1 to 30.");
        if (delay is < 0 or > 720) throw new BadInput("The delay is 0 to 720 minutes.");
        string clock = Input.Clock(ask.Clock), variable = Input.Variable(ask.Variable);
        if (ask.Rule is not ("run_time" or "fixed_delay" or "as_known"))
            throw new BadInput("The rule is 'run_time', 'fixed_delay' or 'as_known'.");
        if (ask.Rule == "run_time") delay = 0;
        var pick = ask.Rule == "as_known"
            ? "known_part(d.valid, d.at, $4)"
            : "archive_part(d.valid, d.at - make_interval(mins => $4))";

        await using var db = await source.OpenConnectionAsync();
        var first = SampleData.FirstDecisionDay.AddHours(hour);
        var picks = await db.List($"""
            select d.at, d.valid, p.init_time, p.path
            from (select at, at + make_interval(hours => $3) as valid
                  from generate_series($1::timestamptz, $2::timestamptz, interval '1 day') at) d
            left join lateral {pick} p on true
            order by d.at
            """, r => (At: r.GetDateTime(0), Valid: r.GetDateTime(1), Init: r.IsDBNull(2) ? (DateTime?)null : r.GetDateTime(2),
                       Path: r.IsDBNull(3) ? "" : r.GetString(3)),
            first, first.AddDays(SampleData.DecisionDays - 1), ahead, ask.Rule == "as_known" ? clock : delay);

        var read = lake.Open(variable);
        var cell = (await Cells(db))[station.Id];
        var claims = new List<Claim>();
        foreach (var p in picks.Where(p => p.Init is not null))
            claims.Add(new(station.Id, p.At, p.Valid, p.Init!.Value, await read.Value(p.Path, cell, Lead(p.Init.Value, p.Valid))));

        var delays = ask.Rule == "fixed_delay" ? await Delays(db, first, ahead, clock) : null;
        return await Judged(db, read, claims, clock, variable, picks.Count - claims.Count, delays, picksCanMove: ask.Rule != "as_known");
    }

    /// <summary>The same days under every fixed delay from 0 to 12 hours.</summary>
    static Task<List<DelayPoint>> Delays(NpgsqlConnection db, DateTime first, int ahead, string clock) => db.List("""
        select m.mins,
               count(*) filter (where known_at(a, $4) > d.at),
               count(*) filter (where known_at(a, $4) <= d.at and k.id <> a.id),
               count(*) filter (where a.id is null)
        from generate_series(0, 720, 30) m(mins)
        cross join (select at, at + make_interval(hours => $3) as valid
                    from generate_series($1::timestamptz, $2::timestamptz, interval '1 day') at) d
        left join lateral archive_part(d.valid, d.at - make_interval(mins => m.mins)) a on true
        left join lateral known_part(d.valid, d.at, $4) k on true
        group by m.mins order by m.mins
        """, r => new DelayPoint(r.GetInt32(0), (int)r.GetInt64(1), (int)r.GetInt64(2), (int)r.GetInt64(3)),
        first, first.AddDays(SampleData.DecisionDays - 1), ahead, clock);

    public async Task<Report> Check(IReadOnlyList<Claim> claims, string clock, string variable)
    {
        await using var db = await source.OpenConnectionAsync();
        var now = await db.One<DateTime>("select now from platform");
        if (claims.Count > 0 && claims.Max(c => c.Decision) is var last && last > now)
            throw new BadInput($"decision_time {last:yyyy-MM-dd HH:mm}Z is after the platform clock, {now:yyyy-MM-dd HH:mm}Z. What will be known by then is still open.");
        return await Judged(db, lake.Open(variable), claims, clock, variable, 0, null, picksCanMove: false);
    }

    sealed record Stored(int Row, DateTime Init, int Revision, DateTime? Published, DateTime Received, DateTime Known, string Path, bool Honest);

    static async Task<Report> Judged(NpgsqlConnection db, Lake.Session read, IReadOnlyList<Claim> claims, string clock, string variable,
        int skipped, IReadOnlyList<DelayPoint>? delays, bool picksCanMove)
    {
        var stored = (await db.List("""
            select c.ord::int, p.init_time, p.revision, p.published_at, p.received_at, known_at(p, $4), p.path, p.id is not distinct from k.id
            from unnest($1, $2, $3) with ordinality c(at, valid, init, ord)
            left join lateral known_part(c.valid, c.at, $4) k on true
            join part p on covers(p, c.valid)
              and (p.init_time between c.at - interval '24 hours' and c.at or p.init_time = c.init or p.id = k.id)
            order by c.ord, p.init_time desc, p.revision
            """, r => new Stored(r.GetInt32(0) - 1, r.GetDateTime(1), r.GetInt32(2), r.IsDBNull(3) ? null : r.GetDateTime(3),
                r.GetDateTime(4), r.GetDateTime(5), r.GetString(6), r.GetBoolean(7)),
            claims.Select(c => c.Decision).ToArray(), claims.Select(c => c.Valid).ToArray(), claims.Select(c => c.Init).ToArray(), clock))
            .ToLookup(s => s.Row);
        var observed = (await db.List("""
            select c.ord::int, o.value, o.stuck
            from unnest($1, $2) with ordinality c(station, valid, ord)
            join current_observation o on o.station = c.station and o.valid_time = c.valid and o.variable = $3
            """, r => (Row: r.GetInt32(0) - 1, Value: r.GetDouble(1), Stuck: r.GetBoolean(2)),
            claims.Select(c => c.Station).ToArray(), claims.Select(c => c.Valid).ToArray(), variable)).ToDictionary(o => o.Row);
        var cells = await Cells(db);

        var rows = new List<Row>();
        for (var i = 0; i < claims.Count; i++)
        {
            var c = claims[i];
            Task<double> Value(Stored s) => read.Value(s.Path, cells[c.Station], Lead(s.Init, c.Valid));
            var versions = new List<Version>();
            foreach (var s in stored[i].Where(s => s.Init == c.Init)) versions.Add(new(s.Init, s.Revision, s.Known, await Value(s)));
            var best = stored[i].FirstOrDefault(s => s.Honest);
            var honest = best is null ? null : new Pick(best.Init, best.Revision, best.Known, await Value(best));
            var ruling = Judge.Rule(c.Decision, c.Init, c.Value, versions, honest is null ? null : new(honest.Init, honest.Revision, honest.KnownAt, honest.Value));
            var obs = observed.TryGetValue(i, out var o);
            rows.Add(new(c.Station, c.Decision, c.Valid, c.Init, c.Value, Lead(c.Init, c.Valid), ruling.Verdict, ruling.Why, ruling.GapMinutes, honest,
                obs ? o.Value : null, obs && o.Stuck,
                stored[i].Select(s => new Candidate(s.Init, s.Revision, s.Published, s.Received, s.Known, s.Known <= c.Decision, s.Init == c.Init,
                    versions.Any(v => s.Init == c.Init && v.Revision == s.Revision && Judge.Same(v.Value, c.Value)), s.Honest)).ToList()));
        }
        var (files, bytes) = await LakeSize(db);
        return Summary(rows, skipped, delays, picksCanMove, clock, new(read.Cost.Files, read.Cost.RowGroups, read.Cost.Bytes, files, bytes));
    }

    static Report Summary(IReadOnlyList<Row> rows, int skipped, IReadOnlyList<DelayPoint>? delays, bool picksCanMove, string clock, Cost cost)
    {
        int Count(params string[] v) => rows.Count(r => v.Contains(r.Verdict));
        int leaks = Count(Verdict.FutureRun, Verdict.FutureRevision), stale = Count(Verdict.Stale), unproven = Count(Verdict.Unproven);
        var scored = rows.Where(r => r is { Observed: not null, SensorStuck: false, Honest: not null }).ToList();
        double? tested = scored.Count == 0 ? null : scored.Average(r => Math.Abs(r.Value - r.Observed!.Value));
        double? known = scored.Count == 0 ? null : scored.Average(r => Math.Abs(r.Honest!.Value - r.Observed!.Value));
        var n = rows.Count;
        var (level, headline, advice) = (leaks, unproven, stale) switch
        {
            _ when n == 0 => ("warn", "No row to check.", "No stored run covers these hours."),
            ( > 0, _, _) => ("bad", $"Do not trust this score: {leaks} of {n} rows used data nobody had yet.",
                "Select each forecast by when it became known, not by its run time or by an assumed delay."),
            (0, > 0, _) => ("warn", $"Cannot sign this off: {unproven} of {n} rows have no proof.",
                "Load the missing runs, or drop these rows from the backtest."),
            (0, 0, > 0) => ("warn", $"No leak, but {stale} of {n} rows ignored a newer forecast that was already in.",
                "The live system would have used it, so this backtest tests a different system."),
            _ => ("good", $"Clean: all {n} rows used the newest forecast known at that moment.", 
                picksCanMove ? "That holds for the files stored today. This rule does not look at arrival, so a file that comes later can change its picks."
                : clock == "published" ? "A file that reaches this store later can still change this answer, because the source's release time counts here."
                : "Files that arrive later cannot change these forecasts. Corrected station readings can still move the score."),
        };
        if (delays is not null)
        {
            var safe = delays.FirstOrDefault(d => d is { Leaks: 0, NoRun: 0 });
            advice += safe is null ? " No fixed delay up to 12 h is free of leaks on these days."
                : safe.Stale == 0 ? $" A delay of {Text.Span(safe.Minutes)} happens to work for these days."
                : $" The shortest delay with no leak is {Text.Span(safe.Minutes)}, and it ignores a newer run on {safe.Stale} days.";
        }
        var picks = string.Join("\n", rows.Select(r => $"{r.Station}|{r.Decision:O}|{r.Valid:O}|{r.Honest?.Init:O}|{r.Honest?.Revision}|{(r.Honest is null ? "" : Text.Num(r.Honest.Value))}"));
        return new(level, headline, advice, leaks, stale, unproven, Count(Verdict.Ok), scored.Count, n - scored.Count, skipped,
            tested, known, Lake.Hash(Encoding.UTF8.GetBytes(picks))[..12], rows, delays, cost);
    }

    static int Lead(DateTime init, DateTime valid) => (int)(valid - init).TotalHours;

    static async Task<Dictionary<string, int>> Cells(NpgsqlConnection db) => (await db.List("""
        select s.id, c.id from station s
        cross join lateral (select id from grid_cell g order by g.geog <-> s.geog limit 1) c
        """, r => (r.GetString(0), r.GetInt32(1)))).ToDictionary(x => x.Item1, x => x.Item2);

    public static async Task<(int Files, long Bytes)> LakeSize(NpgsqlConnection db) =>
        (await db.List("select count(*)::int, coalesce(sum(bytes), 0)::bigint from part", r => (r.GetInt32(0), r.GetInt64(1)))).Single();
}
