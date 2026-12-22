using Npgsql;

namespace Migration;

public static class Database
{
    public static NpgsqlDataSource Open(string url)
    {
        if (!url.StartsWith("postgres")) return NpgsqlDataSource.Create(url);
        var uri = new Uri(url);
        var user = uri.UserInfo.Split(':', 2);
        return NpgsqlDataSource.Create(new NpgsqlConnectionStringBuilder
        {
            Host = uri.Host,
            Port = uri.Port > 0 ? uri.Port : 5432,
            Database = uri.AbsolutePath.TrimStart('/'),
            Username = Uri.UnescapeDataString(user[0]),
            Password = user.Length > 1 ? Uri.UnescapeDataString(user[1]) : null,
            MaxPoolSize = 8,
        }.ConnectionString);
    }
}
