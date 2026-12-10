using Microsoft.Data.Sqlite;

namespace ClassBooking.Api;

public record Reservation(long Id, string Member, string Status, bool Replayed);
public record Roster(int Capacity, int Confirmed, int Waitlisted, IReadOnlyList<Reservation> Reservations);

public sealed class KeyReusedException() : Exception("This idempotency key was already used for a different member.");

public sealed class BookingStore
{
    private readonly string _cs;

    public BookingStore(string path, int capacity)
    {
        _cs = new SqliteConnectionStringBuilder { DataSource = path, Pooling = false, DefaultTimeout = 15 }.ToString();
        using var db = Open();
        Run(db, null, "PRAGMA journal_mode=WAL");
        Run(db, null, "CREATE TABLE IF NOT EXISTS class_session(id INTEGER PRIMARY KEY, capacity INTEGER NOT NULL)");
        Run(db, null, """
            CREATE TABLE IF NOT EXISTS reservation(
              id INTEGER PRIMARY KEY AUTOINCREMENT, member TEXT NOT NULL, status TEXT NOT NULL,
              idempotency_key TEXT UNIQUE)
            """);
        Run(db, null, "INSERT OR IGNORE INTO class_session(id, capacity) VALUES (1, $c)", ("$c", capacity));
    }

    private SqliteConnection Open()
    {
        var db = new SqliteConnection(_cs);
        db.Open();
        return db;
    }

    private static SqliteCommand Command(SqliteConnection db, SqliteTransaction? tx, string sql, (string, object?)[] args)
    {
        var cmd = db.CreateCommand();
        cmd.Transaction = tx;
        cmd.CommandText = sql;
        foreach (var (name, value) in args) cmd.Parameters.AddWithValue(name, value ?? DBNull.Value);
        return cmd;
    }

    private static void Run(SqliteConnection db, SqliteTransaction? tx, string sql, params (string, object?)[] args)
    {
        using var cmd = Command(db, tx, sql, args);
        cmd.ExecuteNonQuery();
    }

    private static long Scalar(SqliteConnection db, SqliteTransaction? tx, string sql, params (string, object?)[] args)
    {
        using var cmd = Command(db, tx, sql, args);
        return Convert.ToInt64(cmd.ExecuteScalar() ?? 0L);
    }

    /// A null key models a client or server with no retry protection.
    public Reservation Reserve(string member, string? key)
    {
        using var db = Open();
        // The write lock is taken up front so two requests cannot both see the last seat as free.
        using var tx = db.BeginTransaction(deferred: false);
        if (key is not null)
        {
            using var find = Command(db, tx, "SELECT id, member, status FROM reservation WHERE idempotency_key = $k", [("$k", key)]);
            using var row = find.ExecuteReader();
            if (row.Read())
            {
                if (row.GetString(1) != member) throw new KeyReusedException();
                return new Reservation(row.GetInt64(0), member, row.GetString(2), Replayed: true);
            }
        }
        var capacity = Scalar(db, tx, "SELECT capacity FROM class_session WHERE id = 1");
        var taken = Scalar(db, tx, "SELECT COUNT(*) FROM reservation WHERE status = 'confirmed'");
        var status = taken < capacity ? "confirmed" : "waitlisted";
        Run(db, tx, "INSERT INTO reservation(member, status, idempotency_key) VALUES ($m, $s, $k)",
            ("$m", member), ("$s", status), ("$k", key));
        var id = Scalar(db, tx, "SELECT last_insert_rowid()");
        tx.Commit();
        return new Reservation(id, member, status, Replayed: false);
    }

    /// Returns the member promoted from the waitlist, if any.
    public string? Cancel(long id)
    {
        using var db = Open();
        using var tx = db.BeginTransaction(deferred: false);
        var wasConfirmed = Scalar(db, tx, "SELECT COUNT(*) FROM reservation WHERE id = $i AND status = 'confirmed'", ("$i", id)) == 1;
        Run(db, tx, "UPDATE reservation SET status = 'cancelled' WHERE id = $i", ("$i", id));
        string? promoted = null;
        if (wasConfirmed)
        {
            var next = Scalar(db, tx, "SELECT COALESCE(MIN(id), 0) FROM reservation WHERE status = 'waitlisted'");
            if (next > 0)
            {
                Run(db, tx, "UPDATE reservation SET status = 'confirmed' WHERE id = $i", ("$i", next));
                using var who = Command(db, tx, "SELECT member FROM reservation WHERE id = $i", [("$i", next)]);
                promoted = (string?)who.ExecuteScalar();
            }
        }
        tx.Commit();
        return promoted;
    }

    public Roster Roster()
    {
        using var db = Open();
        var capacity = (int)Scalar(db, null, "SELECT capacity FROM class_session WHERE id = 1");
        var list = new List<Reservation>();
        using var cmd = Command(db, null, "SELECT id, member, status FROM reservation WHERE status <> 'cancelled' ORDER BY id", []);
        using var r = cmd.ExecuteReader();
        while (r.Read()) list.Add(new Reservation(r.GetInt64(0), r.GetString(1), r.GetString(2), false));
        return new Roster(capacity, list.Count(x => x.Status == "confirmed"), list.Count(x => x.Status == "waitlisted"), list);
    }
}
