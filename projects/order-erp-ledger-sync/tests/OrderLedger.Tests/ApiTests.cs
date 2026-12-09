using System.Net;
using System.Net.Http.Json;
using Microsoft.AspNetCore.Mvc.Testing;
using Xunit;

namespace OrderLedger.Tests;

public class ApiTests(WebApplicationFactory<Program> factory) : IClassFixture<WebApplicationFactory<Program>>
{
    HttpClient Client() => factory.CreateClient();

    static HttpRequestMessage Post(string key, object body)
    {
        var req = new HttpRequestMessage(HttpMethod.Post, "/api/orders") { Content = JsonContent.Create(body) };
        if (key != "") req.Headers.Add("Idempotency-Key", key);
        return req;
    }

    [Fact]
    public async Task Health_is_ok() => Assert.Equal(HttpStatusCode.OK, (await Client().GetAsync("/health")).StatusCode);

    [Fact]
    public async Task Missing_idempotency_key_is_400()
    {
        var r = await Client().SendAsync(Post("", new { customerRef = "c", lines = new[] { new { sku = "WATER-BTL-1L", qty = 1 } } }));
        Assert.Equal(HttpStatusCode.BadRequest, r.StatusCode);
    }

    [Fact]
    public async Task Order_is_created_once_posts_to_the_ledger_and_replay_is_200()
    {
        var http = Client();
        await http.PostAsync("/api/demo/reset", null);
        var body = new { customerRef = "api-test", lines = new[] { new { sku = "WATER-BTL-1L", qty = 2 } } };
        var first = await http.SendAsync(Post("api-1", body));
        Assert.Equal(HttpStatusCode.Created, first.StatusCode);
        var again = await http.SendAsync(Post("api-1", body));
        Assert.Equal(HttpStatusCode.OK, again.StatusCode);

        await http.PostAsync("/api/sync/run", null);
        var ledger = await http.GetFromJsonAsync<List<System.Text.Json.JsonElement>>("/api/ledger");
        Assert.Single(ledger!);
        var rec = await http.GetFromJsonAsync<System.Text.Json.JsonElement>("/api/reconciliation");
        Assert.Equal(0, rec.GetProperty("findings").GetArrayLength());
    }

    [Fact]
    public async Task Responses_carry_security_headers_and_api_responses_are_not_cached()
    {
        var r = await Client().GetAsync("/api/status");
        Assert.Equal("nosniff", r.Headers.GetValues("X-Content-Type-Options").Single());
        Assert.Equal("DENY", r.Headers.GetValues("X-Frame-Options").Single());
        Assert.Contains("default-src 'self'", r.Headers.GetValues("Content-Security-Policy").Single());
        Assert.Contains("no-store", r.Headers.GetValues("Cache-Control").Single());
    }

    [Theory]
    [InlineData("""{"customerRef":"c","lines":[]}""")]
    [InlineData("""{"customerRef":"c","lines":[null]}""")]
    [InlineData("""{"customerRef":"c","lines":[{"sku":"","qty":1}]}""")]
    public async Task Malformed_lines_are_400_not_500(string json)
    {
        var req = new HttpRequestMessage(HttpMethod.Post, "/api/orders") { Content = new StringContent(json, System.Text.Encoding.UTF8, "application/json") };
        req.Headers.Add("Idempotency-Key", "bad-lines");
        Assert.Equal(HttpStatusCode.BadRequest, (await Client().SendAsync(req)).StatusCode);
    }

    [Fact]
    public async Task Reusing_a_key_with_a_different_body_is_409()
    {
        var http = Client();
        await http.PostAsync("/api/demo/reset", null);
        await http.SendAsync(Post("api-reuse", new { customerRef = "c", lines = new[] { new { sku = "WATER-BTL-1L", qty = 1 } } }));
        var r = await http.SendAsync(Post("api-reuse", new { customerRef = "c", lines = new[] { new { sku = "WATER-BTL-1L", qty = 2 } } }));
        Assert.Equal(HttpStatusCode.Conflict, r.StatusCode);
        Assert.Contains("idempotency_key_reuse", await r.Content.ReadAsStringAsync());
    }

    [Fact]
    public async Task Unknown_sku_is_409_with_a_code()
    {
        var http = Client();
        await http.PostAsync("/api/demo/reset", null);
        var r = await http.SendAsync(Post("api-2", new { customerRef = "c", lines = new[] { new { sku = "NOPE", qty = 1 } } }));
        Assert.Equal(HttpStatusCode.Conflict, r.StatusCode);
        Assert.Contains("unknown_sku", await r.Content.ReadAsStringAsync());
    }
}
