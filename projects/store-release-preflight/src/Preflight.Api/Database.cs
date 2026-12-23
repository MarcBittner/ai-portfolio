using Microsoft.Data.Sqlite;

namespace Preflight;

public sealed class Database
{
    private readonly string _cs;
    private readonly object _gate = new();

    public Database(string path)
    {
        _cs = $"Data Source={path};Pooling=False";
        Reset();
    }

    public void Reset()
    {
        var s = Seed.Data();
        lock (_gate)
        {
            using var c = Open();
            Run(c, """
                DROP TABLE IF EXISTS devices; DROP TABLE IF EXISTS services; DROP TABLE IF EXISTS settings;
                CREATE TABLE devices(id TEXT PRIMARY KEY, store INTEGER, name TEXT, role TEXT, os_build INTEGER, edition TEXT, app TEXT, free_mb INTEGER);
                CREATE TABLE services(name TEXT PRIMARY KEY, version TEXT);
                CREATE TABLE settings(store INTEGER, key TEXT, PRIMARY KEY(store, key));
                """);
            foreach (var d in s.Devices)
                Run(c, "INSERT INTO devices VALUES($a,$b,$c,$d,$e,$f,$g,$h)", d.Id, d.Store, d.Name, d.Role.ToString(), d.OsBuild, d.Edition, d.AppVersion, d.FreeMb);
            foreach (var x in s.Services) Run(c, "INSERT INTO services VALUES($a,$b)", x.Name, x.Version);
            foreach (var st in s.Stores)
                foreach (var k in st.Settings) Run(c, "INSERT INTO settings VALUES($a,$b)", st.Number, k);
        }
    }

    public State Load()
    {
        var s = Seed.Data();
        lock (_gate)
        {
            using var c = Open();
            var devices = Query(c, "SELECT * FROM devices ORDER BY rowid", r => new Device(r.GetString(0), r.GetInt32(1), r.GetString(2),
                Enum.Parse<Role>(r.GetString(3)), r.GetInt32(4), r.GetString(5), r.GetString(6), r.GetInt32(7)));
            var services = Query(c, "SELECT name, version FROM services ORDER BY rowid", r => new Service(r.GetString(0), r.GetString(1)));
            var keys = Query(c, "SELECT store, key FROM settings", r => (Store: r.GetInt32(0), Key: r.GetString(1)));
            var stores = s.Stores.Select(x => x with { Settings = keys.Where(k => k.Store == x.Number).Select(k => k.Key).ToHashSet() }).ToArray();
            return s with { Devices = devices, Services = services, Stores = stores };
        }
    }

    public bool Upgrade(string service)
    {
        var need = Seed.Data().Release.Needs.FirstOrDefault(n => n.Service == service);
        if (need is null) return false;
        lock (_gate)
        {
            using var c = Open();
            var have = Query(c, "SELECT version FROM services WHERE name = $a", r => r.GetString(0), service).Single();
            if (!Rules.AtLeast(have, need.Minimum))
                Run(c, "UPDATE services SET version = $a WHERE name = $b", need.Minimum, service);
        }
        return true;
    }

    public bool AddSettings(int store)
    {
        var s = Seed.Data();
        if (s.Stores.All(x => x.Number != store)) return false;
        lock (_gate)
        {
            using var c = Open();
            foreach (var k in s.Release.Settings) Run(c, "INSERT OR IGNORE INTO settings VALUES($a,$b)", store, k.Key);
        }
        return true;
    }

    private SqliteConnection Open()
    {
        var c = new SqliteConnection(_cs);
        c.Open();
        return c;
    }

    private static SqliteCommand Command(SqliteConnection c, string sql, object[] args)
    {
        var cmd = c.CreateCommand();
        cmd.CommandText = sql;
        for (var i = 0; i < args.Length; i++) cmd.Parameters.AddWithValue("$" + (char)('a' + i), args[i]);
        return cmd;
    }

    private static void Run(SqliteConnection c, string sql, params object[] args)
    {
        using var cmd = Command(c, sql, args);
        cmd.ExecuteNonQuery();
    }

    private static T[] Query<T>(SqliteConnection c, string sql, Func<SqliteDataReader, T> map, params object[] args)
    {
        using var cmd = Command(c, sql, args);
        using var r = cmd.ExecuteReader();
        var list = new List<T>();
        while (r.Read()) list.Add(map(r));
        return [.. list];
    }
}
