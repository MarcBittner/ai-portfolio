using System.Text.RegularExpressions;
using Microsoft.Data.SqlClient;
using Migration.Api;
using Xunit;
using Xunit.Abstractions;

namespace Migration.Tests;

/// <summary>Runs on a real SQL Server: set MIGRATION_SQL (ci.sh does).</summary>
public class SqlTests(ITestOutputHelper output)
{
    static string Script(string name) =>
        new StreamReader(typeof(Port).Assembly.GetManifestResourceStream("sql/" + name)!).ReadToEnd();

    [Fact]
    public async Task Tuned_query_returns_the_same_rows_with_fewer_reads()
    {
        var master = Environment.GetEnvironmentVariable("MIGRATION_SQL");
        if (string.IsNullOrEmpty(master)) return;
        var name = "Migration_" + Guid.NewGuid().ToString("N")[..8];
        await using (var setup = new SqlConnection(master))
        {
            await setup.OpenAsync();
            await new SqlCommand($"CREATE DATABASE {name}", setup).ExecuteNonQueryAsync();
        }
        await using var db = new SqlConnection(new SqlConnectionStringBuilder(master) { InitialCatalog = name }.ConnectionString);
        await db.OpenAsync();
        var reads = 0L;
        db.InfoMessage += (_, e) =>
        {
            foreach (Match m in Regex.Matches(e.Message, @"logical reads (\d+)")) reads += long.Parse(m.Groups[1].Value);
        };

        async Task<List<string>> Run(string sql)
        {
            await using var command = new SqlCommand(sql, db) { CommandTimeout = 120 };
            // A parameter wraps the batch in sp_executesql, which would undo the SET below.
            if (sql.Contains("@AsOf")) command.Parameters.AddWithValue("@AsOf", new DateTime(2026, 12, 1));
            await using var reader = await command.ExecuteReaderAsync();
            var rows = new List<string>();
            do
            {
                while (await reader.ReadAsync()) rows.Add($"{reader[0]}:{reader[1]}");
            } while (await reader.NextResultAsync());
            return rows;
        }

        await Run(Script("01_tables.sql"));
        await Run(Script("05_seed.sql"));
        await Run("SET STATISTICS IO ON");
        reads = 0;
        var before = await Run(Script("02_query_before.sql"));
        var readsBefore = reads;
        await Run(Script("03_indexes.sql"));
        reads = 0;
        var after = await Run(Script("04_query_after.sql"));
        output.WriteLine($"rows {before.Count}; logical reads before {readsBefore}, after {reads}");
        Console.WriteLine($"rows {before.Count}; logical reads before {readsBefore}, after {reads}");

        Assert.Equal(200, before.Count);
        Assert.Equal(before, after);
        Assert.True(reads < readsBefore / 2, $"before {readsBefore}, after {reads}");
    }
}
