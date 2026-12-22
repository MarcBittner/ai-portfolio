using System.Net;
using System.Net.Http.Json;
using System.Text.Json;
using Microsoft.AspNetCore.Mvc.Testing;
using Microsoft.AspNetCore.TestHost;
using Microsoft.Extensions.DependencyInjection;
using SyncRunner;

public class ApiTests : IClassFixture<WebApplicationFactory<Program>>, IAsyncLifetime
{
    private readonly HttpClient client;

    public ApiTests(WebApplicationFactory<Program> app) => client = app
        .WithWebHostBuilder(host => host.ConfigureTestServices(s => s.AddSingleton<Delay>(_ => Task.CompletedTask)))
        .CreateClient();

    public async Task InitializeAsync() => await Post("/api/reset");
    public Task DisposeAsync() => Task.CompletedTask;

    private Task<HttpResponseMessage> Post(string path, object? body = null) => client.PostAsJsonAsync(path, body ?? new { });
    private Task<JsonElement> Get(string path) => client.GetFromJsonAsync<JsonElement>(path);
    private async Task<int> Issue(string externalId) => (await Get("/api/issues")).EnumerateArray()
        .Single(i => i.GetProperty("externalId").GetString() == externalId).GetProperty("id").GetInt32();
    private async Task<decimal> UnitPrice() =>
        (await Get("/api/quote?account=hillcrest&sku=QZIP-GRY-L&quantity=1")).GetProperty("unitPrice").GetDecimal();

    [Fact]
    public async Task A_failed_read_and_a_dropped_load_are_retried_and_write_each_record_once()
    {
        var run = (await Get("/api/runs")).EnumerateArray().Single(r => r.GetProperty("pipeline").GetString() == "netsuite-prices");
        Assert.Equal("succeeded", run.GetProperty("status").GetString());
        Assert.Equal([2, 1, 2], run.GetProperty("steps").EnumerateArray().Select(s => s.GetProperty("attempts").GetArrayLength()));
        Assert.Equal(6, run.GetProperty("applied").GetInt32());
        Assert.Equal(1, run.GetProperty("unchanged").GetInt32());
        Assert.Equal(1, run.GetProperty("held").GetInt32());
        Assert.Equal(1, run.GetProperty("rejected").GetInt32());
    }

    [Fact]
    public async Task Running_again_writes_nothing_and_raises_no_duplicate_problems()
    {
        var before = (await Get("/api/issues")).GetArrayLength();
        await Post("/api/pipelines/netsuite-prices/run");
        Assert.Equal(0, (await Get("/api/runs"))[0].GetProperty("applied").GetInt32());
        Assert.Equal(before, (await Get("/api/issues")).GetArrayLength());
    }

    [Fact]
    public async Task Only_an_account_manager_can_approve_a_large_price_drop()
    {
        var id = await Issue("NS-1006");
        Assert.Equal(58m, await UnitPrice());
        Assert.Equal(HttpStatusCode.Conflict, (await Post($"/api/issues/{id}/approve", new { role = "Support" })).StatusCode);
        Assert.Equal(HttpStatusCode.OK, (await Post($"/api/issues/{id}/approve", new { role = "Account manager" })).StatusCode);
        Assert.Equal(31m, await UnitPrice());
        Assert.Equal(HttpStatusCode.Conflict, (await Post($"/api/issues/{id}/approve", new { role = "Account manager" })).StatusCode);
    }

    [Fact]
    public async Task A_bad_item_code_is_fixed_and_replayed()
    {
        var id = await Issue("SAP-504");
        Assert.Equal(HttpStatusCode.Conflict, (await Post($"/api/issues/{id}/replay", new { role = "Support", code = "NOPE" })).StatusCode);
        Assert.Equal(HttpStatusCode.OK, (await Post($"/api/issues/{id}/replay", new { role = "Support", code = "QZIP-GRY-L" })).StatusCode);
        var quote = await Get("/api/quote?account=hillcrest&sku=QZIP-GRY-L&quantity=50");
        Assert.Equal(48, quote.GetProperty("available").GetInt32());
        Assert.Equal(2, quote.GetProperty("short_").GetInt32());
    }
}
