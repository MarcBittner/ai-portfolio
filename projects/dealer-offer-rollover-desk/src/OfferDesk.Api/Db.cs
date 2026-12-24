using System.Data;
using System.Reflection;
using Dapper;
using Npgsql;

namespace OfferDesk;

public static class Db
{
    public static NpgsqlDataSource Open(string url)
    {
        SqlMapper.AddTypeHandler(new DateOnlyHandler());
        return NpgsqlDataSource.Create(ConnectionString(url));
    }

    static string ConnectionString(string url)
    {
        if (!url.StartsWith("postgres") || !url.Contains("://")) return url;
        var uri = new Uri(url);
        var user = uri.UserInfo.Split(':', 2);
        return new NpgsqlConnectionStringBuilder
        {
            Host = System.Web.HttpUtility.ParseQueryString(uri.Query)["host"] ?? uri.Host,
            Port = uri.Port > 0 ? uri.Port : 5432,
            Username = Uri.UnescapeDataString(user[0]),
            Password = user.Length > 1 ? Uri.UnescapeDataString(user[1]) : null,
            Database = uri.AbsolutePath.Trim('/'),
            MaxPoolSize = 15,
        }.ConnectionString;
    }

    public static string File(string name)
    {
        var asm = Assembly.GetExecutingAssembly();
        using var s = asm.GetManifestResourceStream(asm.GetManifestResourceNames().Single(n => n.EndsWith(name)))!;
        using var r = new StreamReader(s);
        return r.ReadToEnd();
    }

    sealed class DateOnlyHandler : SqlMapper.TypeHandler<DateOnly>
    {
        public override void SetValue(IDbDataParameter p, DateOnly value) { p.DbType = DbType.Date; p.Value = value; }
        public override DateOnly Parse(object value) => value is DateOnly d ? d : DateOnly.FromDateTime((DateTime)value);
    }
}
