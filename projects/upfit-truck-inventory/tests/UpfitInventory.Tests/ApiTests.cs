using System.Net;
using System.Net.Http.Json;
using System.Text.Json.Nodes;
using Microsoft.AspNetCore.Hosting;
using Microsoft.AspNetCore.Mvc.Testing;
using UpfitInventory.Api;

namespace UpfitInventory.Tests;

public abstract class ApiTests : IAsyncLifetime
{
    private readonly WebApplicationFactory<Program> factory;
    private readonly HttpClient http;

    private string Store { get; }

    protected ApiTests(string connection)
    {
        Store = connection.Length == 0 ? "memory" : "sqlserver";
        factory = new WebApplicationFactory<Program>().WithWebHostBuilder(b =>
        {
            b.UseSetting("SQLSERVER_CONNECTION", connection);
            b.UseSetting("LLM_GATEWAY_URL", "");
        });
        http = factory.CreateClient();
    }

    public async Task InitializeAsync() => (await http.PostAsync("/api/v1/reset", null)).EnsureSuccessStatusCode();

    public async Task DisposeAsync() => await factory.DisposeAsync();

    private Task<HttpResponseMessage> Reserve(string buyer, int version = 1) =>
        http.PostAsJsonAsync("/api/v1/trucks/NL-4501/reservations", new { buyer, expectedVersion = version });

    private async Task<string> Send(string id, string stock, int sequence, string body = "SVC-108")
    {
        var response = await http.PostAsJsonAsync("/api/v1/upfitter-events",
            new { eventId = id, stock, sequence, stage = Stages.Ready, bodyCode = body });
        response.EnsureSuccessStatusCode();
        return (await response.Content.ReadFromJsonAsync<FeedEntry>())!.Outcome;
    }

    private Task<SearchResult?> Find() =>
        http.GetFromJsonAsync<SearchResult>("/api/v1/search?bodyType=Service%20body&minPayloadLb=4000");

    [Fact]
    public async Task The_store_under_test_is_the_one_asked_for() =>
        Assert.Equal(Store, (await http.GetFromJsonAsync<JsonObject>("/health"))!["store"]!.GetValue<string>());

    [Fact]
    public async Task Only_one_of_many_simultaneous_buyers_gets_the_truck()
    {
        var replies = await Task.WhenAll(Enumerable.Range(1, 8).Select(i => Reserve($"Fleet {i}")));
        Assert.Single(replies, r => r.StatusCode == HttpStatusCode.Created);
        Assert.Equal(7, replies.Count(r => r.StatusCode == HttpStatusCode.Conflict));
    }

    [Fact]
    public async Task A_redelivered_or_late_upfitter_update_changes_nothing()
    {
        var first = await Task.WhenAll(Enumerable.Range(0, 6).Select(_ => Send("evt-1", "NL-4502", 2)));
        Assert.Single(first, o => o == "Applied");
        Assert.Equal(5, first.Count(o => o == "Duplicate"));
        Assert.Equal("Ignored", await Send("evt-2", "NL-4502", 1));
        Assert.Equal("Rejected", await Send("evt-3", "NL-4502", 3, "BOX-16"));
        Assert.Equal(7 + 1, (await http.GetFromJsonAsync<List<FeedEntry>>("/api/v1/upfitter-events"))!.Count);
    }

    [Fact]
    public async Task A_cached_search_is_dropped_when_a_truck_is_reserved()
    {
        Assert.False((await Find())!.Cached);
        var again = (await Find())!;
        Assert.True(again.Cached);
        Assert.Equal("NL-4501", again.Matches[0].Stock);
        (await Reserve("Fleet 1")).EnsureSuccessStatusCode();
        var after = (await Find())!;
        Assert.False(after.Cached);
        Assert.DoesNotContain(after.Matches, m => m.Stock == "NL-4501");
    }

    [Fact]
    public async Task An_agent_can_ask_for_a_fit_over_mcp()
    {
        var response = await http.PostAsJsonAsync("/mcp", new
        {
            jsonrpc = "2.0",
            id = 1,
            method = "tools/call",
            @params = new { name = "check_fit", arguments = new { stock = "NL-4502", bodyCode = "BOX-16" } },
        });
        var reply = await response.Content.ReadFromJsonAsync<JsonObject>();
        var text = reply!["result"]!["content"]![0]!["text"]!.GetValue<string>();
        Assert.False(JsonNode.Parse(text)!["fits"]!.GetValue<bool>());
    }

    [Fact]
    public async Task A_listing_falls_back_to_the_record_when_no_model_answers()
    {
        var response = await http.PostAsync("/api/v1/trucks/NL-4501/listing", null);
        Assert.Equal("Template", (await response.Content.ReadFromJsonAsync<ListingDraft>())!.Source);
    }
}

public sealed class MemoryApiTests() : ApiTests("");

// Present only when a SQL Server is offered, as ci.sh does.
#if SQLSERVER
public sealed class SqlServerApiTests() : ApiTests(Environment.GetEnvironmentVariable("SQLSERVER_CONNECTION")!);
#endif
