using Microsoft.Data.Sqlite;

namespace SprintPlanner;

public sealed class Store
{
    readonly string _cs;
    public readonly object Gate = new();

    public Store(string path)
    {
        _cs = new SqliteConnectionStringBuilder { DataSource = path, Pooling = false }.ToString();
        Run("""
            CREATE TABLE IF NOT EXISTS people(id TEXT PRIMARY KEY, name TEXT NOT NULL, team TEXT NOT NULL,
              days INTEGER NOT NULL CHECK(days BETWEEN 0 AND 10));
            CREATE TABLE IF NOT EXISTS objectives(id TEXT PRIMARY KEY, name TEXT NOT NULL, target_sprint INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS items(id TEXT PRIMARY KEY, title TEXT NOT NULL,
              objective TEXT NOT NULL REFERENCES objectives(id), team TEXT NOT NULL, points INTEGER NOT NULL,
              rank INTEGER NOT NULL, depends_on TEXT REFERENCES items(id), blocker TEXT, blocked_until INTEGER NOT NULL,
              done INTEGER NOT NULL, in_sprint INTEGER NOT NULL, assignee TEXT REFERENCES people(id));
            """);
        Reset();
    }

    SqliteConnection Open()
    {
        var c = new SqliteConnection(_cs);
        c.Open();
        return c;
    }

    void Run(string sql, params (string Name, object? Value)[] args)
    {
        using var c = Open();
        using var cmd = c.CreateCommand();
        cmd.CommandText = sql;
        foreach (var (n, v) in args) cmd.Parameters.AddWithValue(n, v ?? DBNull.Value);
        cmd.ExecuteNonQuery();
    }

    List<T> Query<T>(string sql, Func<SqliteDataReader, T> map)
    {
        using var c = Open();
        using var cmd = c.CreateCommand();
        cmd.CommandText = sql;
        using var r = cmd.ExecuteReader();
        var rows = new List<T>();
        while (r.Read()) rows.Add(map(r));
        return rows;
    }

    static string? Text(SqliteDataReader r, int i) => r.IsDBNull(i) ? null : r.GetString(i);

    public List<Person> People() => Query("SELECT id,name,team,days FROM people ORDER BY rowid",
        r => new Person(r.GetString(0), r.GetString(1), r.GetString(2), r.GetInt32(3)));

    public List<Objective> Objectives() => Query("SELECT id,name,target_sprint FROM objectives ORDER BY rowid",
        r => new Objective(r.GetString(0), r.GetString(1), r.GetInt32(2)));

    public List<Item> Items() => Query(
        "SELECT id,title,objective,team,points,rank,depends_on,blocker,blocked_until,done,in_sprint,assignee FROM items ORDER BY rank",
        r => new Item(r.GetString(0), r.GetString(1), r.GetString(2), r.GetString(3), r.GetInt32(4), r.GetInt32(5),
            Text(r, 6), Text(r, 7), r.GetInt32(8), r.GetBoolean(9), r.GetBoolean(10), Text(r, 11)));

    public void Commit(string id, bool inSprint, string? assignee) =>
        Run("UPDATE items SET in_sprint=$s, assignee=$a WHERE id=$id", ("$s", inSprint), ("$a", assignee), ("$id", id));

    public void SetRank(string id, int rank) => Run("UPDATE items SET rank=$r WHERE id=$id", ("$r", rank), ("$id", id));

    public void SetDays(string id, int days) => Run("UPDATE people SET days=$d WHERE id=$id", ("$d", days), ("$id", id));

    public void Apply(Draft draft)
    {
        Run("UPDATE items SET in_sprint=0, assignee=NULL WHERE done=0");
        foreach (var (id, who) in draft.Picked) Commit(id, true, who);
    }

    public void Reset()
    {
        Run("DELETE FROM items; DELETE FROM objectives; DELETE FROM people;");
        foreach (var p in Seed.People)
            Run("INSERT INTO people VALUES($i,$n,$t,$d)", ("$i", p.Id), ("$n", p.Name), ("$t", p.Team), ("$d", p.Days));
        foreach (var o in Seed.Objectives)
            Run("INSERT INTO objectives VALUES($i,$n,$t)", ("$i", o.Id), ("$n", o.Name), ("$t", o.TargetSprint));
        // Seed lists every item after the one it depends on, so the foreign key holds row by row.
        foreach (var i in Seed.Items)
            Run("INSERT INTO items VALUES($i,$t,$o,$tm,$p,$r,$dep,$b,$bu,$d,$s,$a)", ("$i", i.Id), ("$t", i.Title),
                ("$o", i.Objective), ("$tm", i.Team), ("$p", i.Points), ("$r", i.Rank), ("$dep", i.DependsOn),
                ("$b", i.Blocker), ("$bu", i.BlockedUntil), ("$d", i.Done), ("$s", i.InSprint), ("$a", i.Assignee));
    }
}
