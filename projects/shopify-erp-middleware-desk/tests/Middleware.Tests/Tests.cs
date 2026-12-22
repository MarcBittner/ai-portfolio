using System.Net;
using System.Text;
using Microsoft.AspNetCore.Mvc.Testing;
using Middleware.Api;
using Xunit;

namespace Middleware.Tests;

public class Tests
{
    private static OrderRecord Latest(Desk d) => d.Pipeline.Orders[^1];

    [Fact]
    public void Redelivered_webhook_creates_no_second_order()
    {
        var d = new Desk();
        d.Send("redeliver");
        Assert.Single(d.Pipeline.Orders);
        Assert.Single(d.Erp.SalesOrders);
    }

    [Fact]
    public void Forged_signature_is_dropped()
    {
        var d = new Desk();
        d.Send("forged");
        Assert.Single(d.Pipeline.Orders);
    }

    [Fact]
    public void Replay_after_lost_reply_does_not_duplicate_the_sales_order()
    {
        var d = new Desk();
        d.Send("erp-timeout");
        Assert.Equal("failed", Latest(d).Status);
        Assert.Equal(2, d.Erp.SalesOrders.Count);
        d.Pipeline.Post(Latest(d));
        Assert.Equal("posted", Latest(d).Status);
        Assert.Equal(2, d.Erp.SalesOrders.Count);
    }

    [Fact]
    public void Unknown_sku_posts_once_mapped()
    {
        var d = new Desk();
        d.Send("unknown-sku");
        Assert.Equal("LAMP-H", Latest(d).MissingSku);
        d.Erp.Items["LAMP-H"] = "900-0004";
        d.Pipeline.Post(Latest(d));
        Assert.Equal("posted", Latest(d).Status);
    }

    [Fact]
    public async Task Stock_push_paginates_waits_out_throttling_and_reports_user_errors()
    {
        var d = new Desk();
        await d.PushStockAsync();
        Assert.Contains(d.Shopify.Log, c => c.Outcome.StartsWith("THROTTLED"));
        Assert.Equal("rejected", d.Stock.Single(r => r.Sku == "GIFT-25").Status);
        Assert.Equal(4, d.Stock.Count(r => r.Status == "updated"));
        await d.CompareStockAsync();
        Assert.Equal(["GIFT-25"], d.Stock.Where(r => r.Status == "drift").Select(r => r.Sku));
    }

    [Fact]
    public async Task Webhook_endpoint_checks_the_signature()
    {
        await using var app = new WebApplicationFactory<Program>();
        using var client = app.CreateClient();
        var body = """{"id":1,"name":"#1","customer":"x","line_items":[{"sku":"TENT-2P","quantity":1}]}""";
        async Task<HttpStatusCode> Post(string signature)
        {
            using var req = new HttpRequestMessage(HttpMethod.Post, "/webhooks/orders/create")
            { Content = new StringContent(body, Encoding.UTF8, "application/json") };
            req.Headers.Add("X-Shopify-Hmac-Sha256", signature);
            req.Headers.Add("X-Shopify-Webhook-Id", "w-1");
            return (await client.SendAsync(req)).StatusCode;
        }
        var good = new OrderPipeline(new StandInErp(), "demo-webhook-secret").Sign(Encoding.UTF8.GetBytes(body));
        Assert.Equal(HttpStatusCode.Unauthorized, await Post("nope"));
        Assert.Equal(HttpStatusCode.OK, await Post(good));
    }
}
