using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Microsoft.Data.Sqlite;

namespace CaseService;

public sealed record Reply(int Status, string Body, long? Version = null, bool Replayed = false);

public sealed class Store
{
    public static readonly JsonSerializerOptions Json = new(JsonSerializerDefaults.Web);
    private readonly string _cs;

    public Store(string path)
    {
        foreach (var f in new[] { path, path + "-wal", path + "-shm" }) File.Delete(f);
        _cs = $"Data Source={path};Default Timeout=15";
        using var db = Open();
        Exec(db, null, "PRAGMA journal_mode=WAL");
        Exec(db, null, """
            CREATE TABLE cases(id TEXT PRIMARY KEY, legacy_id INTEGER UNIQUE NOT NULL, client TEXT, program TEXT, balance REAL,
              stage TEXT, assignee TEXT, poa INTEGER, financials INTEGER, unfiled INTEGER, version INTEGER NOT NULL);
            CREATE TABLE activities(id INTEGER PRIMARY KEY, case_id TEXT, at TEXT, actor TEXT, type TEXT, summary TEXT, external_id TEXT UNIQUE);
            CREATE TABLE idempotency(actor TEXT, key TEXT, request_hash TEXT, status INTEGER, body TEXT, PRIMARY KEY(actor, key));
            CREATE TABLE outbox(id INTEGER PRIMARY KEY, case_id TEXT, recipient TEXT, message TEXT, status TEXT,
              attempts INTEGER, failures_left INTEGER, next_at INTEGER, last_error TEXT);
            CREATE TABLE audit(id INTEGER PRIMARY KEY, at TEXT, actor TEXT, action TEXT, case_id TEXT, outcome TEXT, detail TEXT, trace_id TEXT);
            CREATE TRIGGER audit_no_update BEFORE UPDATE ON audit BEGIN SELECT RAISE(ABORT, 'audit is append only'); END;
            CREATE TRIGGER audit_no_delete BEFORE DELETE ON audit WHEN (SELECT COUNT(*) FROM cases) > 0 BEGIN SELECT RAISE(ABORT, 'audit is append only'); END;
            """);
        Seed();
    }

    public SqliteConnection Open()
    {
        var db = new SqliteConnection(_cs);
        db.Open();
        return db;
    }

    public static int Exec(SqliteConnection db, SqliteTransaction? tx, string sql, params object?[] args)
    {
        using var cmd = Command(db, tx, sql, args);
        return cmd.ExecuteNonQuery();
    }

    public static List<Dictionary<string, object?>> Query(SqliteConnection db, SqliteTransaction? tx, string sql, params object?[] args)
    {
        using var cmd = Command(db, tx, sql, args);
        using var r = cmd.ExecuteReader();
        var rows = new List<Dictionary<string, object?>>();
        while (r.Read())
            rows.Add(Enumerable.Range(0, r.FieldCount).ToDictionary(r.GetName, i => r.IsDBNull(i) ? null : r.GetValue(i)));
        return rows;
    }

    // Positional arguments bind to $0, $1, ...
    private static SqliteCommand Command(SqliteConnection db, SqliteTransaction? tx, string sql, object?[] args)
    {
        var cmd = db.CreateCommand();
        cmd.Transaction = tx;
        cmd.CommandText = sql;
        for (var i = 0; i < args.Length; i++) cmd.Parameters.AddWithValue("$" + i, args[i] ?? DBNull.Value);
        return cmd;
    }

    public void Seed()
    {
        using var db = Open();
        using var tx = db.BeginTransaction();
        Exec(db, tx, "DELETE FROM cases");
        foreach (var t in new[] { "activities", "idempotency", "outbox", "audit" }) Exec(db, tx, $"DELETE FROM {t}");
        (string Id, long Legacy, string Client, string Program, double Owed, string Stage, string Who, int Poa, int Fin, int Unfiled)[] rows =
        [
            ("CRM-1001", 48213, "Marisol Vega", "Offer in compromise", 46800, "Intake", "rivera", 0, 0, 0),
            ("CRM-1002", 48377, "Dwight Harlan", "Installment agreement", 18250, "Investigation", "rivera", 1, 0, 0),
            ("CRM-1003", 47902, "Priya Natarajan", "Penalty abatement", 7340, "Filing", "rivera", 1, 1, 0),
            ("CRM-1004", 46118, "Tobias Lindqvist", "Offer in compromise", 91500, "Investigation", "okafor", 1, 1, 2),
            ("CRM-1005", 45730, "Renee Castellano", "Currently not collectible", 23900, "IRS review", "okafor", 1, 1, 0),
        ];
        foreach (var r in rows)
            Exec(db, tx, "INSERT INTO cases VALUES($0,$1,$2,$3,$4,$5,$6,$7,$8,$9,1)",
                r.Id, r.Legacy, r.Client, r.Program, r.Owed, r.Stage, r.Who, r.Poa, r.Fin, r.Unfiled);
        tx.Commit();
    }

    public static CaseRecord Map(Dictionary<string, object?> r) => new(
        (string)r["id"]!, (long)r["legacy_id"]!, (string)r["client"]!, (string)r["program"]!, Convert.ToDecimal(r["balance"]),
        (string)r["stage"]!, (string)r["assignee"]!, (long)r["poa"]! == 1, (long)r["financials"]! == 1,
        Convert.ToInt32(r["unfiled"]), (long)r["version"]!);

    // A key is a new CRM id or the legacy CaseID it replaced.
    public static CaseRecord Find(SqliteConnection db, SqliteTransaction? tx, string key)
    {
        var rows = long.TryParse(key, out var legacy)
            ? Query(db, tx, "SELECT * FROM cases WHERE legacy_id=$0", legacy)
            : Query(db, tx, "SELECT * FROM cases WHERE id=$0 COLLATE NOCASE", key);
        return rows.Count == 1 ? Map(rows[0]) : throw new ApiError(404, "CASE_NOT_FOUND", $"No case has the CRM id or legacy CaseID {key}.");
    }

    public static void Audit(SqliteConnection db, SqliteTransaction? tx, string actor, string action, string? caseId, string outcome, string detail, string traceId) =>
        Exec(db, tx, "INSERT INTO audit(at,actor,action,case_id,outcome,detail,trace_id) VALUES($0,$1,$2,$3,$4,$5,$6)",
            Now(), actor, action, caseId, outcome, detail, traceId);

    public static string Now() => DateTime.UtcNow.ToString("o");

    public static string Hash(string s) => Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(s)));

    // The key lookup, the change, its audit row and the stored answer share one transaction.
    public Reply Once(User user, string key, string fingerprint, string action, string traceId,
        Func<SqliteConnection, SqliteTransaction, Reply> work)
    {
        using var db = Open();
        using var tx = db.BeginTransaction(deferred: false);
        var seen = Query(db, tx, "SELECT request_hash, status, body FROM idempotency WHERE actor=$0 AND key=$1", user.Id, key);
        if (seen.Count == 1)
        {
            if ((string)seen[0]["request_hash"]! != Hash(fingerprint))
                throw new ApiError(422, "IDEMPOTENCY_KEY_REUSED", "This Idempotency-Key was already used for a different request.");
            Audit(db, tx, user.Id, action, null, "replayed", $"Repeat of key {key}: stored answer returned, nothing changed.", traceId);
            tx.Commit();
            return new Reply((int)(long)seen[0]["status"]!, (string)seen[0]["body"]!, Replayed: true);
        }
        var reply = work(db, tx);
        Exec(db, tx, "INSERT INTO idempotency VALUES($0,$1,$2,$3,$4)", user.Id, key, Hash(fingerprint), reply.Status, reply.Body);
        tx.Commit();
        return reply;
    }
}
