using Microsoft.Data.Sqlite;

namespace SliceCutover.Storage;

static class Sql
{
    public static SqliteConnection Open(string file)
    {
        var db = new SqliteConnection(new SqliteConnectionStringBuilder { DataSource = file, Pooling = false }.ToString());
        try
        {
            db.Open();
            db.Run("PRAGMA journal_mode = WAL; PRAGMA synchronous = NORMAL;");
            return db;
        }
        catch
        {
            db.Dispose();
            throw;
        }
    }

    public static void Run(this SqliteConnection db, string sql, SqliteTransaction? tx = null, params (string Name, object Value)[] args)
    {
        using var command = db.CreateCommand();
        command.CommandText = sql;
        command.Transaction = tx;
        foreach (var (name, value) in args) command.Parameters.AddWithValue(name, value);
        command.ExecuteNonQuery();
    }

    public static List<T> Read<T>(this SqliteConnection db, string sql, Func<SqliteDataReader, T> map, params (string Name, object Value)[] args)
    {
        using var command = db.CreateCommand();
        command.CommandText = sql;
        foreach (var (name, value) in args) command.Parameters.AddWithValue(name, value);
        using var reader = command.ExecuteReader();
        var rows = new List<T>();
        while (reader.Read()) rows.Add(map(reader));
        return rows;
    }
}
