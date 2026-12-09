using Microsoft.Data.SqlClient;
using OrderLedger.Api;
using Xunit;

namespace OrderLedger.Tests;

[Collection("sql")]
public class SqlServerGuardTests
{
    static async Task<SqlException> Refused(SqlConnection c, string sql)
    {
        await using var cmd = new SqlCommand(sql, c);
        return await Assert.ThrowsAsync<SqlException>(() => cmd.ExecuteNonQueryAsync());
    }

    static async Task Exec(SqlConnection c, string sql)
    {
        await using var cmd = new SqlCommand(sql, c);
        await cmd.ExecuteNonQueryAsync();
    }

    [Fact]
    public void Ci_runs_the_sql_server_tests_instead_of_silently_skipping_them()
    {
        if (Environment.GetEnvironmentVariable("CI") == "true") Assert.NotNull(Sql.Conn);
    }

    [Fact]
    public async Task The_database_refuses_unbalanced_journals_and_edits_to_posted_ones()
    {
        if (await Rig.SqlServer() is not { } rig) return;
        await rig.Place("g1", ("MERINO-TEE-L", 1));
        await rig.Processor.RunOnce();
        await using var c = new SqlConnection(Sql.Conn);
        await c.OpenAsync();

        Assert.Equal(50007, (await Refused(c, @"
INSERT dbo.ErpJournal (DocId, ExternalRef, PostedAt, EntryType) VALUES ('JE-BAD', 'ORD-77', SYSDATETIMEOFFSET(), 'Sale');
INSERT dbo.ErpJournalLines VALUES ('JE-BAD', 1, '1200', 100, 0), ('JE-BAD', 2, '4000', 0, 99);")).Number);
        Assert.Equal(50006, (await Refused(c, "UPDATE dbo.ErpJournalLines SET DebitCents = DebitCents")).Number);
        Assert.Equal(50006, (await Refused(c, "DELETE FROM dbo.ErpJournalLines")).Number);
        Assert.Equal(50006, (await Refused(c, "UPDATE dbo.ErpJournal SET PostedAt = SYSDATETIMEOFFSET()")).Number);
        Assert.Equal(50006, (await Refused(c, "INSERT dbo.ErpJournalLines VALUES ('JE-000001', 8, '1200', 5, 0), ('JE-000001', 9, '4000', 0, 5)")).Number);
        await rig.Store.Reset();
    }

    [Fact]
    public async Task An_execute_only_login_can_run_the_whole_order_flow_but_cannot_touch_tables()
    {
        if (await Rig.SqlServer() is null) return;
        await using var admin = new SqlConnection(Sql.Conn);
        await admin.OpenAsync();
        var script = await File.ReadAllTextAsync(Path.Combine(RepoRoot(), "deploy", "sql", "least-privilege.sql"));
        foreach (var batch in script.Split("\nGO", StringSplitOptions.RemoveEmptyEntries)) await Exec(admin, batch);
        const string password = "Test-Only-Passw0rd!";
        await Exec(admin, $@"
IF SUSER_ID('ol_least') IS NULL CREATE LOGIN ol_least WITH PASSWORD = '{password}';
IF DATABASE_PRINCIPAL_ID('ol_least') IS NULL CREATE USER ol_least FOR LOGIN ol_least;
ALTER ROLE order_ledger_app ADD MEMBER ol_least;");

        var store = new SqlStore(new SqlConnectionStringBuilder(Sql.Conn) { UserID = "ol_least", Password = password }.ConnectionString);
        var now = DateTimeOffset.UtcNow;
        var placed = await store.PlaceOrder("least", new PlaceOrderRequest("c", [new OrderLineIn("MERINO-TEE-L", 1)]), now);
        using var processor = new OutboxProcessor(store, store, TimeProvider.System, new SyncOptions());
        Assert.Equal(1, await processor.RunOnce());
        Assert.NotNull(await store.PostAdjustment(placed.Order.ExternalRef, 1, 0, now));
        Assert.Equal(2, (await store.Snapshot(10)).Journals.Count);

        await using var c = new SqlConnection(new SqlConnectionStringBuilder(Sql.Conn) { UserID = "ol_least", Password = password }.ConnectionString);
        await c.OpenAsync();
        Assert.Equal(229, (await Refused(c, "SELECT * FROM dbo.Orders")).Number);
        Assert.Equal(229, (await Refused(c, "EXEC dbo.usp_DemoRemoveJournals 'ORD-1'")).Number);
        Assert.Equal(229, (await Refused(c, "EXEC dbo.usp_DemoTamperJournal 'ORD-1', 1")).Number);
        Assert.Equal(229, (await Refused(c, "EXEC dbo.usp_Reset N'[]'")).Number);
        await new SqlStore(Sql.Conn!).Reset();
    }

    static string RepoRoot()
    {
        var dir = new DirectoryInfo(AppContext.BaseDirectory);
        while (dir is not null && !Directory.Exists(Path.Combine(dir.FullName, "deploy"))) dir = dir.Parent;
        return dir!.FullName;
    }
}
