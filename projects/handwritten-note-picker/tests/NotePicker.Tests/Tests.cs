using System.Net.Http.Json;
using System.Text.Json;
using Microsoft.AspNetCore.Mvc.Testing;
using Microsoft.Data.SqlClient;
using NotePicker.Api;
using Xunit;

namespace NotePicker.Tests;

public class LetterTests
{
    private static readonly Account A = Seed.Accounts[0];

    [Fact]
    public void Every_template_passes_its_own_checks() =>
        Assert.All(Seed.Accounts, a => Assert.Empty(Letter.Check(a, Letter.Template(a))));

    [Theory]
    [InlineData("I can guarantee results.", "No offers we did not approve")]
    [InlineData("Take 30% off this week.", "No offers we did not approve")]
    [InlineData("I noticed you viewed our quote.", "Never reveal tracking")]
    [InlineData("We booked 400 jobs for others.", "No numbers that are not on file")]
    [InlineData("Say hi to [name].", "No blanks left")]
    [InlineData("I see you paused your campaigns.", "Reads like a note, not our records")]
    public void Risky_lines_are_stopped(string line, string rule) =>
        Assert.Contains(Letter.Check(A, Letter.Template(A) + "\n" + line), p => p.Rule == rule);

    [Fact]
    public void Too_long_or_wrong_name_is_stopped()
    {
        Assert.Contains(Letter.Check(A, Letter.Template(A) + new string('a', 420)), p => p.Rule == "Fits the card");
        Assert.Contains(Letter.Check(A, "Dear friend, hello. Alex"), p => p.Rule == "Right person");
    }
}

public class WeekTests
{
    [Fact]
    public async Task Blocked_accounts_are_never_picked()
    {
        var store = new MemoryStore();
        var ranked = await store.Rank();
        var blocked = await store.BlockedAccounts();
        Assert.Equal(5, blocked.Count);
        Assert.Empty(ranked.Select(r => r.Account.Id).Intersect(blocked.Select(b => b.Account.Id)));
        Assert.Equal(Seed.Accounts.Count, ranked.Count + blocked.Count);
    }

    [Fact]
    public async Task Capacity_is_respected_and_held_accounts_are_never_sent()
    {
        var store = new MemoryStore();
        var plan = Week.Plan(await store.Rank(), await store.BlockedAccounts(), 6, "2026-W50", new HashSet<int>());
        Assert.Equal(6, plan.Send.Count);
        Assert.All(plan.Send, p => Assert.False(Week.HeldOut(p.Id, "2026-W50")));
        Assert.All(plan.HoldBack, p => Assert.True(Week.HeldOut(p.Id, "2026-W50")));
    }

    [Fact]
    public async Task Passing_an_account_brings_up_the_next_one()
    {
        var store = new MemoryStore();
        var ranked = await store.Rank();
        var blocked = await store.BlockedAccounts();
        var first = Week.Plan(ranked, blocked, 6, "2026-W50", new HashSet<int>()).Send[0].Id;
        var after = Week.Plan(ranked, blocked, 6, "2026-W50", new HashSet<int> { first });
        Assert.DoesNotContain(after.Send, p => p.Id == first);
        Assert.Equal(6, after.Send.Count);
    }

    [Fact]
    public void Lift_is_called_proven_only_when_the_range_excludes_zero()
    {
        var results = Seed.History.Select(Lift.Measure).ToDictionary(r => r.Play);
        Assert.True(results["quote_stalled"].Low > 0);
        Assert.True(results["lapsed"].Low > 0);
        Assert.True(results["renewal_due"].Low < 0);
        Assert.StartsWith("No sign", results["quiet_deal"].Verdict);
    }
}

public class ApiTests(WebApplicationFactory<Program> factory) : IClassFixture<WebApplicationFactory<Program>>
{
    [Fact]
    public async Task Draft_then_approve_then_reject_a_risky_edit()
    {
        var client = factory.CreateClient();
        var draft = await (await client.PostAsync("/api/draft/1", null)).Content.ReadFromJsonAsync<JsonElement>();
        var text = draft.GetProperty("text").GetString()!;
        var ok = await (await client.PostAsJsonAsync("/api/approve/1", new { text })).Content.ReadFromJsonAsync<JsonElement>();
        Assert.True(ok.GetProperty("queued").GetBoolean());
        var bad = await (await client.PostAsJsonAsync("/api/approve/1", new { text = text + " It's free." })).Content.ReadFromJsonAsync<JsonElement>();
        Assert.False(bad.GetProperty("queued").GetBoolean());
    }

    [Fact]
    public async Task Opted_out_account_cannot_be_drafted_or_approved()
    {
        var client = factory.CreateClient();
        var id = Seed.Accounts.First(a => a.OptedOut).Id;
        Assert.Equal(409, (int)(await client.PostAsync($"/api/draft/{id}", null)).StatusCode);
        Assert.Equal(409, (int)(await client.PostAsJsonAsync($"/api/approve/{id}", new { text = "x" })).StatusCode);
    }
}

/// <summary>Runs when NOTEPICKER_SQL points at a SQL Server.</summary>
public class SqlTests
{
    private static readonly string? Server = Environment.GetEnvironmentVariable("NOTEPICKER_SQL");

    [SqlFact]
    public async Task Sql_server_ranks_and_blocks_exactly_like_the_memory_store()
    {
        var name = "notepicker_" + Guid.NewGuid().ToString("N")[..8];
        await using (var db = new SqlConnection(Server))
        {
            await db.OpenAsync();
            await new SqlCommand($"CREATE DATABASE {name}", db).ExecuteNonQueryAsync();
        }
        var cs = new SqlConnectionStringBuilder(Server) { InitialCatalog = name }.ConnectionString;
        await DbBootstrap.Apply(cs);
        await DbBootstrap.Apply(cs);
        IStore sql = new SqlStore(cs), memory = new MemoryStore();

        var expected = (await memory.Rank()).Select(r => (r.Account.Id, r.ExpectedAdded));
        var actual = (await sql.Rank()).Select(r => (r.Account.Id, r.ExpectedAdded));
        Assert.Equal(expected, actual);
        Assert.Equal(
            (await memory.BlockedAccounts()).Select(b => (b.Account.Id, b.Reason)),
            (await sql.BlockedAccounts()).Select(b => (b.Account.Id, b.Reason)));
        Assert.Equal(await memory.History(), await sql.History());
        Assert.Equal(await memory.Find(3), await sql.Find(3));
    }
}

public sealed class SqlFactAttribute : FactAttribute
{
    public SqlFactAttribute()
    {
        if (string.IsNullOrEmpty(Environment.GetEnvironmentVariable("NOTEPICKER_SQL"))) Skip = "NOTEPICKER_SQL not set";
    }
}
