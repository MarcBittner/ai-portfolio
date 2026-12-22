using System.Data;
using System.Text.Json;
using System.Text.RegularExpressions;
using Microsoft.Data.SqlClient;
using ParityDesk.Api;
using Xunit;

public sealed class SqlFactAttribute : FactAttribute
{
    public SqlFactAttribute()
    {
        if (string.IsNullOrEmpty(Environment.GetEnvironmentVariable("PARITY_SQL")))
            Skip = "set PARITY_SQL to a SQL Server connection string (ci.sh does)";
    }
}

public sealed class SqlServerDb : IAsyncLifetime
{
    public string Connection { get; private set; } = "";
    string _master = "", _name = "";

    public async Task InitializeAsync()
    {
        _master = Environment.GetEnvironmentVariable("PARITY_SQL") ?? "";
        if (_master == "") return;
        _name = "ParityDesk_" + Guid.NewGuid().ToString("N")[..8];
        // SQL Server refuses CREATE DATABASE while the Agent service is still starting.
        using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(120));
        while (true)
        {
            try { await Run(_master, $"CREATE DATABASE {_name}"); break; }
            catch (SqlException) when (!deadline.IsCancellationRequested) { await Task.Delay(500); }
        }
        Connection = new SqlConnectionStringBuilder(_master) { InitialCatalog = _name }.ConnectionString;
        foreach (var script in SqlScripts.All)
            foreach (var batch in Regex.Split(script.Text, @"^GO\s*$", RegexOptions.Multiline))
                await Run(Connection, batch);
        foreach (var c in Spec.Claims)
            await Run(Connection, "INSERT dbo.Claim VALUES (@id, @t, @m, @w, @v, @p)",
                ("@id", c.Id), ("@t", c.Title), ("@m", c.Monthly), ("@w", c.WeeksLate), ("@v", c.Waiver), ("@p", c.Prior));
    }

    public Task DisposeAsync() => Task.CompletedTask;

    public static async Task<DataTable> Run(string connection, string sql, params (string, object)[] args)
    {
        await using var db = new SqlConnection(connection);
        await db.OpenAsync();
        await using var cmd = new SqlCommand(sql, db);
        foreach (var (k, v) in args) cmd.Parameters.AddWithValue(k, v);
        var table = new DataTable();
        await using var reader = await cmd.ExecuteReaderAsync();
        table.Load(reader);
        return table;
    }
}

public class SqlServerTests : IClassFixture<SqlServerDb>
{
    readonly SqlServerDb _db;
    public SqlServerTests(SqlServerDb db) => _db = db;

    Task<DataTable> Run(string sql, params (string, object)[] args) => SqlServerDb.Run(_db.Connection, sql, args);

    [SqlFact]
    public async Task Function_pays_what_the_legacy_form_pays()
    {
        var rows = (await Run("SELECT * FROM dbo.fn_ClaimOutcome()")).Rows.Cast<DataRow>().ToDictionary(r => (string)r["ClaimId"]);
        Assert.Equal(Spec.Claims.Length, rows.Count);
        foreach (var c in Spec.Claims)
        {
            var r = rows[c.Id];
            Assert.Equal(Legacy.Calc(c, Spec.Default),
                new Outcome((decimal)r["Reduction"], (decimal)r["Net"], (decimal)r["Recovery"], (decimal)r["Paid"]));
        }
    }

    [SqlFact]
    public async Task Parity_procedure_records_the_claims_the_port_gets_wrong()
    {
        async Task<string[]> Mismatched(params string[] fixes)
        {
            var json = JsonSerializer.Serialize(Spec.Parity(Spec.Default, fixes.ToHashSet()), new JsonSerializerOptions(JsonSerializerDefaults.Web));
            var t = await Run("EXEC dbo.usp_RunParity @Rows", ("@Rows", json));
            return t.Rows.Cast<DataRow>().Select(r => (string)r["ClaimId"]).ToArray();
        }

        Assert.Equal(new[] { "C-102", "C-103", "C-106", "C-107", "C-109" }, await Mismatched());
        Assert.Empty(await Mismatched("R1", "R2", "R3"));
        var runs = await Run("SELECT Claims, Mismatches FROM dbo.ParityRun ORDER BY RunId");
        Assert.Equal(new object[] { 10, 5 }, runs.Rows[0].ItemArray);
        Assert.Equal(new object[] { 10, 0 }, runs.Rows[1].ItemArray);
    }

    [SqlFact]
    public async Task Parity_procedure_rejects_text_that_is_not_json()
    {
        var e = await Assert.ThrowsAsync<SqlException>(() => Run("EXEC dbo.usp_RunParity @Rows", ("@Rows", "not json")));
        Assert.Equal(50001, e.Number);
    }

    [SqlFact]
    public async Task Agent_job_fills_the_expected_outcomes()
    {
        const string job = "ParityDesk nightly expected outcomes";
        using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(90));
        // The Agent service starts some seconds after the database engine.
        while (true)
        {
            try { await Run("EXEC msdb.dbo.sp_start_job @job_name = @j", ("@j", job)); break; }
            catch (SqlException) when (!deadline.IsCancellationRequested) { await Task.Delay(500); }
        }
        while ((int)(await Run("SELECT COUNT(*) FROM dbo.ExpectedOutcome")).Rows[0][0] < Spec.Claims.Length)
            await Task.Delay(500, deadline.Token);
    }
}
