using System.Text;
using System.Text.Json;
using Microsoft.Data.Sqlite;

namespace SliceCutover.Storage;

public sealed record LogEntry(int Partition, long Offset, CertChange Change);

/// <summary>
/// The part of a Kafka topic the relay depends on, kept on disk: append-only partitions chosen by key,
/// order within a partition, and a committed offset per topic for the one consumer group.
/// </summary>
public sealed class EventLog : IDisposable
{
    public const int Partitions = 3;
    readonly SqliteConnection _db;

    public EventLog(string file)
    {
        _db = Sql.Open(file);
        _db.Run("""
            CREATE TABLE IF NOT EXISTS entry(topic TEXT, part INTEGER, pos INTEGER, body TEXT NOT NULL, PRIMARY KEY(topic, part, pos));
            CREATE TABLE IF NOT EXISTS committed(topic TEXT, part INTEGER, next INTEGER NOT NULL, PRIMARY KEY(topic, part));
            """);
    }

    public static int PartitionOf(string key) => Encoding.UTF8.GetBytes(key).Aggregate(17, (h, b) => (h * 31 + b) & 0x7fffffff) % Partitions;

    public LogEntry Append(string topic, CertChange change)
    {
        var part = PartitionOf(change.Row.StudentId);
        // The committed offset outlives trimmed entries, so an offset is never used twice.
        var pos = _db.Read("""
            SELECT MAX(COALESCE((SELECT MAX(pos) + 1 FROM entry WHERE topic = $t AND part = $p), 0),
                       COALESCE((SELECT next FROM committed WHERE topic = $t AND part = $p), 0))
            """, r => r.GetInt64(0), ("$t", topic), ("$p", part)).Single();
        _db.Run("INSERT INTO entry VALUES($t, $p, $o, $b)", null, ("$t", topic), ("$p", part), ("$o", pos), ("$b", JsonSerializer.Serialize(change)));
        return new(part, pos, change);
    }

    public IReadOnlyList<LogEntry> Uncommitted(string topic) => _db.Read("""
        SELECT e.part, e.pos, e.body FROM entry e LEFT JOIN committed c ON c.topic = e.topic AND c.part = e.part
        WHERE e.topic = $t AND e.pos >= COALESCE(c.next, 0) ORDER BY e.part, e.pos
        """, r => new LogEntry(r.GetInt32(0), r.GetInt64(1), JsonSerializer.Deserialize<CertChange>(r.GetString(2))!), ("$t", topic));

    public void Commit(string topic, LogEntry entry) => _db.Run("""
        INSERT OR REPLACE INTO committed VALUES($t, $p, $n);
        DELETE FROM entry WHERE topic = $t AND part = $p AND pos < $n - 200;
        """, null, ("$t", topic), ("$p", entry.Partition), ("$n", entry.Offset + 1));

    public void Clear() => _db.Run("DELETE FROM entry; DELETE FROM committed;");

    public void Dispose() => _db.Dispose();
}
