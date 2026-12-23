using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Microsoft.Data.Sqlite;

namespace FundAllocation;

public record Snapshot(FundData Fund, string CallId, Rules Rules, Line[] Lines);

public record PostedRecord(long Id, string CallId, decimal Total, string PostedAt, string Hash, string Previous, Snapshot Snapshot);

/// Posted runs are append only: the database itself refuses updates and deletes.
public sealed class Store : IDisposable
{
    static readonly JsonSerializerOptions Json = new(JsonSerializerDefaults.Web);
    readonly SqliteConnection db;

    public Store(string path)
    {
        db = new SqliteConnection($"Data Source={path};Pooling=False");
        db.Open();
        Run("""
            CREATE TABLE IF NOT EXISTS posted_run (
              id INTEGER PRIMARY KEY AUTOINCREMENT, call_id TEXT NOT NULL UNIQUE, total TEXT NOT NULL,
              posted_at TEXT NOT NULL, previous_hash TEXT NOT NULL, hash TEXT NOT NULL, snapshot TEXT NOT NULL);
            CREATE TRIGGER IF NOT EXISTS posted_run_no_update BEFORE UPDATE ON posted_run
              BEGIN SELECT RAISE(ABORT, 'posted runs are append only'); END;
            CREATE TRIGGER IF NOT EXISTS posted_run_no_delete BEFORE DELETE ON posted_run
              BEGIN SELECT RAISE(ABORT, 'posted runs are append only'); END;
            """);
    }

    public PostedRecord Post(Snapshot snapshot, DateTimeOffset at)
    {
        var previous = All().LastOrDefault()?.Hash ?? "start";
        var body = JsonSerializer.Serialize(snapshot, Json);
        var total = snapshot.Lines.Sum(l => l.Total).ToString(System.Globalization.CultureInfo.InvariantCulture);
        var when = at.ToString("u");
        Run("INSERT INTO posted_run (call_id,total,posted_at,previous_hash,hash,snapshot) VALUES ($c,$t,$a,$p,$h,$s)",
            ("$c", snapshot.CallId), ("$t", total), ("$a", when), ("$p", previous), ("$h", Hash(previous, body)), ("$s", body));
        return All().Last();
    }

    public PostedRecord[] All()
    {
        using var cmd = db.CreateCommand();
        cmd.CommandText = "SELECT id,call_id,total,posted_at,hash,previous_hash,snapshot FROM posted_run ORDER BY id";
        using var r = cmd.ExecuteReader();
        var list = new List<PostedRecord>();
        while (r.Read())
            list.Add(new(r.GetInt64(0), r.GetString(1), decimal.Parse(r.GetString(2), System.Globalization.CultureInfo.InvariantCulture),
                r.GetString(3), r.GetString(4), r.GetString(5), JsonSerializer.Deserialize<Snapshot>(r.GetString(6), Json)!));
        return [.. list];
    }

    /// Returns the database's refusal message.
    public string TryOverwrite(long id)
    {
        try { Run("UPDATE posted_run SET total='0' WHERE id=$i", ("$i", id)); }
        catch (SqliteException e) { return e.Message; }
        return "";
    }

    public static bool Verify(PostedRecord r) => r.Hash == Hash(r.Previous, JsonSerializer.Serialize(r.Snapshot, Json));

    static string Hash(string previous, string body) =>
        Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(previous + body))).ToLowerInvariant();

    void Run(string sql, params (string, object)[] args)
    {
        using var cmd = db.CreateCommand();
        cmd.CommandText = sql;
        foreach (var (name, value) in args) cmd.Parameters.AddWithValue(name, value);
        cmd.ExecuteNonQuery();
    }

    public void Dispose() => db.Dispose();
}
