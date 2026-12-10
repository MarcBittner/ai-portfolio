using Microsoft.Data.SqlClient;
using Underwriting.Api;

namespace Underwriting.Tests;

public static class Sql
{
    public static string? Conn => Environment.GetEnvironmentVariable("UNDERWRITING_SQL") is { Length: > 0 } s ? s : null;

    // One probe and migration shared by all tests: an unreachable server fails the run in seconds, not 90 seconds per test.
    static readonly Lazy<Task> Ready = new(Prepare);

    public static Task EnsureReady() => Ready.Value;

    static async Task Prepare()
    {
        var connectionString = new SqlConnectionStringBuilder(Conn) { ConnectTimeout = 3 }.ConnectionString;
        var deadline = DateTime.UtcNow.AddSeconds(30);
        while (true)
        {
            try
            {
                await using var c = new SqlConnection(connectionString);
                await c.OpenAsync();
                break;
            }
            catch (SqlException e)
            {
                if (DateTime.UtcNow >= deadline) throw new InvalidOperationException("SQL Server at UNDERWRITING_SQL is not reachable", e);
                await Task.Delay(1000);
            }
        }
        await DbBootstrap.Apply(Conn!);
    }
}

/// <summary>Without UNDERWRITING_SQL the contract runs against the memory store; CI refuses that (see SqlGuardTests).</summary>
[Collection("sql")]
public sealed class SqlStoreTests : StoreContract
{
    protected override async Task<IUnderwritingStore> Create(int cap)
    {
        if (Sql.Conn is null) return new MemoryStore(cap);
        await Sql.EnsureReady();
        return new SqlStore(Sql.Conn, cap);
    }
}
