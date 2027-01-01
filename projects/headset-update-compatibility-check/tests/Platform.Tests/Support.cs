using System.Net.Http.Headers;
using System.Security.Cryptography;
using System.Text;
using Microsoft.Data.SqlClient;
using Platform.Api;
using Platform.Api.Data;

namespace Platform.Tests;

/// <summary>
/// A fresh database per test: SQLite, or a new database on the SQL Server named by TEST_SQLSERVER.
/// </summary>
public sealed class TestDatabase : IAsyncDisposable
{
    private static readonly string? Server = Environment.GetEnvironmentVariable("TEST_SQLSERVER") is { Length: > 0 } v ? v : null;
    private readonly string _name = "t" + Convert.ToHexStringLower(RandomNumberGenerator.GetBytes(6));

    // SQL Server locks its model database while it creates one, so tests create theirs one at a time.
    private static readonly SemaphoreSlim Creating = new(1);

    public Provider Provider => Server is null ? Provider.Sqlite : Provider.SqlServer;
    public string ConnectionString { get; private set; } = "";
    public string File => Path.Combine(Path.GetTempPath(), _name + ".db");

    public static async Task<TestDatabase> CreateAsync()
    {
        var db = new TestDatabase();
        if (Server is null)
        {
            db.ConnectionString = $"Data Source={db.File}";
            return db;
        }
        await Creating.WaitAsync();
        try
        {
            await new Database(Provider.SqlServer, Server).ExecuteAsync($"CREATE DATABASE {db._name}");
        }
        finally
        {
            Creating.Release();
        }
        db.ConnectionString = new SqlConnectionStringBuilder(Server) { InitialCatalog = db._name }.ConnectionString;
        return db;
    }

    public async ValueTask DisposeAsync()
    {
        if (Server is null)
        {
            Microsoft.Data.Sqlite.SqliteConnection.ClearAllPools();
            foreach (var f in new[] { File, File + "-wal", File + "-shm" }) System.IO.File.Delete(f);
            return;
        }
        SqlConnection.ClearAllPools();
        await new Database(Provider.SqlServer, Server).ExecuteAsync($"ALTER DATABASE {_name} SET SINGLE_USER WITH ROLLBACK IMMEDIATE; DROP DATABASE {_name}");
    }
}

public sealed class Running : IAsyncDisposable
{
    public required TestDatabase Db { get; init; }
    public required PlatformServer Server { get; init; }

    public static string Contracts => Path.Combine(AppContext.BaseDirectory, "contracts");

    public static async Task<Running> StartAsync()
    {
        var db = await TestDatabase.CreateAsync();
        var options = new ServerOptions(db.Provider, db.ConnectionString, "http://127.0.0.1:0", Contracts,
            Environment.GetEnvironmentVariable("OASDIFF") ?? "oasdiff");
        return new() { Db = db, Server = await PlatformServer.StartAsync(options) };
    }

    public HttpClient Client(string? token = null)
    {
        var http = new HttpClient { BaseAddress = new Uri(Server.Address) };
        if (token is not null) http.DefaultRequestHeaders.Authorization = new AuthenticationHeaderValue("Bearer", token);
        return http;
    }

    public async Task<string> NewSessionAsync()
    {
        var id = "class-" + Convert.ToHexStringLower(RandomNumberGenerator.GetBytes(6));
        await Server.Store.CreateSessionAsync(id);
        return id;
    }

    public async ValueTask DisposeAsync()
    {
        await Server.DisposeAsync();
        await Db.DisposeAsync();
    }
}

public static class Wire
{
    /// <summary>What the older headset app sends.</summary>
    public static StringContent Result(string id, int step = 1, int score = 2, string outcome = "correct") => new(
        $$"""{"resultId":"{{id}}","stepId":{{step}},"outcome":"{{outcome}}","score":{{score}},"secondsTaken":30,"recordedAt":"2027-01-01T10:00:00+00:00"}""",
        Encoding.UTF8, "application/json");

    public static string Path(string session) => $"/api/v1/sessions/{session}/results";
}
