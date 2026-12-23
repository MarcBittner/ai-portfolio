using System.Reflection;
using Npgsql;

namespace SettlementDesk;

public static class Db
{
    public static string ConnectionString(string url)
    {
        if (!url.StartsWith("postgres", StringComparison.OrdinalIgnoreCase) || !url.Contains("://")) return url;
        var uri = new Uri(url);
        var user = uri.UserInfo.Split(':', 2);
        var socket = System.Web.HttpUtility.ParseQueryString(uri.Query)["host"];
        return new NpgsqlConnectionStringBuilder
        {
            Host = socket ?? uri.Host,
            Port = uri.Port > 0 ? uri.Port : 5432,
            Username = Uri.UnescapeDataString(user[0]),
            Password = user.Length > 1 ? Uri.UnescapeDataString(user[1]) : null,
            Database = uri.AbsolutePath.Trim('/'),
        }.ConnectionString;
    }

    public static string Script(string name)
    {
        var asm = Assembly.GetExecutingAssembly();
        using var s = asm.GetManifestResourceStream(asm.GetManifestResourceNames().Single(n => n.EndsWith(name)))!;
        using var r = new StreamReader(s);
        return r.ReadToEnd();
    }

    public static async Task<List<T>> Query<T>(this NpgsqlConnection c, string sql, Func<NpgsqlDataReader, T> map, params object[] args)
    {
        await using var cmd = Command(c, sql, args);
        await using var r = await cmd.ExecuteReaderAsync();
        var list = new List<T>();
        while (await r.ReadAsync()) list.Add(map(r));
        return list;
    }

    public static async Task<int> Exec(this NpgsqlConnection c, string sql, params object[] args)
    {
        await using var cmd = Command(c, sql, args);
        return await cmd.ExecuteNonQueryAsync();
    }

    static NpgsqlCommand Command(NpgsqlConnection c, string sql, object[] args)
    {
        var cmd = new NpgsqlCommand(sql, c);
        foreach (var a in args) cmd.Parameters.Add(new NpgsqlParameter { Value = a });
        return cmd;
    }
}
