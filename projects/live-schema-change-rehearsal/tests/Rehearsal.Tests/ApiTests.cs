using System.Net;
using System.Net.Http.Json;
using System.Text.Json;
using Microsoft.AspNetCore.Hosting;
using Microsoft.AspNetCore.Mvc.Testing;
using Microsoft.Extensions.DependencyInjection;
using Rehearsal.Api;

namespace Rehearsal.Tests;

[Collection("postgres")]
public class ApiTests(Server server)
{
    HttpClient Client(ScratchServer? scratch = null) => new WebApplicationFactory<Program>()
        .WithWebHostBuilder(b => b.ConfigureServices(s => s.AddSingleton(scratch ?? server.Scratch)))
        .CreateClient();

    static object Body(string id, object? options = null, string? migration = null)
    {
        var s = Samples.All.Single(s => s.Id == id);
        return new { release = migration is null ? s.Release : s.Release with { Migration = migration }, options = options ?? new { rows = s.Rows } };
    }

    static async Task<string> Error(HttpResponseMessage r) =>
        (await r.Content.ReadFromJsonAsync<JsonElement>()).GetProperty("error").GetString()!;

    [Fact]
    public async Task Two_visitors_at_once_get_their_own_answers()
    {
        var client = Client();
        var ids = new[] { "owner-rename", "closed-date", "owner-copy" };
        var answers = await Task.WhenAll(ids.Select(id => client.PostAsJsonAsync("/api/rehearse", Body(id))));
        var ships = await Task.WhenAll(answers.Select(async a => (await a.Content.ReadFromJsonAsync<JsonElement>()).GetProperty("ship").GetBoolean()));
        Assert.Equal([false, true, false], ships);
    }

    [Fact]
    public async Task A_visitor_who_waits_too_long_is_told_so()
    {
        var scratch = new ScratchServer(Server.Url, TimeSpan.FromMilliseconds(50));
        await using var held = await scratch.Open(default);
        var r = await Client(scratch).PostAsJsonAsync("/api/rehearse", Body("closed-date"));
        Assert.Equal(HttpStatusCode.TooManyRequests, r.StatusCode);
    }

    [Fact]
    public async Task Bad_input_is_a_422_that_says_what_to_change()
    {
        var client = Client();
        var r = await client.PostAsJsonAsync("/api/rehearse", Body("closed-date", migration: "GRANT ALL ON sites TO public;"));
        Assert.Equal(HttpStatusCode.UnprocessableEntity, r.StatusCode);
        Assert.Contains("GRANT", await Error(r));
        r = await client.PostAsJsonAsync("/api/rehearse", Body("closed-date", new { maxBlockSeconds = -1 }));
        Assert.Contains("Longest wait", await Error(r));
        r = await client.PostAsJsonAsync("/api/rehearse", new { });
        Assert.Contains("Send a release", await Error(r));
        r = await client.PostAsync("/api/rehearse", new StringContent("{", null, "application/json"));
        Assert.Equal(HttpStatusCode.BadRequest, r.StatusCode);
    }

    [Fact]
    public async Task A_missing_database_is_a_424_and_never_a_gateway_error()
    {
        var client = Client(new ScratchServer("postgres://nobody:x@127.0.0.1:1/none"));
        Assert.Equal((HttpStatusCode)424, (await client.PostAsJsonAsync("/api/rehearse", Body("closed-date"))).StatusCode);
        Assert.Equal(HttpStatusCode.ServiceUnavailable, (await client.GetAsync("/health")).StatusCode);
    }

    [Fact]
    public async Task The_export_leaves_out_the_history_row_and_every_transaction()
    {
        var r = await Client().PostAsJsonAsync("/api/ef-migration", new { migration = """
            -- phase: before rollout
            CREATE INDEX CONCURRENTLY "IX_a" ON a (b);
            INSERT INTO "__EFMigrationsHistory" VALUES ('x', 'y');
            -- phase: after rollout
            ALTER TABLE a DROP COLUMN c;
            """ });
        var code = await r.Content.ReadAsStringAsync();
        Assert.Contains("suppressTransaction: true", code);
        Assert.Contains("class ContractStep", code);
        Assert.Contains("later release", code);
        Assert.DoesNotContain("__EFMigrationsHistory", code);
    }
}
