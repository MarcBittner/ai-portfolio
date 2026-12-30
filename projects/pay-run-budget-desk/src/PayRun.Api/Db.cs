using SQLitePCL;

namespace PayRun;

public record Ran(List<string[]> Rows, long Work);

public sealed class Db : IDisposable
{
    private readonly sqlite3 db;

    public Db(string path, bool readOnly)
    {
        Batteries_V2.Init();
        var flags = readOnly ? raw.SQLITE_OPEN_READONLY : raw.SQLITE_OPEN_READWRITE | raw.SQLITE_OPEN_CREATE;
        Check(raw.sqlite3_open_v2(path, out db, flags, null));
    }

    public void Exec(string sql) => Check(raw.sqlite3_exec(db, sql));

    public Ran Query(string sql, params long[] args)
    {
        using var s = Prepare(sql);
        return Query(s, args);
    }

    public sqlite3_stmt Prepare(string sql)
    {
        Check(raw.sqlite3_prepare_v2(db, sql, out var s));
        return s;
    }

    // Work is SQLite's own count of virtual machine steps, so it does not depend on the server's speed.
    public Ran Query(sqlite3_stmt s, params long[] args)
    {
        raw.sqlite3_reset(s);
        for (var i = 0; i < args.Length; i++) Check(raw.sqlite3_bind_int64(s, i + 1, args[i]));
        var rows = new List<string[]>();
        int rc;
        while ((rc = raw.sqlite3_step(s)) == raw.SQLITE_ROW)
        {
            var row = new string[raw.sqlite3_column_count(s)];
            for (var i = 0; i < row.Length; i++) row[i] = raw.sqlite3_column_text(s, i).utf8_to_string() ?? "";
            rows.Add(row);
        }
        if (rc != raw.SQLITE_DONE) Check(rc);
        return new Ran(rows, raw.sqlite3_stmt_status(s, 4, 1));
    }

    public List<string> Plan(string sql, params long[] args) =>
        Query("EXPLAIN QUERY PLAN " + sql, args).Rows.Select(r => r[^1]).ToList();

    private void Check(int rc)
    {
        if (rc != raw.SQLITE_OK) throw new InvalidOperationException($"sqlite {rc}: {raw.sqlite3_errmsg(db).utf8_to_string()}");
    }

    public void Dispose() => db.Dispose();
}
