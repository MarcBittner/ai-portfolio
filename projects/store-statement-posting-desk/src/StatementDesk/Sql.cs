using System.Globalization;
using Microsoft.Data.Sqlite;

namespace StatementDesk;

static class Sql
{
    static SqliteCommand Command(SqliteConnection c, string sql, object?[] args)
    {
        var cmd = c.CreateCommand();
        cmd.CommandText = sql;
        for (var i = 0; i < args.Length; i++) cmd.Parameters.AddWithValue($"${i + 1}", args[i] ?? DBNull.Value);
        return cmd;
    }

    public static int Run(this SqliteConnection c, string sql, params object?[] args)
    {
        using var cmd = Command(c, sql, args);
        return cmd.ExecuteNonQuery();
    }

    public static List<T> Rows<T>(this SqliteConnection c, string sql, Func<SqliteDataReader, T> read, params object?[] args)
    {
        using var cmd = Command(c, sql, args);
        using var r = cmd.ExecuteReader();
        var list = new List<T>();
        while (r.Read()) list.Add(read(r));
        return list;
    }

    public static string Text(this decimal value) => value.ToString(CultureInfo.InvariantCulture);
    public static decimal Number(this string text) => decimal.Parse(text, CultureInfo.InvariantCulture);
}
