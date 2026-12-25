using System.Data;
using System.Data.Common;
using System.Runtime.Loader;
using System.Text.RegularExpressions;
using Microsoft.Data.Sqlite;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Diagnostics;
using QueryReview.Clinic;
using SQLitePCL;

namespace QueryReview;

public record Sent(string Sql, int Times, int Rows, List<string> WholeTables);

/// <summary>What one method did on one database. Error is empty when it returned rows.</summary>
public record Run(List<object> Rows, int Trips, int Fetched, List<Sent> Queries, string Error);

/// <summary>Counts what goes to the database, as the database client sees it.</summary>
sealed class Counter : DbCommandInterceptor
{
    public readonly Dictionary<string, (int Times, int Rows, List<SqliteParameter> Args)> Seen = [];
    public int Trips, Fetched;
    const int MaxTrips = 5000;

    void Note(DbCommand c)
    {
        Budget.Step();
        if (++Trips > MaxTrips) throw new OutOfBudget($"It sent more than {MaxTrips} queries and was stopped.");
        if (Seen.TryGetValue(c.CommandText, out var s)) Seen[c.CommandText] = s with { Times = s.Times + 1 };
        else Seen[c.CommandText] = (1, 0, [.. c.Parameters.Cast<SqliteParameter>().Select(p => new SqliteParameter(p.ParameterName, p.Value))]);
    }

    public override InterceptionResult<DbDataReader> ReaderExecuting(DbCommand c, CommandEventData d, InterceptionResult<DbDataReader> r) { Note(c); return r; }
    public override ValueTask<InterceptionResult<DbDataReader>> ReaderExecutingAsync(DbCommand c, CommandEventData d, InterceptionResult<DbDataReader> r, CancellationToken t = default) { Note(c); return new(r); }
    public override InterceptionResult DataReaderClosing(DbCommand c, DataReaderClosingEventData d, InterceptionResult r) { Closed(c, d.ReadCount); return r; }
    public override ValueTask<InterceptionResult> DataReaderClosingAsync(DbCommand c, DataReaderClosingEventData d, InterceptionResult r) { Closed(c, d.ReadCount); return new(r); }

    // The last read of a reader finds no row.
    void Closed(DbCommand c, int reads)
    {
        var rows = Math.Max(0, reads - 1);
        Fetched += rows;
        var s = Seen[c.CommandText];
        Seen[c.CommandText] = s with { Rows = s.Rows + rows };
    }
}

/// <summary>Collects the SQL Server text of the first queries. Nothing is sent: there is no SQL Server here.</summary>
sealed class SqlServerText : DbCommandInterceptor, IDbConnectionInterceptor
{
    public readonly List<string> Sql = [];

    InterceptionResult<DbDataReader> Take(DbCommand c)
    {
        Budget.Step();
        if (Sql.Count < 5 && !Sql.Contains(c.CommandText)) Sql.Add(c.CommandText);
        return InterceptionResult<DbDataReader>.SuppressWithResult(new DataTable().CreateDataReader());
    }

    public override InterceptionResult<DbDataReader> ReaderExecuting(DbCommand c, CommandEventData d, InterceptionResult<DbDataReader> r) => Take(c);
    public override ValueTask<InterceptionResult<DbDataReader>> ReaderExecutingAsync(DbCommand c, CommandEventData d, InterceptionResult<DbDataReader> r, CancellationToken t = default) => new(Take(c));
    public InterceptionResult ConnectionOpening(DbConnection c, ConnectionEventData d, InterceptionResult r) => InterceptionResult.Suppress();
    public ValueTask<InterceptionResult> ConnectionOpeningAsync(DbConnection c, ConnectionEventData d, InterceptionResult r, CancellationToken t = default) => new(InterceptionResult.Suppress());
}

/// <summary>One prepared method. Dispose it so that its compiled code can be unloaded.</summary>
public sealed partial class Prepared : IDisposable
{
    readonly AssemblyLoadContext _room;
    readonly Func<ClinicDb, DateOnly, Task<object>> _run;

    public Prepared(string body, string row) => _run = Sandbox.Build(body, row, out _room);

    public void Dispose() => _room.Unload();

    static T OnItsOwnThread<T>(Func<T> work)
    {
        T? result = default;
        Exception? failed = null;
        // Deeply nested queries make the translator recurse, so it gets room of its own.
        var thread = new Thread(() =>
        {
            try { Budget.Start(); result = work(); } catch (Exception e) { failed = e; }
        }, 16 * 1024 * 1024);
        thread.Start();
        thread.Join();
        return failed is null ? result! : throw failed;
    }

    static string InWords(Exception e) => e switch
    {
        OutOfBudget => e.Message,
        OutOfMemoryException => "It used more memory than one request may and was stopped.",
        _ when Budget.TimeIsUp || e is SqliteException { SqliteErrorCode: raw.SQLITE_INTERRUPT } => $"It ran longer than {Budget.Seconds} seconds and was stopped.",
        InvalidOperationException when e.Message.Contains("could not be translated") => "EF Core cannot turn this query into SQL: " + First(e.Message),
        _ => $"{e.GetType().Name}: {First(e.Message)}",
    };

    static string First(string s)
    {
        s = s.Split(". See ")[0].Split(" Either rewrite")[0].ReplaceLineEndings(" ").Trim();
        return s.Length > 300 ? s[..300] + "..." : s;
    }

    public Run On(SqliteConnection link, DateOnly today) => OnItsOwnThread(() =>
    {
        var count = new Counter();
        raw.sqlite3_progress_handler(link.Handle, 20_000, _ => Budget.TimeIsUp ? 1 : 0, null);
        try
        {
            var options = new DbContextOptionsBuilder<ClinicDb>().UseSqlite(link).AddInterceptors(count)
                .EnableServiceProviderCaching(false).ConfigureWarnings(w => w.Ignore(CoreEventId.ManyServiceProvidersCreatedWarning)).Options;
            using var db = new ClinicDb(options);
            var rows = ((IEnumerable<object>)_run(db, today).GetAwaiter().GetResult()).ToList();
            if (rows.Contains(null!)) return new Run([], count.Trips, count.Fetched, [], "It returned a row that is null.");
            var queries = count.Seen.Take(8).Select(s => new Sent(s.Key, s.Value.Times, s.Value.Rows, WholeTables(link, s.Key, s.Value.Args))).ToList();
            return new Run(rows, count.Trips, count.Fetched, queries, "");
        }
        catch (Exception e)
        {
            return new Run([], count.Trips, count.Fetched, [], InWords(e));
        }
        finally
        {
            raw.sqlite3_progress_handler(link.Handle, 0, null, null);
        }
    });

    /// <summary>The SQL text EF Core writes for SQL Server, with an empty answer to each query.</summary>
    public List<string> SqlServer(DateOnly today) => OnItsOwnThread(() =>
    {
        var text = new SqlServerText();
        try
        {
            var options = new DbContextOptionsBuilder<ClinicDb>().UseSqlServer("Server=none;Database=none").AddInterceptors(text)
                .EnableServiceProviderCaching(false).ConfigureWarnings(w => w.Ignore(CoreEventId.ManyServiceProvidersCreatedWarning)).Options;
            using var db = new ClinicDb(options);
            _run(db, today).GetAwaiter().GetResult();
        }
        catch (Exception e) when (text.Sql.Count == 0)
        {
            text.Sql.Add("-- No SQL Server text: " + InWords(e));
        }
        catch (Exception)
        {
            // An empty answer can end the method early. The queries up to there are what is shown.
        }
        return text.Sql;
    });

    /// <summary>Tables that SQLite reads from end to end for this query.</summary>
    static List<string> WholeTables(SqliteConnection link, string sql, List<SqliteParameter> args)
    {
        using var ask = link.CreateCommand();
        ask.CommandText = "EXPLAIN QUERY PLAN " + sql;
        ask.Parameters.AddRange(args);
        var names = Alias().Matches(sql).ToLookup(m => m.Groups[2].Value, m => m.Groups[1].Value);
        var found = new List<string>();
        using var r = ask.ExecuteReader();
        while (r.Read())
            if (Scan().Match(r.GetString(3)) is { Success: true } m && names[m.Groups[1].Value].FirstOrDefault() is { } table && !found.Contains(table))
                found.Add(table);
        return found;
    }

    [GeneratedRegex("(?:FROM|JOIN) \"(\\w+)\" AS \"(\\w+)\"")] private static partial Regex Alias();
    [GeneratedRegex(@"^SCAN (\w+)")] private static partial Regex Scan();
}
