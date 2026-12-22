using System.Net;
using System.Text;
using System.Text.Json.Nodes;

namespace Middleware.Api;

public sealed class StandInShopify(TimeProvider clock) : HttpMessageHandler
{
    private const int Capacity = 60;
    private const double RestorePerSecond = 50;
    private double _bucket = Capacity;
    private DateTimeOffset _last = clock.GetUtcNow();
    private readonly object _gate = new();

    public List<Variant> Variants { get; } =
    [
        new("TENT-2P", "Ridge tent, 2 person", "gid://shopify/InventoryItem/101", true, 14),
        new("BAG-20F", "Sleeping bag, 20F", "gid://shopify/InventoryItem/102", true, 30),
        new("STOVE-C", "Canister stove", "gid://shopify/InventoryItem/103", true, 9),
        new("POLE-TR", "Trekking poles, pair", "gid://shopify/InventoryItem/104", true, 22),
        new("LAMP-H", "Headlamp", "gid://shopify/InventoryItem/105", true, 41),
        new("GIFT-25", "Gift card, 25", "gid://shopify/InventoryItem/106", false, 0),
    ];

    protected override async Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken ct)
    {
        var body = JsonNode.Parse(await request.Content!.ReadAsStringAsync(ct))!;
        var query = (string)body["query"]!;
        var vars = body["variables"]!;
        var mutation = query.TrimStart().StartsWith("mutation", StringComparison.Ordinal);
        var cost = mutation ? 10 : 32;
        lock (_gate)
        {
            var now = clock.GetUtcNow();
            _bucket = Math.Min(Capacity, _bucket + (now - _last).TotalSeconds * RestorePerSecond);
            _last = now;
            if (_bucket < cost)
                return Reply(null, cost, new JsonArray(new JsonObject
                {
                    ["message"] = "Throttled",
                    ["extensions"] = new JsonObject { ["code"] = "THROTTLED" },
                }));
            _bucket -= cost;
            return Reply(mutation ? Set(vars) : Page(vars), cost, null);
        }
    }

    private HttpResponseMessage Reply(JsonNode? data, int cost, JsonArray? errors)
    {
        var body = new JsonObject
        {
            ["data"] = data,
            ["extensions"] = new JsonObject
            {
                ["cost"] = new JsonObject
                {
                    ["requestedQueryCost"] = cost,
                    ["throttleStatus"] = new JsonObject
                    {
                        ["maximumAvailable"] = Capacity,
                        ["currentlyAvailable"] = (int)_bucket,
                        ["restoreRate"] = RestorePerSecond,
                    },
                },
            },
        };
        if (errors is not null) body["errors"] = errors;
        return new(HttpStatusCode.OK) { Content = new StringContent(body.ToJsonString(), Encoding.UTF8, "application/json") };
    }

    private JsonNode Page(JsonNode vars)
    {
        var start = int.TryParse((string?)vars["after"], out var a) ? a : 0;
        var page = Variants.Skip(start).Take(3).ToList();
        var nodes = new JsonArray(page.Select(v => (JsonNode)new JsonObject
        {
            ["sku"] = v.Sku,
            ["displayName"] = v.Title,
            ["inventoryItem"] = new JsonObject
            {
                ["id"] = v.InventoryItemId,
                ["tracked"] = v.Tracked,
                ["inventoryLevel"] = new JsonObject { ["quantities"] = new JsonArray(new JsonObject { ["quantity"] = v.Available }) },
            },
        }).ToArray());
        var next = start + page.Count;
        return new JsonObject
        {
            ["productVariants"] = new JsonObject
            {
                ["nodes"] = nodes,
                ["pageInfo"] = new JsonObject { ["hasNextPage"] = next < Variants.Count, ["endCursor"] = next.ToString() },
            },
        };
    }

    private JsonNode Set(JsonNode vars)
    {
        var q = vars["input"]!["quantities"]![0]!;
        var i = Variants.FindIndex(v => v.InventoryItemId == (string)q["inventoryItemId"]!);
        var errors = new JsonArray();
        if (i < 0) errors.Add(new JsonObject { ["message"] = "The specified inventory item could not be found." });
        else if (!Variants[i].Tracked) errors.Add(new JsonObject { ["message"] = "Inventory is not tracked for this item." });
        else Variants[i] = Variants[i] with { Available = (int)q["quantity"]! };
        return new JsonObject { ["inventorySetQuantities"] = new JsonObject { ["userErrors"] = errors } };
    }
}

public enum ErpFault { None, Down, TimeoutAfterSave }

public sealed class StandInErp
{
    public Dictionary<string, string> Items { get; } = new()
    {
        ["TENT-2P"] = "100-4410", ["BAG-20F"] = "100-4420", ["STOVE-C"] = "200-1100", ["POLE-TR"] = "300-0075",
    };

    public Dictionary<string, int> Stock { get; } = new()
    {
        ["TENT-2P"] = 11, ["BAG-20F"] = 30, ["STOVE-C"] = 17, ["POLE-TR"] = 18, ["LAMP-H"] = 36, ["GIFT-25"] = 500,
    };

    public Dictionary<string, string> SalesOrders { get; } = new();

    public ErpFault NextFault { get; set; }

    // Keyed on the Shopify order id, so a resend after a lost reply returns the first sales order.
    public string Post(string shopifyOrderId, IEnumerable<string> skus)
    {
        var fault = NextFault;
        NextFault = ErpFault.None;
        if (fault == ErpFault.Down) throw new HttpRequestException("ERP returned 503 Service Unavailable");
        var missing = skus.Where(s => !Items.ContainsKey(s)).ToList();
        if (missing.Count > 0) throw new KeyNotFoundException(string.Join(", ", missing));
        if (!SalesOrders.TryGetValue(shopifyOrderId, out var number))
            SalesOrders[shopifyOrderId] = number = $"SO-{5001 + SalesOrders.Count}";
        if (fault == ErpFault.TimeoutAfterSave) throw new TimeoutException("ERP did not reply within 10s");
        return number;
    }
}
