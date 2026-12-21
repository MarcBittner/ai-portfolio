using Npgsql;

namespace GaDesk;

public sealed class Ledger
{
    readonly string? conn;

    public Ledger(string? databaseUrl)
    {
        conn = ToConnectionString(databaseUrl);
        if (conn is not null) Run("create table if not exists audit_log (id bigserial primary key, at timestamptz not null default now(), line text not null)");
    }

    public bool Enabled => conn is not null;

    public static string? ToConnectionString(string? url)
    {
        if (string.IsNullOrWhiteSpace(url)) return null;
        var u = new Uri(url);
        var info = u.UserInfo.Split(':', 2);
        return new NpgsqlConnectionStringBuilder
        {
            Host = u.Host,
            Port = u.Port > 0 ? u.Port : 5432,
            Username = Uri.UnescapeDataString(info[0]),
            Password = info.Length > 1 ? Uri.UnescapeDataString(info[1]) : null,
            Database = u.AbsolutePath.TrimStart('/'),
        }.ConnectionString;
    }

    void Run(string sql, string? line = null)
    {
        using var db = new NpgsqlConnection(conn);
        db.Open();
        using var cmd = new NpgsqlCommand(sql, db);
        if (line is not null) cmd.Parameters.AddWithValue("l", line);
        cmd.ExecuteNonQuery();
    }

    public void Append(string line)
    {
        if (conn is not null) Run("insert into audit_log (line) values (@l)", line);
    }

    public void Clear()
    {
        if (conn is not null) Run("truncate audit_log");
    }

    public List<string> Recent(int limit = 50)
    {
        var rows = new List<string>();
        if (conn is null) return rows;
        using var db = new NpgsqlConnection(conn);
        db.Open();
        using var cmd = new NpgsqlCommand("select line from (select id, line from audit_log order by id desc limit @n) t order by id", db);
        cmd.Parameters.AddWithValue("n", limit);
        using var rd = cmd.ExecuteReader();
        while (rd.Read()) rows.Add(rd.GetString(0));
        return rows;
    }
}
