using System.Text.Json;
using Npgsql;

namespace HindsightCheck;

/// <summary>
/// Keeps the Delta transaction log of the forecasts table. A commit is a database row first and a file second,
/// so a crash between the two is repaired by the next copy.
/// </summary>
public static class DeltaLog
{
    static readonly object[] Fields =
    [
        F("init_time", "timestamp"), F("lead_hours", "integer"), F("cell_id", "integer"), F("revision", "integer"),
        F("published_at", "timestamp"), F("received_at", "timestamp"), F(Variables.Wind, "float"), F(Variables.Temp, "float"),
    ];

    static object F(string name, string type) => new { name, type, nullable = true, metadata = new { } };
    static long Ms(DateTime t) => new DateTimeOffset(t).ToUnixTimeMilliseconds();

    public static IEnumerable<object> Header(DateTime at) =>
    [
        new { protocol = new { minReaderVersion = 1, minWriterVersion = 2 } },
        new
        {
            metaData = new
            {
                id = "5f0c6a4e-2d5b-4a53-9d55-0c1f7e8a1b20",
                format = new { provider = "parquet", options = new { } },
                schemaString = JsonSerializer.Serialize(new { type = "struct", fields = Fields }),
                partitionColumns = Array.Empty<string>(),
                configuration = new { },
                createdTime = Ms(at),
            },
        },
    ];

    public static object Add(string path, long size, DateTime at) =>
        new { add = new { path, partitionValues = new { }, size, modificationTime = Ms(at), dataChange = true } };

    public static object Remove(string path, DateTime at) =>
        new { remove = new { path, deletionTimestamp = Ms(at), dataChange = true } };

    public static async Task Append(NpgsqlConnection db, string operation, DateTime at, IEnumerable<object> actions)
    {
        var info = new { commitInfo = new { timestamp = Ms(at), operation } };
        var body = string.Join("\n", actions.Prepend(info).Select(a => JsonSerializer.Serialize(a))) + "\n";
        await db.Run("insert into lake_commit select coalesce(max(version) + 1, 0), $1 from lake_commit", body);
    }

    public static async Task Copy(NpgsqlDataSource source, Lake lake)
    {
        var dir = Path.Combine(lake.Table, "_delta_log");
        var have = Directory.EnumerateFiles(dir, "*.json").Count();
        await using var db = await source.OpenConnectionAsync();
        var missing = await db.List("select version, body from lake_commit where version >= $1 order by version",
            r => (Version: r.GetInt32(0), Body: r.GetString(1)), have);
        foreach (var (version, body) in missing)
        {
            var file = Path.Combine(dir, $"{version:D20}.json");
            var temp = file + "." + Guid.NewGuid().ToString("N");
            await File.WriteAllTextAsync(temp, body);
            File.Move(temp, file, true);
        }
    }
}

public static class Sql
{
    static NpgsqlCommand Command(NpgsqlConnection db, string sql, object?[] args)
    {
        var cmd = new NpgsqlCommand(sql, db);
        foreach (var a in args) cmd.Parameters.Add(new NpgsqlParameter { Value = a ?? DBNull.Value });
        return cmd;
    }

    public static async Task<int> Run(this NpgsqlConnection db, string sql, params object?[] args)
    {
        await using var cmd = Command(db, sql, args);
        return await cmd.ExecuteNonQueryAsync();
    }

    public static async Task<List<T>> List<T>(this NpgsqlConnection db, string sql, Func<NpgsqlDataReader, T> map, params object?[] args)
    {
        await using var cmd = Command(db, sql, args);
        await using var r = await cmd.ExecuteReaderAsync();
        var rows = new List<T>();
        while (await r.ReadAsync()) rows.Add(map(r));
        return rows;
    }

    public static async Task<T> One<T>(this NpgsqlConnection db, string sql, params object?[] args) =>
        (await db.List(sql, r => r.GetFieldValue<T>(0), args)).Single();
}
