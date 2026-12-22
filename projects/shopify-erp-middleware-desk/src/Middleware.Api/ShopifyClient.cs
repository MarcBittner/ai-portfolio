using System.Net.Http.Json;
using System.Text.Json;
using System.Text.Json.Nodes;

namespace Middleware.Api;

public sealed record GraphQlCall(string Operation, string Query, string Variables, int Cost, int Available, string Outcome);

public sealed record Variant(string Sku, string Title, string InventoryItemId, bool Tracked, int Available);

public sealed class ShopifyException(string message) : Exception(message);

public sealed class ShopifyClient(HttpClient http, Func<TimeSpan, Task>? wait = null)
{
    public const string VariantsQuery = """
        query Variants($after: String) {
          productVariants(first: 3, after: $after) {
            nodes { sku displayName inventoryItem { id tracked inventoryLevel(locationId: "gid://shopify/Location/1") { quantities(names: ["available"]) { quantity } } } }
            pageInfo { hasNextPage endCursor }
          }
        }
        """;

    public const string SetQuantitiesMutation = """
        mutation SetStock($input: InventorySetQuantitiesInput!) {
          inventorySetQuantities(input: $input) {
            userErrors { field message }
          }
        }
        """;

    private readonly Func<TimeSpan, Task> _wait = wait ?? Task.Delay;

    public List<GraphQlCall> Log { get; } = [];

    public async Task<JsonNode> SendAsync(string operation, string query, object variables)
    {
        for (var attempt = 1; attempt <= 6; attempt++)
        {
            using var response = await http.PostAsJsonAsync("admin/api/2025-10/graphql.json", new { query, variables });
            response.EnsureSuccessStatusCode();
            var body = JsonNode.Parse(await response.Content.ReadAsStringAsync())!;
            var cost = body["extensions"]?["cost"];
            var requested = (int?)cost?["requestedQueryCost"] ?? 0;
            var available = (int?)cost?["throttleStatus"]?["currentlyAvailable"] ?? 0;
            var restore = (double?)cost?["throttleStatus"]?["restoreRate"] ?? 50;
            var errors = body["errors"] as JsonArray;
            var throttled = errors?.Any(e => (string?)e?["extensions"]?["code"] == "THROTTLED") == true;
            var vars = JsonSerializer.Serialize(variables);
            if (throttled)
            {
                var pause = TimeSpan.FromSeconds(Math.Max(0.05, (requested - available) / restore));
                Log.Add(new(operation, query, vars, requested, available, $"THROTTLED, waited {pause.TotalSeconds:0.0}s and retried"));
                await _wait(pause);
                continue;
            }
            if (errors is { Count: > 0 }) throw new ShopifyException((string?)errors[0]?["message"] ?? "GraphQL error");
            Log.Add(new(operation, query, vars, requested, available, "ok"));
            return body["data"]!;
        }
        throw new ShopifyException("still throttled after 6 attempts");
    }

    public async Task<List<Variant>> VariantsAsync()
    {
        var all = new List<Variant>();
        string? after = null;
        do
        {
            var page = (await SendAsync("Variants", VariantsQuery, new { after }))["productVariants"]!;
            foreach (var n in page["nodes"]!.AsArray())
            {
                var item = n!["inventoryItem"]!;
                all.Add(new((string)n["sku"]!, (string)n["displayName"]!, (string)item["id"]!, (bool)item["tracked"]!,
                    (int)item["inventoryLevel"]!["quantities"]![0]!["quantity"]!));
            }
            after = (bool)page["pageInfo"]!["hasNextPage"]! ? (string?)page["pageInfo"]!["endCursor"] : null;
        } while (after is not null);
        return all;
    }

    // A mutation that Shopify rejects still returns HTTP 200; only userErrors says so.
    public async Task<List<string>> SetAvailableAsync(string inventoryItemId, int quantity)
    {
        var input = new
        {
            name = "available",
            reason = "correction",
            ignoreCompareQuantity = true,
            quantities = new[] { new { inventoryItemId, locationId = "gid://shopify/Location/1", quantity } },
        };
        var data = await SendAsync("SetStock", SetQuantitiesMutation, new { input });
        return data["inventorySetQuantities"]!["userErrors"]!.AsArray().Select(e => (string)e!["message"]!).ToList();
    }
}
