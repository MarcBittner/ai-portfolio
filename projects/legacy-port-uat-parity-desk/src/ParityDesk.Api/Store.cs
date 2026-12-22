using Microsoft.Data.Sqlite;

namespace ParityDesk.Api;

public record LogEntry(long Id, string At, string Action, string Rule, string Text);

public record Table(string Name, string[] Columns, long Rows);

public sealed class Store
{
    readonly SqliteConnection _db;
    readonly object _gate = new();

    public Store()
    {
        _db = new SqliteConnection("Data Source=:memory:");
        _db.Open();
        Exec("create table rule_params (name text primary key, value text not null)");
        Exec("create table triage_log (id integer primary key autoincrement, client text not null, at text not null, action text not null, rule text not null, text text not null)");
        Exec("create index ix_log_client on triage_log (client, id)");
        foreach (var (k, v) in new[] { ("rate_per_week", "0.02"), ("max_weeks", "10"), ("recoup_cap", "0.25") })
            Exec("insert into rule_params values ($k, $v)", ("$k", k), ("$v", v));
    }

    void Exec(string sql, params (string, object)[] args)
    {
        using var cmd = _db.CreateCommand();
        cmd.CommandText = sql;
        foreach (var (k, v) in args) cmd.Parameters.AddWithValue(k, v);
        cmd.ExecuteNonQuery();
    }

    public Table[] Tables()
    {
        lock (_gate)
        {
            var names = Column("select name from sqlite_master where type = 'table' and name not like 'sqlite_%' order by name");
            return names.Select(n => new Table(n,
                Column($"select name || ' ' || type from pragma_table_info('{n}')").ToArray(),
                long.Parse(Column($"select count(*) from {n}")[0]))).ToArray();
        }
    }

    List<string> Column(string sql)
    {
        using var cmd = _db.CreateCommand();
        cmd.CommandText = sql;
        using var r = cmd.ExecuteReader();
        var list = new List<string>();
        while (r.Read()) list.Add(r.GetValue(0).ToString()!);
        return list;
    }

    public Params Params()
    {
        lock (_gate)
        {
            using var cmd = _db.CreateCommand();
            cmd.CommandText = "select name, value from rule_params";
            using var r = cmd.ExecuteReader();
            var d = new Dictionary<string, string>();
            while (r.Read()) d[r.GetString(0)] = r.GetString(1);
            return new Params(decimal.Parse(d["rate_per_week"], System.Globalization.CultureInfo.InvariantCulture), int.Parse(d["max_weeks"]), decimal.Parse(d["recoup_cap"], System.Globalization.CultureInfo.InvariantCulture));
        }
    }

    public void Add(string client, string action, string rule, string text = "")
    {
        lock (_gate)
        {
            Exec("delete from triage_log where at < $old", ("$old", DateTime.UtcNow.AddHours(-6).ToString("O")));
            Exec("delete from triage_log where client = $c and id not in (select id from triage_log where client = $c order by id desc limit 200)", ("$c", client));
            Exec("insert into triage_log (client, at, action, rule, text) values ($c, $a, $x, $r, $t)",
                ("$c", client), ("$a", DateTime.UtcNow.ToString("O")), ("$x", action), ("$r", rule), ("$t", text));
        }
    }

    public List<LogEntry> Log(string client)
    {
        lock (_gate)
        {
            using var cmd = _db.CreateCommand();
            cmd.CommandText = "select id, at, action, rule, text from triage_log where client = $c order by id";
            cmd.Parameters.AddWithValue("$c", client);
            using var r = cmd.ExecuteReader();
            var list = new List<LogEntry>();
            while (r.Read()) list.Add(new LogEntry(r.GetInt64(0), r.GetString(1), r.GetString(2), r.GetString(3), r.GetString(4)));
            return list;
        }
    }

    public HashSet<string> Fixes(string client)
    {
        var fixes = new HashSet<string>();
        foreach (var e in Log(client))
        {
            if (e.Action == "reset") fixes.Clear();
            else if (e.Action == "resolve") fixes.Add(e.Rule);
        }
        return fixes;
    }

    public Dictionary<string, List<string>> Notes(string client)
    {
        var notes = new Dictionary<string, List<string>>();
        foreach (var e in Log(client).Where(e => e.Action == "note"))
        {
            if (!notes.TryGetValue(e.Rule, out var l)) notes[e.Rule] = l = new List<string>();
            l.Add(e.Text);
        }
        return notes;
    }
}
