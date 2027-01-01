using FeeChange.AccountService;
using FeeChange.Contracts;
using Npgsql;

namespace FeeChange.Desk;

public sealed class Database
{
    private readonly NpgsqlDataSource source;

    public Database(string url)
    {
        var uri = new Uri(url);
        var user = uri.UserInfo.Split(':', 2);
        var query = System.Web.HttpUtility.ParseQueryString(uri.Query);
        source = NpgsqlDataSource.Create(new NpgsqlConnectionStringBuilder
        {
            Host = query["host"] ?? uri.Host,
            Port = uri.Port > 0 ? uri.Port : 5432,
            Username = Uri.UnescapeDataString(user[0]),
            Password = user.Length > 1 ? Uri.UnescapeDataString(user[1]) : null,
            Database = uri.AbsolutePath.TrimStart('/'),
            MaxPoolSize = 6,
        }.ConnectionString);
    }

    public ValueTask<NpgsqlConnection> Connect() => source.OpenConnectionAsync();

    /// <summary>A fresh copy of the running system that is thrown away: everything happens in one transaction.</summary>
    public async Task<Scratch> Scratch()
    {
        var db = await Connect();
        var tx = await db.BeginTransactionAsync();
        var work = new Scratch(db, tx);
        await work.Fresh();
        return work;
    }
}

public sealed class Scratch(NpgsqlConnection db, NpgsqlTransaction tx) : IAsyncDisposable
{
    public NpgsqlConnection Db => db;

    public async Task<string> Fresh()
    {
        var schema = "s_" + Guid.NewGuid().ToString("N");
        await db.Run($"CREATE SCHEMA {schema}; SET LOCAL search_path TO {schema}");
        await Accounts.Create(db);
        return schema;
    }

    public async ValueTask DisposeAsync()
    {
        await tx.RollbackAsync();
        await tx.DisposeAsync();
        await db.DisposeAsync();
    }
}
