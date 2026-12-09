using System.Globalization;
using System.Text.Json;
using System.Text.Json.Serialization;

namespace OrderLedger.Api;

/// <param name="WebhookSecret">Null disables the webhook endpoint.</param>
public sealed record ShopifyOptions(string? WebhookSecret)
{
    /// <summary>Published on purpose: the demo's "send sample webhook" button signs with it.</summary>
    public const string PublicDemoSecret = "demo-shopify-webhook-secret";
}

public sealed record ShopifyLineItem(
    [property: JsonPropertyName("sku")] string? Sku,
    [property: JsonPropertyName("quantity")] int Quantity);

public sealed record ShopifyCustomer([property: JsonPropertyName("id")] long Id);

public sealed record ShopifyOrder(
    [property: JsonPropertyName("id")] long Id,
    [property: JsonPropertyName("customer")] ShopifyCustomer? Customer,
    [property: JsonPropertyName("line_items")] List<ShopifyLineItem?>? LineItems);

public sealed record WebhookOutcome(int Status, object Body);

public sealed class ShopifyIntake(IOrderStore store, ShopifyOptions options, TimeProvider time, ILogger<ShopifyIntake> log)
{
    public const string SignatureHeader = "X-Shopify-Hmac-Sha256";
    public const int MaxBodyBytes = 256 * 1024;

    // Shopify retries on any non-2xx, so a duplicate delivery returns 200. Replaying a captured delivery is
    // harmless for the same reason: the signed order id is the idempotency key.
    public async Task<WebhookOutcome> Handle(byte[] body, string? signature, CancellationToken ct = default)
    {
        if (options.WebhookSecret is not { } secret)
            return Error(503, "not_configured", "The webhook secret is not configured");
        if (!WebhookSignature.Verify(secret, body, signature))
        {
            log.LogWarning("Rejected a webhook with a missing or wrong signature ({Bytes} bytes)", body.Length);
            return Error(401, "bad_signature", "HMAC-SHA256 signature missing or does not match the body");
        }

        ShopifyOrder? order;
        try { order = JsonSerializer.Deserialize<ShopifyOrder>(body); }
        catch (JsonException) { return Error(422, "bad_json", "Body is not valid JSON"); }

        if (order is null || order.Id <= 0 || order.LineItems is not { Count: > 0 and <= OrderRules.MaxLines })
            return Error(422, "bad_order", $"orders/create payload needs an id and 1-{OrderRules.MaxLines} line_items");
        var lines = order.LineItems.Select(l => new OrderLineIn(l?.Sku ?? "", l?.Quantity ?? 0)).ToList();
        if (!lines.All(OrderRules.IsValidLine))
            return Error(422, "bad_line", $"Every line item needs a sku and a quantity from 1 to {OrderRules.MaxQty}");

        var request = new PlaceOrderRequest("shopify-" + (order.Customer?.Id ?? order.Id), lines);
        try
        {
            var r = await store.PlaceOrder(OrderRules.ShopifyKeyPrefix + order.Id, request, time.GetUtcNow(), ct);
            return new(r.Duplicate ? 200 : 201, new { order = r.Order, duplicate = r.Duplicate, shopifyOrderId = order.Id });
        }
        catch (OrderRejectedException e)
        {
            // 422 marks a permanent failure; the demo cap clears on reset, so Shopify may retry it.
            return Error(e.Code == OrderRejectedException.DemoCap ? 429 : 422, e.Code, e.Message);
        }
    }

    static WebhookOutcome Error(int status, string code, string message) => new(status, new { code, message });
}

public sealed class SampleWebhooks(DashboardCache cache, ShopifyOptions options, ShopifyIntake intake)
{
    volatile byte[]? lastBody;

    public async Task<object> Send(string mode, CancellationToken ct = default)
    {
        var body = mode == "replay" ? lastBody : null;
        if (body is null)
        {
            var products = (await cache.Get(ct)).Products.Where(p => p.Stock > 0).Take(2);
            body = JsonSerializer.SerializeToUtf8Bytes(new
            {
                id = Random.Shared.NextInt64(1_000_000_000_000L, 9_000_000_000_000L),
                customer = new { id = 7_000_000_000L + Random.Shared.Next(1, 999) },
                line_items = products.Select((p, i) => new { sku = p.Sku, quantity = i + 1, price = (p.PriceCents / 100m).ToString("0.00", CultureInfo.InvariantCulture) }),
            });
            lastBody = body;
        }
        var secret = options.WebhookSecret ?? ShopifyOptions.PublicDemoSecret;
        var signature = WebhookSignature.Sign(mode == "bad-signature" ? "not-the-secret" : secret, body);
        var outcome = await intake.Handle(body, signature, ct);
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
