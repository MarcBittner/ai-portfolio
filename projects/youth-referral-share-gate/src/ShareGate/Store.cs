using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Microsoft.Data.Sqlite;
using ShareGate.Rules;

namespace ShareGate;

public record Case(string Id, string Title, string Message, Person Person, Draft Draft, Dictionary<string, string> Expect, string[] ExpectForgotten);

public record Samples(DateTime Now, Case[] Cases)
{
    public static readonly Samples All = Load();

    private static Samples Load()
    {
        using var file = typeof(Samples).Assembly.GetManifestResourceStream("ShareGate.cases.json")!;
        return JsonSerializer.Deserialize<Samples>(file, Catalog.Json)!;
    }
}

public record Event(DateTime At, string Text);

/// <summary>Kind: refer, text or alert. Status: waiting, unsure, delivered, stopped, recall, call.</summary>
public record Outgoing(long Id, string Key, string PersonId, string? Partner, string Kind, string Title,
    Dictionary<string, string> Payload, string Status, int Tries, DateTime? Due, List<Event> History);

public record Received(string Partner, string Key, Dictionary<string, string> Payload, int Deliveries);

/// <summary>What one visitor's copy of the sample looks like now.</summary>
public record Desk(DateTime Now, string PartnerMode, Dictionary<string, Person> People);

/// <summary>
/// SQLite holds each visitor's records, outbox and the pretend partners' inbox. Messages are never written to it:
/// the outbox stores only what the gate let through.
/// </summary>
public sealed class Store
{
    private const int MostVisitors = 300;
    private readonly string _source;

    public Store(string path)
    {
        _source = new SqliteConnectionStringBuilder { DataSource = path, DefaultTimeout = 10 }.ToString();
        using var c = Open();
        Run(c, """
            PRAGMA journal_mode = WAL;
            CREATE TABLE IF NOT EXISTS desk (visitor TEXT PRIMARY KEY, seen INTEGER NOT NULL, state TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS outbox (id INTEGER PRIMARY KEY, visitor TEXT NOT NULL, key TEXT NOT NULL, row TEXT NOT NULL,
              UNIQUE (visitor, key));
            CREATE TABLE IF NOT EXISTS inbox (visitor TEXT NOT NULL, partner TEXT NOT NULL, key TEXT NOT NULL, payload TEXT NOT NULL,
              deliveries INTEGER NOT NULL, PRIMARY KEY (visitor, partner, key));
            """);
    }

    private SqliteConnection Open()
    {
        var c = new SqliteConnection(_source);
        c.Open();
        return c;
    }

    private static SqliteCommand Command(SqliteConnection c, string sql, params (string, object)[] values)
    {
        var cmd = c.CreateCommand();
        cmd.CommandText = sql;
        foreach (var (name, value) in values) cmd.Parameters.AddWithValue(name, value);
        return cmd;
    }

    private static int Run(SqliteConnection c, string sql, params (string, object)[] values)
    {
        using var cmd = Command(c, sql, values);
        return cmd.ExecuteNonQuery();
    }

    private static List<T> Read<T>(SqliteConnection c, string sql, Func<SqliteDataReader, T> make, params (string, object)[] values)
    {
        using var cmd = Command(c, sql, values);
        using var r = cmd.ExecuteReader();
        var list = new List<T>();
        while (r.Read()) list.Add(make(r));
        return list;
    }

    private static T From<T>(string json) => JsonSerializer.Deserialize<T>(json, Catalog.Json)!;
    private static string To<T>(T value) => JsonSerializer.Serialize(value, Catalog.Json);

    public Desk Desk(string visitor)
    {
        using var c = Open();
        var found = Read(c, "SELECT state FROM desk WHERE visitor = $v", r => From<Desk>(r.GetString(0)), ("$v", visitor));
        if (found.Count > 0) return found[0];
        var fresh = new Desk(Samples.All.Now, "lost", Samples.All.Cases.ToDictionary(x => x.Id, x => x.Person));
        Save(visitor, fresh);
        foreach (var table in new[] { "outbox", "inbox", "desk" })
            Run(c, $"DELETE FROM {table} WHERE visitor NOT IN (SELECT visitor FROM desk ORDER BY seen DESC LIMIT {MostVisitors})");
        return Desk(visitor);
    }

    public void Save(string visitor, Desk desk)
    {
        using var c = Open();
        Run(c, "INSERT INTO desk VALUES ($v, $t, $s) ON CONFLICT (visitor) DO UPDATE SET seen = $t, state = $s",
            ("$v", visitor), ("$t", DateTime.UtcNow.Ticks), ("$s", To(desk)));
    }

    public void Reset(string visitor)
    {
        using var c = Open();
        foreach (var table in new[] { "outbox", "inbox", "desk" }) Run(c, $"DELETE FROM {table} WHERE visitor = $v", ("$v", visitor));
    }

    private static Outgoing Row(SqliteDataReader r) => From<Outgoing>(r.GetString(1)) with { Id = r.GetInt64(0) };

    public List<Outgoing> Outbox(string visitor)
    {
        using var c = Open();
        return Read(c, "SELECT id, row FROM outbox WHERE visitor = $v ORDER BY id", Row, ("$v", visitor));
    }

    /// <summary>Adds a row, or gives back the one that already has this key. The unique index decides, not a check before it.</summary>
    public (Outgoing Row, bool Added) Add(string visitor, Outgoing row)
    {
        using var c = Open();
        var added = Run(c, "INSERT INTO outbox (visitor, key, row) VALUES ($v, $k, $r) ON CONFLICT DO NOTHING",
            ("$v", visitor), ("$k", row.Key), ("$r", To(row)));
        return (Read(c, "SELECT id, row FROM outbox WHERE visitor = $v AND key = $k", Row, ("$v", visitor), ("$k", row.Key))[0], added == 1);
    }

    public void Update(Outgoing row)
    {
        using var c = Open();
        Run(c, "UPDATE outbox SET row = $r WHERE id = $i", ("$r", To(row)), ("$i", row.Id));
    }

    public List<Received> Inbox(string visitor)
    {
        using var c = Open();
        return Read(c, "SELECT partner, key, payload, deliveries FROM inbox WHERE visitor = $v ORDER BY rowid",
            r => new Received(r.GetString(0), r.GetString(1), From<Dictionary<string, string>>(r.GetString(2)), r.GetInt32(3)), ("$v", visitor));
    }

    /// <summary>The partner's side: the same key a second time counts as a repeat, not as a second person.</summary>
    public void Receive(string visitor, string partner, string key, Dictionary<string, string> payload)
    {
        using var c = Open();
        Run(c, "INSERT INTO inbox VALUES ($v, $p, $k, $b, 1) ON CONFLICT DO UPDATE SET deliveries = deliveries + 1",
            ("$v", visitor), ("$p", partner), ("$k", key), ("$b", To(payload)));
    }

    public static string KeyOf(params string[] parts) =>
        Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(string.Join('\n', parts))))[..12].ToLowerInvariant();
}
