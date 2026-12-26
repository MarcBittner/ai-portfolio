using System.Text.Json;
using Microsoft.Data.Sqlite;
using SafeContact.Domain;

namespace SafeContact;

/// <summary>One row per visitor's desk. Each change reads, applies the rules and writes inside one write transaction.</summary>
public sealed class Store
{
    const int MaxDesks = 300;
    static readonly TimeSpan Idle = TimeSpan.FromHours(12);
    static readonly JsonSerializerOptions Json = new(JsonSerializerDefaults.Web);
    readonly string _connection;

    public Store(string path)
    {
        Directory.CreateDirectory(Path.GetDirectoryName(Path.GetFullPath(path))!);
        _connection = new SqliteConnectionStringBuilder { DataSource = path, DefaultTimeout = 10 }.ToString();
        try { Prepare(); }
        catch (SqliteException)
        {
            SqliteConnection.ClearAllPools();
            foreach (var f in new[] { path, path + "-wal", path + "-shm" }) File.Delete(f);
            Prepare();
        }
    }

    void Prepare()
    {
        using var c = Open();
        Run(c, null, """
            PRAGMA journal_mode = WAL;
            CREATE TABLE IF NOT EXISTS desk (visitor TEXT PRIMARY KEY, body TEXT NOT NULL, touched INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS received (
              receiver TEXT NOT NULL, reference TEXT NOT NULL, desk TEXT NOT NULL, kind TEXT NOT NULL,
              channel TEXT NOT NULL, sent_to TEXT NOT NULL, body TEXT NOT NULL, times INTEGER NOT NULL DEFAULT 1, touched INTEGER NOT NULL,
              PRIMARY KEY (receiver, reference));
            """);
        Purge(c, null);
    }

    SqliteConnection Open()
    {
        var c = new SqliteConnection(_connection);
        c.Open();
        return c;
    }

    static long NowSeconds => DateTimeOffset.UtcNow.ToUnixTimeSeconds();

    public Desk Change(string visitor, Action<Desk> change)
    {
        using var c = Open();
        using var tx = c.BeginTransaction(deferred: false);
        var body = Scalar(c, tx, "SELECT body FROM desk WHERE visitor = $a", visitor) as string;
        if (body is null) Purge(c, tx);
        var desk = body is null ? Seed.NewDesk() : JsonSerializer.Deserialize<Desk>(body, Json)!;
        desk.Recover(DateTime.UtcNow);
        change(desk);
        Run(c, tx, "INSERT INTO desk VALUES ($a, $b, $c) ON CONFLICT (visitor) DO UPDATE SET body = $b, touched = $c",
            visitor, JsonSerializer.Serialize(desk, Json), NowSeconds);
        tx.Commit();
        return desk;
    }

    public Desk Reset(string visitor)
    {
        using (var c = Open())
        using (var tx = c.BeginTransaction(deferred: false))
        {
            if (Scalar(c, tx, "SELECT body FROM desk WHERE visitor = $a", visitor) is string body)
                Run(c, tx, "DELETE FROM received WHERE desk = $a", JsonSerializer.Deserialize<Desk>(body, Json)!.Generation);
            Run(c, tx, "DELETE FROM desk WHERE visitor = $a", visitor);
            tx.Commit();
        }
        return Change(visitor, _ => { });
    }

    static void Purge(SqliteConnection c, SqliteTransaction? tx)
    {
        var old = NowSeconds - (long)Idle.TotalSeconds;
        Run(c, tx, "DELETE FROM desk WHERE touched < $a OR visitor NOT IN (SELECT visitor FROM desk ORDER BY touched DESC LIMIT $b)", old, MaxDesks);
        Run(c, tx, "DELETE FROM received WHERE touched < $a OR desk NOT IN (SELECT json_extract(body, '$.generation') FROM desk)", old);
    }

    // The receivers' own side. The desk never reads it to decide; it only asks "do you have this reference?".

    public void Accept(string desk, Item i) => With(c => Run(c, null,
        """
        INSERT INTO received (receiver, reference, desk, kind, channel, sent_to, body, touched) VALUES ($a, $b, $c, $d, $e, $f, $g, $h)
        ON CONFLICT (receiver, reference) DO UPDATE SET times = times + 1
        """, i.Receiver, i.Reference, desk, i.Kind, i.SentChannel!, i.SentTo!, JsonSerializer.Serialize(i.SentFields, Json), NowSeconds));

    public bool Has(string receiver, string reference) =>
        With(c => Scalar(c, null, "SELECT 1 FROM received WHERE receiver = $a AND reference = $b", receiver, reference) is not null);

    public List<Received> ReceivedBy(string desk) => With(c =>
    {
        using var cmd = Command(c, null, "SELECT receiver, reference, kind, channel, sent_to, body, times FROM received WHERE desk = $a ORDER BY rowid", desk);
        using var r = cmd.ExecuteReader();
        var rows = new List<Received>();
        while (r.Read())
            rows.Add(new(r.GetString(0), r.GetString(1), r.GetString(2), r.GetString(3), r.GetString(4), JsonSerializer.Deserialize<Dictionary<string, string>>(r.GetString(5), Json)!, r.GetInt32(6)));
        return rows;
    });

    TResult With<TResult>(Func<SqliteConnection, TResult> f) { using var c = Open(); return f(c); }

    static SqliteCommand Command(SqliteConnection c, SqliteTransaction? tx, string sql, params object[] values)
    {
        var cmd = c.CreateCommand();
        cmd.Transaction = tx;
        cmd.CommandText = sql;
        for (var i = 0; i < values.Length; i++) cmd.Parameters.AddWithValue("$" + (char)('a' + i), values[i]);
        return cmd;
    }

    static int Run(SqliteConnection c, SqliteTransaction? tx, string sql, params object[] values)
    {
        using var cmd = Command(c, tx, sql, values);
        return cmd.ExecuteNonQuery();
    }

    static object? Scalar(SqliteConnection c, SqliteTransaction? tx, string sql, params object[] values)
    {
        using var cmd = Command(c, tx, sql, values);
        return cmd.ExecuteScalar();
    }
}

public sealed record Received(string Receiver, string Reference, string Kind, string Channel, string SentTo, Dictionary<string, string> Fields, int Times);
