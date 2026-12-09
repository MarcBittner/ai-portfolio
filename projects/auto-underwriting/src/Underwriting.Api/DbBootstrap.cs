using System.Reflection;
using System.Text.RegularExpressions;
using Microsoft.Data.SqlClient;

namespace Underwriting.Api;

/// <summary>Creates or upgrades schema uw and seeds missing rule sets. Safe to run on every start.</summary>
public static partial class DbBootstrap
{
    [GeneratedRegex(@"^\s*GO\s*$", RegexOptions.Multiline | RegexOptions.IgnoreCase)]
    private static partial Regex BatchSeparator();

    public static async Task Apply(string connectionString, CancellationToken ct = default)
    {
        await using var conn = await Connect(connectionString, ct);
        // Instances starting together would otherwise race on CREATE. Released when the connection closes or is reset.
        await Run(conn, "DECLARE @r int; EXEC @r = sys.sp_getapplock @Resource = N'uw.migrate', @LockMode = 'Exclusive', @LockOwner = 'Session', @LockTimeout = 60000; IF @r < 0 THROW 51002, N'busy|Another instance is still migrating', 1;", ct);
        try
        {
            var asm = Assembly.GetExecutingAssembly();
            foreach (var name in asm.GetManifestResourceNames().Where(n => n.EndsWith(".sql", StringComparison.Ordinal)).Order(StringComparer.Ordinal))
            {
                using var reader = new StreamReader(asm.GetManifestResourceStream(name)!);
                foreach (var batch in BatchSeparator().Split(await reader.ReadToEndAsync(ct)))
                    if (!string.IsNullOrWhiteSpace(batch))
                        await Run(conn, batch, ct);
            }
            foreach (var ruleSet in SeedRuleSets.All)
                await SqlStore.SeedRuleSet(conn, ruleSet, ct);
        }
        finally
        {
            if (conn.State == System.Data.ConnectionState.Open)
                await Run(conn, "EXEC sys.sp_releaseapplock @Resource = N'uw.migrate', @LockOwner = 'Session';", CancellationToken.None);
        }
    }

    static async Task Run(SqlConnection conn, string sql, CancellationToken ct)
    {
        await using var cmd = new SqlCommand(sql, conn) { CommandTimeout = 90 };
        await cmd.ExecuteNonQueryAsync(ct);
    }

    /// <summary>A database container or a paused cloud database can take a while to accept connections.</summary>
    static async Task<SqlConnection> Connect(string connectionString, CancellationToken ct)
    {
        var deadline = DateTime.UtcNow.AddSeconds(90);
        while (true)
        {
            var conn = new SqlConnection(connectionString);
            try
            {
                await conn.OpenAsync(ct);
                return conn;
            }
            catch (SqlException) when (DateTime.UtcNow < deadline)
            {
                await conn.DisposeAsync();
                await Task.Delay(2000, ct);
            }
        }
    }
}
