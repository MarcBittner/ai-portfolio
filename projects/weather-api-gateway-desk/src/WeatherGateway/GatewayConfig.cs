using System.Text.Json;

namespace WeatherGateway;

public record ApiVersion(string Version, bool Deprecated, string? Sunset, List<string> Operations);
public record Product(string Name, int RequestsPerMinute, List<string> Versions, List<string> Operations);
public record Subscription(string Customer, string Key, string Product, bool Active);
public record GatewayConfig(bool RequireKey, List<ApiVersion> Apis, List<Product> Products, List<Subscription> Subscriptions)
{
    public static readonly string[] KnownVersions = ["v1", "v2"];
    public static readonly string[] KnownOperations = ["sites", "forecast", "observations"];
    public static readonly JsonSerializerOptions Json = new(JsonSerializerDefaults.Web) { WriteIndented = true };

    public static GatewayConfig Load(string path) =>
        JsonSerializer.Deserialize<GatewayConfig>(File.ReadAllText(path), Json)
        ?? throw new InvalidOperationException("empty gateway config");

    public List<string> Validate()
    {
        var errors = new List<string>();
        if (Apis is null || Products is null || Subscriptions is null
            || Apis.Any(a => a is null || a.Version is null || a.Operations is null)
            || Products.Any(p => p is null || p.Name is null || p.Versions is null || p.Operations is null)
            || Subscriptions.Any(s => s is null || s.Customer is null || s.Key is null || s.Product is null))
            return ["apis, products and subscriptions must each be a list with every field filled in"];
        if (Apis.Count > 10 || Products.Count > 20 || Subscriptions.Count > 50)
            return ["too many entries for this demo"];
        foreach (var a in Apis)
        {
            if (!KnownVersions.Contains(a.Version)) errors.Add($"no backend serves version '{a.Version}'");
            foreach (var o in a.Operations.Except(KnownOperations)) errors.Add($"{a.Version}: no backend operation '{o}'");
            if (a.Deprecated && !DateOnly.TryParse(a.Sunset, out _)) errors.Add($"{a.Version} is deprecated and needs a sunset date");
        }
        if (Apis.GroupBy(a => a.Version).Any(g => g.Count() > 1)) errors.Add("a version is listed twice");
        if (Products.GroupBy(p => p.Name).Any(g => g.Count() > 1)) errors.Add("a product is listed twice");
        if (Subscriptions.GroupBy(s => s.Key).Any(g => g.Count() > 1)) errors.Add("two subscriptions share one key");
        foreach (var p in Products.Where(p => p.RequestsPerMinute < 1)) errors.Add($"{p.Name}: requests per minute must be at least 1");
        foreach (var s in Subscriptions.Where(s => Products.All(p => p.Name != s.Product)))
            errors.Add($"{s.Customer}: product '{s.Product}' does not exist");
        return errors;
    }
}
