using System.Net;
using System.Net.Http.Json;
using System.Text.Json;
using Microsoft.AspNetCore.Mvc.Testing;
using Xunit;

// Runs against a real PostgreSQL named by DATABASE_URL.
public class FlowTests : IClassFixture<WebApplicationFactory<Program>>, IAsyncLifetime
{
    private readonly HttpClient http;

    public FlowTests(WebApplicationFactory<Program> app) => http = app.CreateClient();

    public async Task InitializeAsync() => (await http.PostAsync("/api/reset", null)).EnsureSuccessStatusCode();
    public Task DisposeAsync() => Task.CompletedTask;

    private async Task<JsonElement> Get(string url) => await http.GetFromJsonAsync<JsonElement>(url);

    private async Task<(HttpStatusCode Code, JsonElement Body)> Post(string url, object body)
    {
        var r = await http.PostAsJsonAsync(url, body);
        return (r.StatusCode, await r.Content.ReadFromJsonAsync<JsonElement>());
    }

    private async Task<JsonElement> Location(int id) =>
        (await Get("/api/overview")).GetProperty("locations").EnumerateArray().Single(l => l.GetProperty("id").GetInt32() == id);

    private static int Int(JsonElement e, string name) => e.GetProperty(name).GetInt32();

    [Fact]
    public async Task A_card_is_traceable_from_receipt_to_destruction()
    {
        var card = new[] { "PC-900001" };
        Assert.Equal(HttpStatusCode.OK, (await Post("/api/receive", new { locationId = 1, serials = card, actor = "Ana" })).Code);
        var sent = await Post("/api/transfers", new { fromId = 1, toId = 4, serials = card, actor = "Ana" });
        var checkIn = await Post($"/api/transfers/{Int(sent.Body, "transferId")}/check-in", new { serials = card, actor = "Master" });
        Assert.Equal(1, Int(checkIn.Body, "arrived"));
        var destroyed = await Post("/api/destroy", new { locationId = 4, serials = card, actor = "Master", witness = "Mate", reason = "damaged" });
        Assert.Equal(HttpStatusCode.OK, destroyed.Code);
        var history = (await Get("/api/movements?serial=pc-900001")).EnumerateArray().Select(m => m.GetProperty("action").GetString()).Reverse();
        Assert.Equal(["received", "dispatched", "arrived", "destroyed"], history);
    }

    [Fact]
    public async Task One_bad_card_saves_nothing()
    {
        var before = Int(await Location(1), "onHand");
        var r = await Post("/api/transfers", new { fromId = 1, toId = 2, serials = new[] { "PC-000070", "PC-000003" }, actor = "Ana" });
        Assert.Equal(HttpStatusCode.Conflict, r.Code);
        Assert.Equal("PC-000003", r.Body.GetProperty("problems")[0].GetProperty("serial").GetString());
        Assert.Equal(before, Int(await Location(1), "onHand"));
    }

    [Fact]
    public async Task A_short_delivery_records_the_missing_card()
    {
        var sent = await Post("/api/transfers", new { fromId = 1, toId = 2, serials = new[] { "PC-000070", "PC-000071" }, actor = "Ana" });
        var id = Int(sent.Body, "transferId");
        var r = await Post($"/api/transfers/{id}/check-in", new { serials = new[] { "PC-000070" }, actor = "Joris" });
        Assert.Equal("PC-000071", r.Body.GetProperty("missing")[0].GetString());
        Assert.Equal(2, Int((await Get("/api/overview")).GetProperty("totals"), "missing"));
        var listed = (await Get("/api/overview")).GetProperty("missing").EnumerateArray().Select(m => m.GetProperty("serial").GetString());
        Assert.Equal(["PC-000058", "PC-000071"], listed);
        var again = await Post($"/api/transfers/{id}/check-in", new { serials = new[] { "PC-000071" }, actor = "Joris" });
        Assert.Equal(HttpStatusCode.Conflict, again.Code);
    }

    [Fact]
    public async Task Destroying_needs_a_second_person()
    {
        var r = await Post("/api/destroy", new { locationId = 1, serials = new[] { "PC-000070" }, actor = "Ana", witness = "ana", reason = "damaged" });
        Assert.Equal(HttpStatusCode.Conflict, r.Code);
    }

    [Fact]
    public async Task Two_offices_cannot_both_send_the_same_card()
    {
        var sends = Enumerable.Range(0, 6).Select(i =>
            Post("/api/transfers", new { fromId = 1, toId = 2 + i % 3, serials = new[] { "PC-000080" }, actor = "Ana" }));
        var results = await Task.WhenAll(sends);
        Assert.Single(results, r => r.Code == HttpStatusCode.OK);
    }

    [Fact]
    public async Task Two_people_cannot_both_receive_the_same_new_card()
    {
        var receives = Enumerable.Range(0, 6).Select(_ => Post("/api/receive", new { locationId = 1, serials = new[] { "PC-900009" }, actor = "Ana" }));
        var results = await Task.WhenAll(receives);
        Assert.Single(results, r => r.Code == HttpStatusCode.OK);
    }

    [Fact]
    public async Task Scanned_cards_are_checked_before_saving()
    {
        var r = await Post("/api/inspect", new { action = "Dispatch", locationId = 1, serials = new[] { "PC-000070", "PC-000003" } });
        var only = Assert.Single(r.Body.EnumerateArray());
        Assert.Equal("held at Rotterdam port office, not here", only.GetProperty("reason").GetString());
    }
}
