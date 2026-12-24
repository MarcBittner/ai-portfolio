using System.Security.Cryptography;
using System.Text;
using Microsoft.Data.Sqlite;

namespace StatementDesk;

public record Entry(string Account, decimal Debit, decimal Credit);
public record Voucher(string Key, string Number, string Statement, string Step, string Currency, IReadOnlyList<Entry> Entries);
public record Receipt(string Number, bool AlreadyThere);

public class ReplyLost(string message) : Exception(message);
public class LedgerRefused(string message) : Exception(message);

/// <summary>
/// The general ledger. It has its own database file, so nothing can be committed here and in the desk together.
/// </summary>
public class HeadOffice(string path)
{
    readonly string source = new SqliteConnectionStringBuilder { DataSource = path }.ToString();

    SqliteConnection Open()
    {
        var c = new SqliteConnection(source);
        c.Open();
        return c;
    }

    public void Reset()
    {
        using var c = Open();
        c.Run("""
            DROP TABLE IF EXISTS entry; DROP TABLE IF EXISTS voucher;
            CREATE TABLE voucher(no INTEGER PRIMARY KEY, key TEXT NOT NULL UNIQUE, hash TEXT NOT NULL,
              statement TEXT NOT NULL, step TEXT NOT NULL, currency TEXT NOT NULL);
            CREATE TABLE entry(voucher INTEGER NOT NULL REFERENCES voucher(no), account TEXT NOT NULL, debit TEXT NOT NULL, credit TEXT NOT NULL);
            """);
    }

    /// <summary>Posts once per key. The same key with the same entries returns the first voucher, with other entries it is refused.</summary>
    public Receipt Post(string key, string statement, string step, string currency, IReadOnlyList<Entry> entries, string fault)
    {
        if (fault == "down") throw new ReplyLost("Head office did not answer");
        if (entries.Sum(e => e.Debit) != entries.Sum(e => e.Credit)) throw new LedgerRefused($"{key} does not balance");
        var hash = Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(string.Join("|", entries.Select(e => FormattableString.Invariant($"{e.Account}:{e.Debit:0.00}:{e.Credit:0.00}"))))));
        Receipt result;
        using (var c = Open())
        using (var tx = c.BeginTransaction())
        {
            var made = c.Run("INSERT INTO voucher(key,hash,statement,step,currency) VALUES($1,$2,$3,$4,$5) ON CONFLICT(key) DO NOTHING",
                key, hash, statement, step, currency) == 1;
            var row = c.Rows("SELECT no, hash FROM voucher WHERE key=$1", r => (No: r.GetInt64(0), Hash: r.GetString(1)), key).Single();
            if (row.Hash != hash) throw new LedgerRefused($"{key} is already posted with other amounts");
            if (made)
                foreach (var e in entries)
                    c.Run("INSERT INTO entry VALUES($1,$2,$3,$4)", row.No, e.Account, e.Debit.Text(), e.Credit.Text());
            tx.Commit();
            result = new($"V-{70000 + row.No}", !made);
        }
        if (fault == "reply-lost" && step == "invoice") throw new ReplyLost("The connection dropped before head office answered");
        return result;
    }

    public List<Voucher> Vouchers(string statement)
    {
        using var c = Open();
        return c.Rows("SELECT no, key, step, currency FROM voucher WHERE statement=$1 ORDER BY no",
                r => (No: r.GetInt64(0), Key: r.GetString(1), Step: r.GetString(2), Currency: r.GetString(3)), statement)
            .Select(v => new Voucher(v.Key, $"V-{70000 + v.No}", statement, v.Step, v.Currency,
                c.Rows("SELECT account, debit, credit FROM entry WHERE voucher=$1 ORDER BY rowid",
                    r => new Entry(r.GetString(0), r.GetString(1).Number(), r.GetString(2).Number()), v.No))).ToList();
    }
}
