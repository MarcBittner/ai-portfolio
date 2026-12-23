using Npgsql;

namespace CardCustody.Api;

public static class Db
{
    public static readonly SemaphoreSlim ResetGate = new(1, 1);

    /// <summary>Accepts an Npgsql connection string or a postgres:// URL.</summary>
    public static string ConnectionString(string value)
    {
        if (!value.StartsWith("postgres://") && !value.StartsWith("postgresql://")) return value;
        var uri = new Uri(value);
        var user = uri.UserInfo.Split(':', 2);
        var b = new NpgsqlConnectionStringBuilder
        {
            Host = uri.Host,
            Port = uri.Port > 0 ? uri.Port : 5432,
            Database = uri.AbsolutePath.TrimStart('/'),
            Username = Uri.UnescapeDataString(user[0]),
        };
        if (user.Length > 1) b.Password = Uri.UnescapeDataString(user[1]);
        return b.ConnectionString;
    }
}

public static class Csv
{
    public static string Cell(string? value)
    {
        var v = value ?? "";
        // Spreadsheets run cells that start with these as formulas.
        if (v.Length > 0 && "=+-@\t\r".Contains(v[0])) v = "'" + v;
        return v.IndexOfAny([',', '"', '\n', '\r']) < 0 ? v : "\"" + v.Replace("\"", "\"\"") + "\"";
    }
}
