using Microsoft.Data.Sqlite;

namespace Licence.Api;

public record Repeat(string Ref, int Times, int Licences, decimal Posted, decimal Collected);
public record Replay(bool Guarded, int Purchases, int Notices, int Licences, decimal Collected, decimal Posted, Repeat[] Repeats);

public static class Ledger
{
    public static Replay Run(bool guarded)
    {
        var purchases = Sales.All.Where(s => !s.Veteran).Take(60)
            .Select(s => (Ref: $"PAY-{1000 + s.Id}", Cents: (long)(LegacyFees.Price(s).Total * 100))).ToArray();
        // the processor resends when it gets no answer in time
        var notices = purchases.SelectMany((p, i) => Enumerable.Repeat(p, i % 10 == 9 ? 3 : i % 4 == 3 ? 2 : 1)).ToArray();

        var sql = Script();
        using var db = new SqliteConnection("Data Source=:memory:");
        db.Open();
        Execute(db, null, sql[0], "", 0);
        foreach (var (reference, cents) in notices)
        {
            using var tx = db.BeginTransaction();
            if (guarded && Execute(db, tx, sql[1], reference, cents) == 0) continue;
            Execute(db, tx, sql[2], reference, cents);
            tx.Commit();
        }

        var collected = purchases.Sum(p => p.Cents) / 100m;
        var posted = Scalar(db, "SELECT COALESCE(SUM(amount_cents),0) FROM ledger") / 100m;
        var licences = (int)Scalar(db, "SELECT COUNT(*) FROM licence");
        var repeats = notices.GroupBy(n => n.Ref).Where(g => g.Count() > 1).Select(g => new Repeat(
            g.Key, g.Count(),
            (int)Scalar(db, "SELECT COUNT(*) FROM licence WHERE processor_ref = $ref", g.Key),
            Scalar(db, "SELECT COALESCE(SUM(amount_cents),0) FROM ledger WHERE processor_ref = $ref", g.Key) / 100m,
            g.First().Cents / 100m)).ToArray();
        return new Replay(guarded, purchases.Length, notices.Length, licences, collected, posted, repeats);
    }

    // schema, guard, writes: the parts of ledger.sql as the page shows it
    static string[] Script()
    {
        using var reader = new StreamReader(typeof(Ledger).Assembly.GetManifestResourceStream("ledger.sql")!);
        var text = reader.ReadToEnd();
        var guard = text.IndexOf("-- guard", StringComparison.Ordinal);
        var then = text.IndexOf("-- then", StringComparison.Ordinal);
        return [text[..guard], text[guard..then], text[then..]];
    }

    static int Execute(SqliteConnection db, SqliteTransaction? tx, string sql, string reference, long cents)
    {
        using var command = db.CreateCommand();
        command.Transaction = tx;
        command.CommandText = sql;
        command.Parameters.AddWithValue("$ref", reference);
        command.Parameters.AddWithValue("$cents", cents);
        return command.ExecuteNonQuery();
    }

    static long Scalar(SqliteConnection db, string sql, string reference = "")
    {
        using var command = db.CreateCommand();
        command.CommandText = sql;
        command.Parameters.AddWithValue("$ref", reference);
        return (long)command.ExecuteScalar()!;
    }
}
