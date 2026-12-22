using System.Text.Json;
using Microsoft.Data.Sqlite;
using RequestDesk.Api.Domain;

namespace RequestDesk.Api;

public sealed class Store : IDisposable
{
    private readonly SqliteConnection db;
    private readonly object gate = new();

    public Store(Func<DateOnly> today, string path = ":memory:")
    {
        Today = today;
        db = new SqliteConnection($"Data Source={path}");
        db.Open();
        Run("CREATE TABLE IF NOT EXISTS requests (id INTEGER PRIMARY KEY, body TEXT NOT NULL)");
        Reset();
    }

    public Func<DateOnly> Today { get; }

    public void Reset()
    {
        lock (gate)
        {
            Run("DELETE FROM requests");
            foreach (var r in Seed.Open(Today())) Save(r);
        }
    }

    public List<ServiceRequest> All()
    {
        lock (gate)
        {
            using var cmd = db.CreateCommand();
            cmd.CommandText = "SELECT body FROM requests ORDER BY id";
            using var rows = cmd.ExecuteReader();
            var all = new List<ServiceRequest>();
            while (rows.Read()) all.Add(JsonSerializer.Deserialize<ServiceRequest>(rows.GetString(0))!);
            return all;
        }
    }

    public ServiceRequest? Find(int id) => All().FirstOrDefault(r => r.Id == id);

    public ServiceRequest? Change(int id, Action<ServiceRequest> change)
    {
        lock (gate)
        {
            var r = Find(id);
            if (r is null) return null;
            change(r);
            Save(r);
            return r;
        }
    }

    private void Save(ServiceRequest r)
    {
        using var cmd = db.CreateCommand();
        cmd.CommandText = "INSERT INTO requests (id, body) VALUES ($id, $body) ON CONFLICT(id) DO UPDATE SET body = $body";
        cmd.Parameters.AddWithValue("$id", r.Id);
        cmd.Parameters.AddWithValue("$body", JsonSerializer.Serialize(r));
        cmd.ExecuteNonQuery();
    }

    private void Run(string sql)
    {
        using var cmd = db.CreateCommand();
        cmd.CommandText = sql;
        cmd.ExecuteNonQuery();
    }

    public void Dispose() => db.Dispose();
}
