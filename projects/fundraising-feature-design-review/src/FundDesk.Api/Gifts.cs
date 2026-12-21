using Microsoft.Data.Sqlite;

namespace FundDesk.Api;

public record Gift(long Id, string Donor, long Cents, string Key, bool Replayed);
public record Installment(int Number, string Due, long Cents);
public class KeyReusedException(string key) : Exception($"Key {key} was already used for a different gift");

public class GiftStore
{
    private readonly string _cs;

    public GiftStore(string path)
    {
        _cs = $"Data Source={path};Pooling=False";
        using var c = Open();
        Exec(c, "CREATE TABLE gift(id INTEGER PRIMARY KEY, donor TEXT NOT NULL, cents INTEGER NOT NULL CHECK(cents > 0), key TEXT)");
        Exec(c, "CREATE UNIQUE INDEX gift_key ON gift(key) WHERE key IS NOT NULL");
    }

    private SqliteConnection Open()
    {
        var c = new SqliteConnection(_cs);
        c.Open();
        Exec(c, "PRAGMA busy_timeout=5000");
        return c;
    }

    private static void Exec(SqliteConnection c, string sql, params (string, object?)[] args)
    {
        using var cmd = c.CreateCommand();
        cmd.CommandText = sql;
        foreach (var (n, v) in args) cmd.Parameters.AddWithValue(n, v ?? DBNull.Value);
        cmd.ExecuteNonQuery();
    }

    public Gift Give(string donor, long cents, string? key)
    {
        using var c = Open();
        Exec(c, "BEGIN IMMEDIATE");
        try
        {
            if (key is not null)
            {
                using var q = c.CreateCommand();
                q.CommandText = "SELECT id, donor, cents FROM gift WHERE key=$k";
                q.Parameters.AddWithValue("$k", key);
                using var r = q.ExecuteReader();
                if (r.Read())
                {
                    var same = r.GetString(1) == donor && r.GetInt64(2) == cents;
                    var id = r.GetInt64(0);
                    r.Close();
                    Exec(c, "COMMIT");
                    if (!same) throw new KeyReusedException(key);
                    return new Gift(id, donor, cents, key, true);
                }
            }
            Exec(c, "INSERT INTO gift(donor, cents, key) VALUES($d,$c,$k)", ("$d", donor), ("$c", cents), ("$k", key));
            using var idq = c.CreateCommand();
            idq.CommandText = "SELECT last_insert_rowid()";
            var newId = (long)idq.ExecuteScalar()!;
            Exec(c, "COMMIT");
            return new Gift(newId, donor, cents, key ?? "", false);
        }
        catch (KeyReusedException) { throw; }
        catch { Exec(c, "ROLLBACK"); throw; }
    }

    public (int Count, long Cents) Totals()
    {
        using var c = Open();
        using var q = c.CreateCommand();
        q.CommandText = "SELECT COUNT(*), COALESCE(SUM(cents),0) FROM gift";
        using var r = q.ExecuteReader();
        r.Read();
        return (r.GetInt32(0), r.GetInt64(1));
    }

    public static List<Installment> Schedule(long totalCents, int count, DateOnly first)
    {
        if (totalCents <= 0 || count < 1) throw new ArgumentException("Pledge needs a positive amount and at least one installment");
        var each = totalCents / count;
        var extra = (int)(totalCents % count);
        return Enumerable.Range(0, count)
            .Select(i => new Installment(i + 1, first.AddMonths(i).ToString("yyyy-MM-dd"), each + (i < extra ? 1 : 0)))
            .ToList();
    }
}
