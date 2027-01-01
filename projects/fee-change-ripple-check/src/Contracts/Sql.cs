using Npgsql;

namespace FeeChange.Contracts;

public static class Sql
{
    public static async Task Run(this NpgsqlConnection db, string sql, params object?[] args)
    {
        await using var cmd = Command(db, sql, args);
        await cmd.ExecuteNonQueryAsync();
    }

    public static async Task<List<T>> Query<T>(
        this NpgsqlConnection db, string sql, Func<NpgsqlDataReader, T> map, params object?[] args)
    {
        await using var cmd = Command(db, sql, args);
        await using var reader = await cmd.ExecuteReaderAsync();
        var rows = new List<T>();
        while (await reader.ReadAsync()) rows.Add(map(reader));
        return rows;
    }

    private static NpgsqlCommand Command(NpgsqlConnection db, string sql, object?[] args)
    {
        var cmd = new NpgsqlCommand(sql, db);
        foreach (var a in args) cmd.Parameters.Add(new NpgsqlParameter { Value = a ?? DBNull.Value });
        return cmd;
    }
}
