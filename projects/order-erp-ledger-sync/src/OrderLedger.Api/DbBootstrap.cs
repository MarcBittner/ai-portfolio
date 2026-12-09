using System.Reflection;
using System.Text.RegularExpressions;
using Microsoft.Data.SqlClient;

namespace OrderLedger.Api;

public static partial class DbBootstrap
{
    [GeneratedRegex(@"^\s*GO\s*$", RegexOptions.Multiline | RegexOptions.IgnoreCase)]
    private static partial Regex BatchSeparator();

    public static async Task Apply(string connectionString, CancellationToken ct = default)
    {
        await using var conn = await Connect(connectionString, ct);
        var asm = Assembly.GetExecutingAssembly();
        foreach (var name in asm.GetManifestResourceNames().Where(n => n.EndsWith(".sql", StringComparison.Ordinal)).OrderBy(n => n, StringComparer.Ordinal))
        {
            using var reader = new StreamReader(asm.GetManifestResourceStream(name)!);
            foreach (var batch in BatchSeparator().Split(await reader.ReadToEndAsync(ct)))
            {
                if (string.IsNullOrWhiteSpace(batch)) continue;
                await using var cmd = new SqlCommand(batch, conn) { CommandTimeout = 60 };
                await cmd.ExecuteNonQueryAsync(ct);
            }
        }
        await SqlStore.SeedCatalogIfEmpty(conn, ct);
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
