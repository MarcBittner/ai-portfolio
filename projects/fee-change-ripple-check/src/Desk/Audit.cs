using System.Security.Cryptography;
using System.Text;
using FeeChange.AccountService;
using FeeChange.Contracts;
using Npgsql;

namespace FeeChange.Desk;

public sealed record Check(string What, string Result, bool Ok);

public sealed record Proof(bool Closed, List<string> Rules, List<Check> Checks, DateTime At, string Fingerprint);

/// <summary>The evidence for audit point A-14, collected by trying to break the rule and rolling everything back.</summary>
public static class Audit
{
    public static async Task<bool> Installed(NpgsqlConnection db) => (await Rules(db)).Count == 2;

    private static async Task<List<string>> Rules(NpgsqlConnection db) =>
        await db.Query("""
            SELECT 'constraint ' || conname || ': ' || pg_get_constraintdef(oid) FROM pg_constraint
             WHERE conname = 'two_people' AND connamespace = current_schema()::regnamespace
            UNION ALL
            SELECT 'trigger ' || t.tgname || ' on fee_schedule: refuses a fee without an approved request'
              FROM pg_trigger t JOIN pg_class c ON c.oid = t.tgrelid
             WHERE t.tgname = 'fee_needs_approval' AND c.relnamespace = current_schema()::regnamespace
            """, r => r.GetString(0));

    /// <summary>Must be called inside a transaction: every attempt is undone.</summary>
    public static async Task<Proof> Check(NpgsqlConnection db)
    {
        var rules = await Rules(db);
        var installed = rules.Count == 2;
        var service = new ApprovalRule(installed);
        var checks = new List<Check>
        {
            await Attempt(db, "The service: you ask for a new fee and approve it yourself", refuse: true, async id =>
                await Accounts.Approve(db, service, id, "you")),
            await Attempt(db, "Straight into the database, past the service: the same person in both columns", refuse: true, async id =>
                await db.Run("INSERT INTO fee_change(new_fee_cents, requested_by, approved_by) VALUES (0, 'you', 'you')")),
            await Attempt(db, "Straight into the database: change the fee with no second person", refuse: true, async id =>
                await db.Run("UPDATE fee_schedule SET fee_cents = 0, change_id = $1", id)),
            await Attempt(db, "A second person approves your request", refuse: false, async id =>
                await Accounts.Approve(db, service, id, "a second person")),
        };
        var closed = installed && checks.All(c => c.Ok);
        var at = DateTime.UtcNow;
        var text = string.Join("\n", rules.Concat(checks.Select(c => $"{c.What}|{c.Result}|{c.Ok}")).Append(at.ToString("O")));
        var print = Convert.ToHexStringLower(SHA256.HashData(Encoding.UTF8.GetBytes(text)));
        return new(closed, rules, checks, at, print);
    }

    private static async Task<Check> Attempt(NpgsqlConnection db, string what, bool refuse, Func<int, Task> act)
    {
        await db.Run("SAVEPOINT attempt");
        string? refusal = null;
        try { await act(await Accounts.AskFeeChange(db, 900, "you")); }
        catch (InvalidOperationException e) { refusal = e.Message; }
        catch (PostgresException e) when (e.SqlState is PostgresErrorCodes.CheckViolation or PostgresErrorCodes.RaiseException)
        {
            refusal = e.SqlState == PostgresErrorCodes.CheckViolation
                ? "the database rule two_people was broken" : e.MessageText;
        }
        await db.Run("ROLLBACK TO SAVEPOINT attempt");
        return new(what, refusal is null ? "Accepted" : "Refused: " + refusal, (refusal is not null) == refuse);
    }
}
