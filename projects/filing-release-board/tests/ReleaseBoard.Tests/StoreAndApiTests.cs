using System.Net;
using System.Net.Http.Json;
using Microsoft.AspNetCore.Mvc.Testing;
using Microsoft.Data.SqlClient;
using ReleaseBoard;
using Xunit;

public class ApiTests(WebApplicationFactory<Program> factory) : IClassFixture<WebApplicationFactory<Program>>
{
    [Fact]
    public async Task The_server_enforces_roles_and_the_release_check()
    {
        var client = factory.CreateClient();
        Assert.Equal(HttpStatusCode.OK, (await client.GetAsync("/health")).StatusCode);
        Assert.Equal(HttpStatusCode.NotFound, (await client.GetAsync("/api/teams/nobody/board")).StatusCode);

        var asDeveloper = await client.PatchAsJsonAsync("/api/teams/filings/release", new { qaDays = 30 });
        Assert.Equal(HttpStatusCode.Forbidden, asDeveloper.StatusCode);

        client.DefaultRequestHeaders.Add("X-Role", "manager");
        var go = await client.PostAsJsonAsync("/api/teams/filings/decision", new { call = "go" });
        Assert.Equal(HttpStatusCode.Conflict, go.StatusCode);
        Assert.Contains("D-42", await go.Content.ReadAsStringAsync());
    }
}

public class StoreTests
{
    static readonly string? Sql = Environment.GetEnvironmentVariable("BOARD_SQL");

    static IEnumerable<IBoardStore> Stores() =>
        Sql is null ? [new MemoryStore()] : [new MemoryStore(), new SqlStore(Sql)];

    [Fact]
    public void Every_store_keeps_changes_per_team()
    {
        foreach (var store in Stores())
        {
            store.Reset("filings");
            store.Reset("bureau");
            store.Update("filings", b => Actions.Move(b, Actions.Manager, "F-102", -1));
            Assert.Equal("F-102", store.Get("filings").Items[0].Id);
            Assert.Equal("B-201", store.Get("bureau").Items[0].Id);
            Assert.Equal(["sql", "api"], store.Get("filings").Developers.Single(d => d.Id == "tomas").Skills);
            var decided = store.Update("bureau", b => Actions.Decide(b, Actions.Manager, "no-go", "import is failing", DateTimeOffset.UtcNow));
            Assert.Equal("import is failing", store.Get("bureau").Decision!.Note);
            Assert.Equal(decided.Decision, store.Get("bureau").Decision);
        }
    }

    [Fact]
    public void Sql_server_row_security_hides_and_blocks_other_teams()
    {
        if (Sql is null) return;
        var store = new SqlStore(Sql);
        store.Reset("filings");
        store.Reset("bureau");

        using var c = store.Open("bureau");
        using var count = new SqlCommand("SELECT COUNT(*) FROM rb.work_items WHERE team_id = 'filings'", c);
        Assert.Equal(0, (int)count.ExecuteScalar());
        using var write = new SqlCommand("INSERT rb.areas VALUES ('filings', 'intruder', 'x')", c);
        Assert.Throws<SqlException>(() => write.ExecuteNonQuery());
    }
}
