using System.Security.Cryptography;
using System.Text;
using System.Text.Json;

namespace Middleware.Api;

public sealed record OrderLine(string Sku, int Quantity);

public sealed record ShopOrder(long Id, string Name, string Customer, List<OrderLine> Line_Items);

public sealed class OrderRecord
{
    public required ShopOrder Order { get; init; }
    public required string WebhookId { get; init; }
    public string Status { get; set; } = "received";
    public string? SalesOrder { get; set; }
    public string? Cause { get; set; }
    public string? Fix { get; set; }
    public string? MissingSku { get; set; }
    public int Attempts { get; set; }
    public List<string> History { get; } = [];
}

public enum Intake { Accepted, Duplicate, BadSignature, BadPayload }

public sealed class OrderPipeline(StandInErp erp, string secret)
{
    private static readonly JsonSerializerOptions Json = new() { PropertyNameCaseInsensitive = true };
    private readonly HashSet<string> _seen = [];
    public List<OrderRecord> Orders { get; } = [];
    public List<string> Events { get; } = [];

    public string Sign(byte[] body) => Convert.ToBase64String(HMACSHA256.HashData(Encoding.UTF8.GetBytes(secret), body));

    public Intake Receive(byte[] body, string? signature, string? webhookId)
    {
        var expected = Encoding.ASCII.GetBytes(Sign(body));
        if (signature is null || !CryptographicOperations.FixedTimeEquals(expected, Encoding.ASCII.GetBytes(signature)))
        {
            Events.Add("Rejected a webhook: signature does not match (401)");
            return Intake.BadSignature;
        }
        ShopOrder? order;
        try { order = JsonSerializer.Deserialize<ShopOrder>(body, Json); }
        catch (JsonException) { order = null; }
        if (order?.Line_Items is not { Count: > 0 } || order.Name is null || string.IsNullOrEmpty(webhookId))
            return Intake.BadPayload;
        if (!_seen.Add(webhookId) || Orders.Any(o => o.Order.Id == order.Id))
        {
            Events.Add($"Ignored a second delivery of {order.Name}: already received");
            return Intake.Duplicate;
        }
        var record = new OrderRecord { Order = order, WebhookId = webhookId };
        Orders.Add(record);
        Post(record);
        return Intake.Accepted;
    }

    public void Post(OrderRecord r)
    {
        if (r.Status == "posted") return;
        r.Attempts++;
        try
        {
            r.SalesOrder = erp.Post(r.Order.Id.ToString(), r.Order.Line_Items.Select(l => l.Sku));
            (r.Status, r.Cause, r.Fix, r.MissingSku) = ("posted", null, null, null);
            r.History.Add($"Attempt {r.Attempts}: posted to ERP as {r.SalesOrder}");
        }
        catch (KeyNotFoundException e)
        {
            r.MissingSku = e.Message;
            Fail(r, $"ERP has no item for SKU {e.Message}", "Map the SKU to an ERP item number, then replay.");
        }
        catch (HttpRequestException e)
        {
            Fail(r, e.Message, "Nothing was saved in the ERP. Replay when it is back.");
        }
        catch (TimeoutException e)
        {
            Fail(r, e.Message, "The ERP may or may not have saved it. Replay is safe: the order id is the idempotency key.");
        }
    }

    private static void Fail(OrderRecord r, string cause, string fix)
    {
        (r.Status, r.Cause, r.Fix) = ("failed", cause, fix);
        r.History.Add($"Attempt {r.Attempts}: {cause}");
    }
}
