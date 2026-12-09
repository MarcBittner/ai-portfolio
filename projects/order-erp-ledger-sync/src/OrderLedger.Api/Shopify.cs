using System.Text.Json;
using System.Text.Json.Serialization;

namespace OrderLedger.Api;

public sealed class ShopifyOptions
{
    public string WebhookSecret { get; init; } = "demo-shopify-webhook-secret";
}

public sealed class ShopifyLineItem
{
    [JsonPropertyName("sku")] public string? Sku { get; set; }
    [JsonPropertyName("quantity")] public int Quantity { get; set; }
    [JsonPropertyName("price")] public string? Price { get; set; }
}

public sealed class ShopifyCustomer
{
    [JsonPropertyName("id")] public long Id { get; set; }
}

public sealed class ShopifyOrder
{
    [JsonPropertyName("id")] public long Id { get; set; }
    [JsonPropertyName("email")] public string? Email { get; set; }
    [JsonPropertyName("customer")] public ShopifyCustomer? Customer { get; set; }
    [JsonPropertyName("line_items")] public List<ShopifyLineItem>? LineItems { get; set; }
}

public sealed record WebhookOutcome(int Status, object Body);

public sealed class ShopifyIntake(IOrderStore store, ShopifyOptions options, TimeProvider time)
{
    public const string SignatureHeader = "X-Shopify-Hmac-Sha256";
    public const int OrderCap = 400;
    public const int MaxBodyBytes = 256 * 1024;

    // Shopify retries on any non-2xx, so a duplicate delivery returns 200 and a bad payload returns 422 (no endless retries of a permanent failure).
    public async Task<WebhookOutcome> Handle(byte[] body, string? signature)
    {
        if (!WebhookSignature.Verify(options.WebhookSecret, body, signature))
            return new(401, new { code = "bad_signature", message = "HMAC-SHA256 signature missing or does not match the body" });

        ShopifyOrder? order;
        try { order = JsonSerializer.Deserialize<ShopifyOrder>(body); }
        catch (JsonException) { return new(422, new { code = "bad_json", message = "Body is not valid JSON" }); }

        if (order is null || order.Id <= 0 || order.LineItems is not { Count: > 0 and <= 20 })
            return new(422, new { code = "bad_order", message = "orders/create payload needs an id and 1-20 line_items" });
        if (order.LineItems.Any(l => string.IsNullOrWhiteSpace(l.Sku) || l.Quantity <= 0))
            return new(422, new { code = "bad_line", message = "Every line item needs a sku and a positive quantity" });
        if (await store.OrderCount() >= OrderCap)
            return new(429, new { code = "demo_cap", message = "Demo cap reached: press Reset demo data" });

        var request = new PlaceOrderRequest(
            "shopify-" + (order.Customer?.Id ?? order.Id),
            order.LineItems.Select(l => new OrderLineIn(l.Sku!, l.Quantity)).ToList());
        try
        {
            var r = await store.PlaceOrder("shopify-" + order.Id, request, time.GetUtcNow());
            return new(r.Duplicate ? 200 : 201, new { order = r.Order, duplicate = r.Duplicate, shopifyOrderId = order.Id });
        }
        catch (OrderRejectedException e)
        {
            return new(422, new { code = e.Code, message = e.Message });
        }
    }
}

public sealed class SampleWebhooks(IOrderStore store, ShopifyOptions options, ShopifyIntake intake)
{
    byte[]? lastBody;

    public async Task<object> Send(string mode)
    {
        byte[] body;
        if (mode == "replay" && lastBody is not null) body = lastBody;
        else
        {
            var products = (await store.Products()).Where(p => p.Stock > 0).Take(2).ToList();
            var order = new
            {
                id = Random.Shared.NextInt64(1_000_000_000_000L, 9_000_000_000_000L),
                email = "customer@example.com",
                customer = new { id = 7_000_000_000L + Random.Shared.Next(1, 999) },
                line_items = products.Select((p, i) => new { sku = p.Sku, quantity = i + 1, price = (p.PriceCents / 100m).ToString("0.00", System.Globalization.CultureInfo.InvariantCulture) }),
            };
            body = JsonSerializer.SerializeToUtf8Bytes(order);
            lastBody = body;
        }
        var signature = WebhookSignature.Sign(options.WebhookSecret, body);
        if (mode == "bad-signature") signature = WebhookSignature.Sign("not-the-secret", body);
        var outcome = await intake.Handle(body, signature);
        return new
        {
            topic = "orders/create",
            header = ShopifyIntake.SignatureHeader,
            signature,
            payload = JsonSerializer.Deserialize<JsonElement>(body),
            status = outcome.Status,
            response = outcome.Body,
        };
    }
}
