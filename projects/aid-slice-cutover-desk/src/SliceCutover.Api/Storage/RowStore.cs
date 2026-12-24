using System.Globalization;
using System.Text.Json;
using Microsoft.Data.Sqlite;
using SliceCutover.Domain;

namespace SliceCutover.Storage;

public sealed record CertRow(string StudentId, string Campus, decimal Annual, string Status, decimal Credits, decimal Amount, string Note, long Version, string Writer)
{
    public static readonly IReadOnlyList<Db2Column> OldColumns =
        Db2.ParseColumns("annual DECIMAL(7,2), status CHAR(1), credits SMALLINT, amount DECIMAL(7,2), note CHAR(40)");

    public Dictionary<string, string> Values() => new()
    {
        ["annual"] = Money(Annual), ["status"] = Status, ["credits"] = Text(Credits), ["amount"] = Money(Amount), ["note"] = Note,
    };

    public IEnumerable<string> WhyNotInDb2()
    {
        var values = Values();
        return OldColumns.Select(c => Db2.WhyNotFit(c, values[c.Name])).OfType<string>();
    }

    static string Money(decimal v) => v.ToString("F2", CultureInfo.InvariantCulture);

    static string Text(decimal v) => v.ToString(CultureInfo.InvariantCulture);
}

/// <summary>A change carries the whole row, so a later one replaces an earlier one that never arrived.</summary>
public sealed record CertChange(string Id, CertRow Row, bool Overwrite);

public enum Applied { Written, Duplicate, Older, ChangedBehind, DoesNotFit }

/// <summary>
/// One of the two databases. They share no transaction: each saves a row and the change to send in one commit
/// of its own, and remembers which changes from the other side it has already applied.
/// </summary>
public abstract class RowStore : IDisposable
{
    protected readonly SqliteConnection Db;

    protected RowStore(string file, string tables)
    {
        Db = Sql.Open(file);
        Db.Run(tables + """
            CREATE TABLE IF NOT EXISTS outbox(seq INTEGER PRIMARY KEY AUTOINCREMENT, id TEXT NOT NULL, body TEXT NOT NULL, sent INTEGER NOT NULL DEFAULT 0);
            CREATE TABLE IF NOT EXISTS applied(id TEXT PRIMARY KEY);
            """);
    }

    public abstract IReadOnlyList<CertRow> All();

    protected abstract void Put(CertRow row, SqliteTransaction tx);

    /// <summary>True when the row is no longer what this application last wrote.</summary>
    public virtual bool Touched(CertRow row) => false;

    public CertRow? Find(string id) => All().FirstOrDefault(r => r.StudentId == id);

    public void Seed(IEnumerable<CertRow> rows)
    {
        using var tx = Db.BeginTransaction();
        foreach (var row in rows) Put(row, tx);
        tx.Commit();
    }

    public void Save(CertChange change)
    {
        using var tx = Db.BeginTransaction();
        Put(change.Row, tx);
        Db.Run("INSERT INTO outbox(id, body) VALUES($id, $body)", tx, ("$id", change.Id), ("$body", JsonSerializer.Serialize(change)));
        tx.Commit();
    }

    public Applied Apply(CertChange change)
    {
        if (Db.Read("SELECT 1 FROM applied WHERE id = $id", r => 1, ("$id", change.Id)).Count > 0) return Applied.Duplicate;
        var current = Find(change.Row.StudentId);
        if (current is not null && current.Version >= change.Row.Version) return Applied.Older;
        if (current is not null && !change.Overwrite && Touched(current)) return Applied.ChangedBehind;
        if (!Fits(change.Row)) return Applied.DoesNotFit;
        using var tx = Db.BeginTransaction();
        Put(change.Row, tx);
        Db.Run("INSERT INTO applied(id) VALUES($id)", tx, ("$id", change.Id));
        tx.Commit();
        return Applied.Written;
    }

    protected virtual bool Fits(CertRow row) => true;

    public IReadOnlyList<CertChange> Unsent()
        => Db.Read("SELECT body FROM outbox WHERE sent = 0 ORDER BY seq", r => JsonSerializer.Deserialize<CertChange>(r.GetString(0))!);

    public void MarkSent(string id) => Db.Run("""
        UPDATE outbox SET sent = 1 WHERE id = $id;
        DELETE FROM outbox WHERE sent = 1 AND seq < (SELECT MAX(seq) FROM outbox) - 500;
        DELETE FROM applied WHERE rowid < (SELECT MAX(rowid) FROM applied) - 1000;
        """, null, ("$id", id));

    public virtual void Clear() => Db.Run("DELETE FROM outbox; DELETE FROM applied;");

    public void Dispose() => Db.Dispose();
}

/// <summary>Stands in for the DB2 table: every value is stored as the bytes DB2 for z/OS would hold.</summary>
public sealed class OldStore(string file) : RowStore(file, """
    CREATE TABLE IF NOT EXISTS cert_term(student_id TEXT PRIMARY KEY, campus TEXT NOT NULL, annual BLOB NOT NULL, status BLOB NOT NULL,
      credits BLOB NOT NULL, amount BLOB NOT NULL, note BLOB NOT NULL, last_pgm TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS sync_state(student_id TEXT PRIMARY KEY, version INTEGER NOT NULL, bytes TEXT NOT NULL);
    """)
{
    const string Select = """
        SELECT t.student_id, t.campus, t.annual, t.status, t.credits, t.amount, t.note, s.version, t.last_pgm
        FROM cert_term t JOIN sync_state s USING(student_id)
        """;

    public override IReadOnlyList<CertRow> All() => Db.Read(Select + " ORDER BY t.student_id", r =>
    {
        string Value(int i) => Db2.Decode(CertRow.OldColumns[i], (byte[])r[i + 2]);
        decimal Money(int i) => Db2.Number(Value(i))!.Value;
        return new CertRow(r.GetString(0), r.GetString(1), Money(0), Value(1), Money(2), Money(3), Value(4), r.GetInt64(7), r.GetString(8));
    });

    protected override bool Fits(CertRow row) => !row.WhyNotInDb2().Any();

    // Old programs own the table layout, so version and last known bytes live in a table beside it.
    protected override void Put(CertRow row, SqliteTransaction tx)
    {
        PutTable(row, tx);
        Db.Run("INSERT OR REPLACE INTO sync_state VALUES($id, $v, $b)", tx, ("$id", row.StudentId), ("$v", row.Version), ("$b", Bytes(row)));
    }

    /// <summary>What an old batch job does: writes the table and tells nobody.</summary>
    public void WriteDirectly(CertRow row)
    {
        using var tx = Db.BeginTransaction();
        PutTable(row, tx);
        tx.Commit();
    }

    void PutTable(CertRow row, SqliteTransaction tx)
    {
        var values = row.Values();
        byte[] Encoded(int i) => Db2.Encode(CertRow.OldColumns[i], values[CertRow.OldColumns[i].Name]);
        Db.Run("INSERT OR REPLACE INTO cert_term VALUES($id, $campus, $a, $s, $c, $m, $n, $w)", tx, ("$id", row.StudentId), ("$campus", row.Campus),
            ("$a", Encoded(0)), ("$s", Encoded(1)), ("$c", Encoded(2)), ("$m", Encoded(3)), ("$n", Encoded(4)), ("$w", row.Writer));
    }

    public override bool Touched(CertRow row)
        => Db.Read("SELECT bytes FROM sync_state WHERE student_id = $id", r => r.GetString(0), ("$id", row.StudentId)).Single() != Bytes(row);

    public static string Bytes(CertRow row)
    {
        var values = row.Values();
        return string.Join(" ", CertRow.OldColumns.Select(c => Convert.ToHexString(Db2.Encode(c, values[c.Name]))));
    }

    public override void Clear()
    {
        base.Clear();
        Db.Run("DELETE FROM cert_term; DELETE FROM sync_state;");
    }
}

/// <summary>Stands in for the SQL Server database of the new service. It also holds who owns the slice.</summary>
public sealed class NewStore(string file) : RowStore(file, """
    CREATE TABLE IF NOT EXISTS certification(student_id TEXT PRIMARY KEY, body TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS setting(name TEXT PRIMARY KEY, value TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS comparison(seq INTEGER PRIMARY KEY AUTOINCREMENT, body TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS parked(id TEXT PRIMARY KEY, student_id TEXT NOT NULL, version INTEGER NOT NULL);
    CREATE TABLE IF NOT EXISTS journal(seq INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT NOT NULL, kind TEXT NOT NULL, text TEXT NOT NULL);
    """)
{
    public override IReadOnlyList<CertRow> All()
        => Db.Read("SELECT body FROM certification ORDER BY student_id", r => JsonSerializer.Deserialize<CertRow>(r.GetString(0))!);

    protected override void Put(CertRow row, SqliteTransaction tx)
        => Db.Run("INSERT OR REPLACE INTO certification VALUES($id, $b)", tx, ("$id", row.StudentId), ("$b", JsonSerializer.Serialize(row)));

    public string Get(string name, string fallback)
        => Db.Read("SELECT value FROM setting WHERE name = $n", r => r.GetString(0), ("$n", name)).FirstOrDefault() ?? fallback;

    public void Set(params (string Name, string Value)[] settings)
    {
        using var tx = Db.BeginTransaction();
        foreach (var (name, value) in settings) Db.Run("INSERT OR REPLACE INTO setting VALUES($n, $v)", tx, ("$n", name), ("$v", value));
        tx.Commit();
    }

    public IReadOnlyList<Comparison> Comparisons()
        => Db.Read("SELECT body FROM comparison ORDER BY seq", r => JsonSerializer.Deserialize<Comparison>(r.GetString(0))!);

    public void AddComparisons(IEnumerable<Comparison> items, bool replace)
    {
        using var tx = Db.BeginTransaction();
        if (replace) Db.Run("DELETE FROM comparison", tx);
        foreach (var item in items) Db.Run("INSERT INTO comparison(body) VALUES($b)", tx, ("$b", JsonSerializer.Serialize(item)));
        Db.Run("DELETE FROM comparison WHERE seq <= (SELECT MAX(seq) FROM comparison) - 500", tx);
        tx.Commit();
    }

    public void Park(CertChange change)
        => Db.Run("INSERT OR REPLACE INTO parked VALUES($i, $s, $v)", null, ("$i", change.Id), ("$s", change.Row.StudentId), ("$v", change.Row.Version));

    public void Unpark(string studentId, long upTo)
        => Db.Run("DELETE FROM parked WHERE student_id = $s AND version <= $v", null, ("$s", studentId), ("$v", upTo));

    public int ParkedCount() => Db.Read("SELECT COUNT(*) FROM parked", r => r.GetInt32(0)).Single();

    public void Log(string kind, string text) => Db.Run("""
        INSERT INTO journal(at, kind, text) VALUES($a, $k, $t);
        DELETE FROM journal WHERE seq <= (SELECT MAX(seq) FROM journal) - 200;
        """, null, ("$a", DateTime.UtcNow.ToString("O")), ("$k", kind), ("$t", text));

    public IReadOnlyList<JournalEntry> Journal()
        => Db.Read("SELECT seq, at, kind, text FROM journal ORDER BY seq DESC LIMIT 40", r => new JournalEntry(r.GetInt64(0), r.GetString(1), r.GetString(2), r.GetString(3)));

    public override void Clear()
    {
        base.Clear();
        Db.Run("DELETE FROM certification; DELETE FROM setting; DELETE FROM comparison; DELETE FROM parked; DELETE FROM journal;");
    }
}

public sealed record JournalEntry(long Seq, string At, string Kind, string Text);
