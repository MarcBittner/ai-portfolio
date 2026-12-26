using System.Text.Json;
using System.Text.Json.Serialization;
using Microsoft.Data.Sqlite;

namespace SafeHandoff;

[JsonConverter(typeof(JsonStringEnumConverter<SendState>))]
public enum SendState { Sending, Unknown, NotReceived, Refused, Delivered }

public sealed class Send
{
    public string Key { get; set; } = "";
    public SendState State { get; set; }
    public string PartnerId { get; set; } = "";
    public SortedDictionary<string, string> Payload { get; set; } = [];
    public string Hash { get; set; } = "";
    public int Attempts { get; set; }
    public string Problem { get; set; } = "";
    public string? TextSent { get; set; }
    public string? TextWhy { get; set; }
    /// <summary>What the partner took out again after a yes was taken back.</summary>
    public List<string> Removed { get; set; } = [];
}

public sealed record Event(DateTimeOffset At, string Text);

public sealed class Row
{
    public required string Visitor { get; init; }
    public required Request Request { get; set; }
    public Send? Send { get; set; }
    public DateTimeOffset? Due { get; set; }
    public List<string> Said { get; } = [];
    public void Log(string text) => Said.Add(text);
}

/// <summary>Each visitor has a copy of the samples. Every change is one write transaction, so two tabs cannot both win.</summary>
public sealed class Store
{
    readonly string connection;
    public TimeProvider Clock { get; }

    public Store(string folder, TimeProvider clock)
    {
        Clock = clock;
        Directory.CreateDirectory(folder);
        connection = $"Data Source={Path.Combine(folder, "handoffs-v1.db")};Default Timeout=10";
        using var c = Open();
        Run(c, """
            PRAGMA journal_mode=WAL;
            CREATE TABLE IF NOT EXISTS visitors(id TEXT PRIMARY KEY, seen INTEGER NOT NULL, calls INTEGER NOT NULL DEFAULT 0);
            CREATE TABLE IF NOT EXISTS requests(visitor TEXT NOT NULL, id TEXT NOT NULL, n INTEGER NOT NULL, doc TEXT NOT NULL, send TEXT, state TEXT, due INTEGER, PRIMARY KEY(visitor, id));
            CREATE INDEX IF NOT EXISTS open_sends ON requests(state, due);
            CREATE TABLE IF NOT EXISTS events(n INTEGER PRIMARY KEY, visitor TEXT NOT NULL, request TEXT NOT NULL, at INTEGER NOT NULL, text TEXT NOT NULL);
            CREATE INDEX IF NOT EXISTS events_of ON events(visitor, request);
            """);
    }

    SqliteConnection Open() { var c = new SqliteConnection(connection); c.Open(); return c; }

    static SqliteCommand Cmd(SqliteConnection c, string sql, params object?[] args)
    {
        var cmd = c.CreateCommand();
        cmd.CommandText = sql;
        for (var i = 0; i < args.Length; i++) cmd.Parameters.AddWithValue("$" + (i + 1), args[i] ?? DBNull.Value);
        return cmd;
    }

    static int Run(SqliteConnection c, string sql, params object?[] args) { using var cmd = Cmd(c, sql, args); return cmd.ExecuteNonQuery(); }

    long Now => Clock.GetUtcNow().ToUnixTimeMilliseconds();

    T Write<T>(Func<SqliteConnection, T> work)
    {
        using var c = Open();
        Run(c, "BEGIN IMMEDIATE");
        try { var r = work(c); Run(c, "COMMIT"); return r; }
        catch { Run(c, "ROLLBACK"); throw; }
    }

    static void Seed(SqliteConnection c, string visitor)
    {
        var n = 0;
        foreach (var r in Samples.All()) Run(c, "INSERT INTO requests(visitor,id,n,doc) VALUES($1,$2,$3,$4)", visitor, r.Id, n++, JsonSerializer.Serialize(r));
    }

    static void Forget(SqliteConnection c, string visitor)
    {
        Run(c, "DELETE FROM events WHERE visitor=$1", visitor);
        Run(c, "DELETE FROM requests WHERE visitor=$1", visitor);
    }

    public List<(Row Row, List<Event> Events)> Desk(string visitor) => Write(c =>
    {
        if (Run(c, "UPDATE visitors SET seen=$2 WHERE id=$1", visitor, Now) == 0)
        {
            Run(c, "INSERT INTO visitors(id,seen) VALUES($1,$2)", visitor, Now);
            Seed(c, visitor);
        }
        var rows = Load(c, "visitor=$1 ORDER BY n", visitor);
        return rows.Select(r => (r, Events(c, visitor, r.Request.Id))).ToList();
    });

    static List<Event> Events(SqliteConnection c, string visitor, string id)
    {
        using var cmd = Cmd(c, "SELECT at,text FROM events WHERE visitor=$1 AND request=$2 ORDER BY n", visitor, id);
        using var rd = cmd.ExecuteReader();
        var list = new List<Event>();
        while (rd.Read()) list.Add(new(DateTimeOffset.FromUnixTimeMilliseconds(rd.GetInt64(0)), rd.GetString(1)));
        return list;
    }

    static List<Row> Load(SqliteConnection c, string where, params object?[] args)
    {
        using var cmd = Cmd(c, "SELECT visitor,doc,send,due FROM requests WHERE " + where, args);
        using var rd = cmd.ExecuteReader();
        var list = new List<Row>();
        while (rd.Read())
            list.Add(new()
            {
                Visitor = rd.GetString(0),
                Request = JsonSerializer.Deserialize<Request>(rd.GetString(1))!,
                Send = rd.IsDBNull(2) ? null : JsonSerializer.Deserialize<Send>(rd.GetString(2)),
                Due = rd.IsDBNull(3) ? null : DateTimeOffset.FromUnixTimeMilliseconds(rd.GetInt64(3)),
            });
        return list;
    }

    public (Row Row, List<Event> Events)? Get(string visitor, string id)
    {
        using var c = Open();
        return Load(c, "visitor=$1 AND id=$2", visitor, id).FirstOrDefault() is { } r ? (r, Events(c, visitor, id)) : null;
    }

    /// <summary>Runs one change under the write lock. The change throws a Refusal to leave things as they were.</summary>
    public T Change<T>(string visitor, string id, Func<Row, T> change) => Write(c =>
    {
        var row = Load(c, "visitor=$1 AND id=$2", visitor, id).FirstOrDefault() ?? throw new Refusal(404, "This request is gone. The sample data was reset.");
        var result = change(row);
        Run(c, "UPDATE visitors SET seen=$2 WHERE id=$1", visitor, Now);
        Run(c, "UPDATE requests SET doc=$3, send=$4, state=$5, due=$6 WHERE visitor=$1 AND id=$2", visitor, id, JsonSerializer.Serialize(row.Request),
            row.Send is null ? null : JsonSerializer.Serialize(row.Send), row.Send?.State.ToString(), row.Due?.ToUnixTimeMilliseconds());
        foreach (var text in row.Said) Run(c, "INSERT INTO events(visitor,request,at,text) VALUES($1,$2,$3,$4)", visitor, id, Now, text);
        return result;
    });

    public void Add(string visitor, Request r) => Write(c =>
    {
        using var count = Cmd(c, "SELECT count(*), coalesce(max(n),0) FROM requests WHERE visitor=$1", visitor);
        using var rd = count.ExecuteReader();
        rd.Read();
        var (have, last) = (rd.GetInt64(0), rd.GetInt64(1));
        if (have >= 12) throw new Refusal(409, "Twelve messages are the most this demo keeps. Reset the sample data to start again.");
        return Run(c, "INSERT INTO requests(visitor,id,n,doc) VALUES($1,$2,$3,$4)", visitor, r.Id, last + 1, JsonSerializer.Serialize(r));
    });

    /// <summary>Returns the keys that were sent, so the partner's copies can go too.</summary>
    public List<string> Reset(string visitor) => Write(c =>
    {
        var keys = Load(c, "visitor=$1 AND send IS NOT NULL", visitor).Select(r => r.Send!.Key).ToList();
        Forget(c, visitor);
        Run(c, "INSERT INTO visitors(id,seen) VALUES($1,$2) ON CONFLICT(id) DO UPDATE SET seen=$2", visitor, Now);
        Seed(c, visitor);
        return keys;
    });

    /// <summary>True while this visitor and the whole day still have model calls left.</summary>
    public bool TakeModelCall(string visitor, int perVisitor) =>
        Write(c => Run(c, "UPDATE visitors SET calls=calls+1 WHERE id=$1 AND calls<$2", visitor, perVisitor)) > 0;

    public List<(string Visitor, string Id)> Due()
    {
        using var c = Open();
        return [.. Load(c, "state IN ('Sending','Unknown') AND due<=$1 LIMIT 20", Now).Select(r => (r.Visitor, r.Request.Id))];
    }

    /// <summary>After a restart nobody is waiting for an answer any more, so an open send is an unknown one.</summary>
    public int Recover() => Write(c =>
    {
        var open = Load(c, "state='Sending'");
        foreach (var r in open)
        {
            r.Send!.State = SendState.Unknown;
            r.Send.Problem = "The app stopped while it was sending.";
            Run(c, "UPDATE requests SET send=$3, state='Unknown', due=$4 WHERE visitor=$1 AND id=$2", r.Visitor, r.Request.Id, JsonSerializer.Serialize(r.Send), Now);
            Run(c, "INSERT INTO events(visitor,request,at,text) VALUES($1,$2,$3,$4)", r.Visitor, r.Request.Id, Now, "The app stopped while sending. It asks the partner before it sends anything again.");
        }
        return open.Count;
    });

    public void Purge(TimeSpan idle, int keep) => Write(c =>
    {
        var old = new List<string>();
        using (var cmd = Cmd(c, "SELECT id FROM visitors WHERE seen<$1 OR id NOT IN (SELECT id FROM visitors ORDER BY seen DESC LIMIT $2)", Now - (long)idle.TotalMilliseconds, keep))
        using (var rd = cmd.ExecuteReader())
            while (rd.Read()) old.Add(rd.GetString(0));
        foreach (var v in old) { Forget(c, v); Run(c, "DELETE FROM visitors WHERE id=$1", v); }
        return 0;
    });

    public bool Alive() { using var c = Open(); using var cmd = Cmd(c, "SELECT count(*) FROM visitors"); return cmd.ExecuteScalar() is long; }
}

public sealed class Refusal(int status, string message) : Exception(message) { public int Status { get; } = status; }
