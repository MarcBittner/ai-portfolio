using System.Diagnostics;
using System.Text;
using System.Text.RegularExpressions;
using Microsoft.Data.SqlClient;
using OrderLedger.Api;
using Xunit;

namespace OrderLedger.Tests;

[Collection("sql")]
public class PerfTests
{
    const int Rows = 200_000;
    const string Claim = "SELECT TOP (10) OrderId FROM dbo.Outbox WHERE Status IN ('Pending','InFlight') AND DueAt <= @Now ORDER BY DueAt, OrderId";

    static async Task Exec(SqlConnection c, string sql)
    {
        await using var cmd = new SqlCommand(sql, c) { CommandTimeout = 300 };
        await cmd.ExecuteNonQueryAsync();
    }

    static async Task<(long Reads, double Ms, string Plan)> Measure(SqlConnection c)
    {
        var now = new DateTimeOffset(2026, 12, 9, 12, 0, 0, TimeSpan.Zero);
        long reads = 0;
        void Info(object _, SqlInfoMessageEventArgs e)
        {
            foreach (Match m in Regex.Matches(e.Message, @"Table 'Outbox'.*?logical reads (\d+)")) reads += long.Parse(m.Groups[1].Value);
        }

        string plan;
        await Exec(c, "SET SHOWPLAN_XML ON");
        await using (var p = new SqlCommand(Claim.Replace("@Now", "'2026-12-09T12:00:00+00:00'"), c))
        {
            plan = string.Join(" > ", Regex.Matches((string)(await p.ExecuteScalarAsync())!, "PhysicalOp=\"([^\"]+)\"").Select(m => m.Groups[1].Value).Distinct());
        }
        await Exec(c, "SET SHOWPLAN_XML OFF");

        c.InfoMessage += Info;
        await Exec(c, "SET STATISTICS IO ON");
        await using (var q = new SqlCommand(Claim, c)) { q.Parameters.AddWithValue("@Now", now); await q.ExecuteNonQueryAsync(); }
        await Exec(c, "SET STATISTICS IO OFF");
        c.InfoMessage -= Info;

        var sw = Stopwatch.StartNew();
        for (var i = 0; i < 50; i++)
        {
            await using var q = new SqlCommand(Claim, c);
            q.Parameters.AddWithValue("@Now", now);
            await using var r = await q.ExecuteReaderAsync();
            while (await r.ReadAsync()) { }
        }
        return (reads, sw.Elapsed.TotalMilliseconds / 50, plan);
    }

    [Fact]
    public async Task Filtered_index_cuts_the_outbox_claim_query_from_a_scan_to_a_seek()
    {
        if (Sql.Conn is null) return;
        await Sql.EnsureReachable();
        await DbBootstrap.Apply(Sql.Conn);
        await new SqlStore(Sql.Conn).Reset();
        await using var c = new SqlConnection(Sql.Conn);
        await c.OpenAsync();

        await Exec(c, "DROP INDEX IF EXISTS IX_Outbox_Due ON dbo.Outbox");
        await Exec(c, $@"
INSERT dbo.Orders (IdempotencyKey, CustomerRef, SubtotalCents, TaxCents, CreatedAt)
SELECT TOP ({Rows}) 'perf-' + CAST(ROW_NUMBER() OVER (ORDER BY (SELECT NULL)) AS varchar(10)), 'perf', 10000, 825, '2026-12-01'
FROM sys.all_objects a CROSS JOIN sys.all_objects b CROSS JOIN sys.all_objects c2");
        await Exec(c, $@"
INSERT dbo.Outbox (OrderId, Status, Attempts, DueAt, ErpDocId)
SELECT Id, CASE WHEN Id > {Rows - 40} THEN 'Pending' ELSE 'Posted' END, 0, DATEADD(SECOND, Id, '2026-12-01'),
       CASE WHEN Id > {Rows - 40} THEN NULL ELSE 'JE-PERF' END FROM dbo.Orders");
        await Exec(c, "UPDATE STATISTICS dbo.Outbox WITH FULLSCAN");

        var before = await Measure(c);
        await Exec(c, "CREATE NONCLUSTERED INDEX IX_Outbox_Due ON dbo.Outbox (DueAt, OrderId) WHERE Status IN ('Pending','InFlight')");
        await Exec(c, "UPDATE STATISTICS dbo.Outbox WITH FULLSCAN");
        var after = await Measure(c);

        var md = new StringBuilder()
            .AppendLine($"Outbox claim query over {Rows:N0} outbox rows, 40 of them pending (SQL Server 2022)")
            .AppendLine()
            .AppendLine("| | logical reads | avg ms (50 runs) | plan operators |")
            .AppendLine("|---|---:|---:|---|")
            .AppendLine($"| no index | {before.Reads:N0} | {before.Ms:F2} | {before.Plan} |")
            .AppendLine($"| filtered index IX_Outbox_Due | {after.Reads:N0} | {after.Ms:F2} | {after.Plan} |")
            .ToString();
        await File.WriteAllTextAsync("perf-results.md", md);
        Console.WriteLine(md);
        if (Environment.GetEnvironmentVariable("GITHUB_STEP_SUMMARY") is { Length: > 0 } f) await File.AppendAllTextAsync(f, md);

        await new SqlStore(Sql.Conn).Reset();
        Assert.True(before.Reads > 100 * Math.Max(after.Reads, 1), md);
        Assert.Contains("Seek", after.Plan);
    }
}
