using Microsoft.Data.Sqlite;

namespace Gate.Api;

public record Entry(long Id, string At, string Model, double Cut, double Limit, string Action);

public sealed class ReleaseLog
{
    readonly string _connection;

    public ReleaseLog(string path)
    {
        _connection = $"Data Source={path}";
        Execute("CREATE TABLE IF NOT EXISTS release(id INTEGER PRIMARY KEY, visitor TEXT, at TEXT, model TEXT, cut REAL, lim REAL, action TEXT)");
    }

    SqliteConnection Open()
    {
        var db = new SqliteConnection(_connection);
        db.Open();
        return db;
    }

    void Execute(string sql, params (string, object)[] values)
    {
        using var db = Open();
        using var command = db.CreateCommand();
        command.CommandText = sql;
        foreach (var (name, value) in values) command.Parameters.AddWithValue(name, value);
        command.ExecuteNonQuery();
    }

    public void Add(string visitor, string model, double cut, double limit, string action)
    {
        Execute("INSERT INTO release(visitor,at,model,cut,lim,action) VALUES($v,$a,$m,$c,$l,$x)",
            ("$v", visitor), ("$a", DateTime.UtcNow.ToString("yyyy-MM-dd HH:mm 'UTC'")), ("$m", model), ("$c", cut), ("$l", limit), ("$x", action));
        Execute("DELETE FROM release WHERE id <= (SELECT MAX(id) FROM release) - 5000");
    }

    public List<Entry> List(string visitor)
    {
        using var db = Open();
        using var command = db.CreateCommand();
        command.CommandText = "SELECT id,at,model,cut,lim,action FROM release WHERE visitor=$v ORDER BY id DESC LIMIT 20";
        command.Parameters.AddWithValue("$v", visitor);
        using var read = command.ExecuteReader();
        var list = new List<Entry>();
        while (read.Read())
            list.Add(new(read.GetInt64(0), read.GetString(1), read.GetString(2), read.GetDouble(3), read.GetDouble(4), read.GetString(5)));
        return list;
    }

    public void RemoveLatest(string visitor) =>
        Execute("DELETE FROM release WHERE id = (SELECT MAX(id) FROM release WHERE visitor=$v)", ("$v", visitor));
}
