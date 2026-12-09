using System.Net;
using System.Text;
using System.Text.Json;
using Microsoft.AspNetCore.Mvc.Testing;
using Xunit;

namespace OrderLedger.Tests;

public class WebhookSignatureTests
{
    [Fact]
    public void Matches_the_published_hmac_sha256_test_vector()
    {
        var body = Encoding.UTF8.GetBytes("The quick brown fox jumps over the lazy dog");
        var expected = Convert.ToBase64String(Convert.FromHexString("f7bc83f430538424b13298e6aa6fb143ef4d59a14946175997479dbc2d1a3cd8"));
        Assert.Equal(expected, WebhookSignature.Sign("key", body));
        Assert.True(WebhookSignature.Verify("key", body, expected));
    }

    [Theory]
    [InlineData(null)]
    [InlineData("")]
    [InlineData("not base64 !!")]
    [InlineData("AAAA")]
    public void Rejects_missing_malformed_and_wrong_signatures(string? header) =>
        Assert.False(WebhookSignature.Verify("key", Encoding.UTF8.GetBytes("body"), header));

    [Fact]
    public void A_changed_body_fails()
    {
        var sig = WebhookSignature.Sign("key", Encoding.UTF8.GetBytes("amount=1"));
        Assert.False(WebhookSignature.Verify("key", Encoding.UTF8.GetBytes("amount=9"), sig));
    }
}

public class ShopifyWebhookTests(WebApplicationFactory<Program> factory) : IClassFixture<WebApplicationFactory<Program>>
{
    const string Secret = "demo-shopify-webhook-secret";

    static HttpRequestMessage Hook(string json, string? signature)
    {
        var bytes = Encoding.UTF8.GetBytes(json);
        var req = new HttpRequestMessage(HttpMethod.Post, "/api/webhooks/shopify/orders-create") { Content = new ByteArrayContent(bytes) };
        req.Content.Headers.ContentType = new("application/json");
        if (signature is not null) req.Headers.Add("X-Shopify-Hmac-Sha256", signature);
        return req;
    }

    static string Order(long id, string sku = "WATER-BTL-1L", int qty = 2) =>
        $$"""{"id":{{id}},"email":"a@example.com","customer":{"id":4242},"line_items":[{"sku":"{{sku}}","quantity":{{qty}},"price":"18.50"}]}""";

    static string Sign(string json) => WebhookSignature.Sign(Secret, Encoding.UTF8.GetBytes(json));

    [Fact]
    public async Task Signed_order_is_created_once_and_a_redelivery_returns_200()
    {
        var http = factory.CreateClient();
        var json = Order(900100200300);
        var first = await http.SendAsync(Hook(json, Sign(json)));
        Assert.Equal(HttpStatusCode.Created, first.StatusCode);
        var again = await http.SendAsync(Hook(json, Sign(json)));
        Assert.Equal(HttpStatusCode.OK, again.StatusCode);
        var doc = JsonDocument.Parse(await again.Content.ReadAsStringAsync()).RootElement;
        Assert.True(doc.GetProperty("duplicate").GetBoolean());
        Assert.Equal(3700, doc.GetProperty("order").GetProperty("subtotalCents").GetInt64());
        Assert.Equal("shopify-4242", doc.GetProperty("order").GetProperty("customerRef").GetString());
    }

    [Fact]
    public async Task Missing_or_wrong_signature_is_401_and_creates_nothing()
    {
        var http = factory.CreateClient();
        var json = Order(900100200301);
        Assert.Equal(HttpStatusCode.Unauthorized, (await http.SendAsync(Hook(json, null))).StatusCode);
        Assert.Equal(HttpStatusCode.Unauthorized, (await http.SendAsync(Hook(json, WebhookSignature.Sign("wrong", Encoding.UTF8.GetBytes(json))))).StatusCode);
        Assert.Equal(HttpStatusCode.Unauthorized, (await http.SendAsync(Hook(json + " ", Sign(json)))).StatusCode);
    }

    [Fact]
    public async Task Unknown_sku_and_bad_payload_are_422_so_shopify_stops_retrying()
    {
        var http = factory.CreateClient();
        var unknown = Order(900100200302, "NO-SUCH-SKU");
        Assert.Equal(HttpStatusCode.UnprocessableEntity, (await http.SendAsync(Hook(unknown, Sign(unknown)))).StatusCode);
        const string empty = """{"id":5,"line_items":[]}""";
        Assert.Equal(HttpStatusCode.UnprocessableEntity, (await http.SendAsync(Hook(empty, Sign(empty)))).StatusCode);
        const string junk = "{nope";
        Assert.Equal(HttpStatusCode.UnprocessableEntity, (await http.SendAsync(Hook(junk, Sign(junk)))).StatusCode);
    }

    [Fact]
    public async Task Oversized_body_is_413_before_any_signature_work()
    {
        var json = new string(' ', OrderLedger.Api.ShopifyIntake.MaxBodyBytes + 1);
        var r = await factory.CreateClient().SendAsync(Hook(json, Sign(json)));
        Assert.Equal(HttpStatusCode.RequestEntityTooLarge, r.StatusCode);
    }

    [Theory]
    [InlineData("new", 201)]
    [InlineData("replay", 200)]
    [InlineData("bad-signature", 401)]
    public async Task Sample_button_endpoint_exercises_the_real_intake(string mode, int status)
    {
        var http = factory.CreateClient();
        await http.PostAsync("/api/webhooks/shopify/sample?mode=new", null);
        var r = await http.PostAsync($"/api/webhooks/shopify/sample?mode={mode}", null);
        var doc = JsonDocument.Parse(await r.Content.ReadAsStringAsync()).RootElement;
        Assert.Equal(status, doc.GetProperty("status").GetInt32());
    }
}
