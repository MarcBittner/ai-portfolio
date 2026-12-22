using System.Text;
using System.Text.Json;

namespace Middleware.Api;

public sealed record StockRow(string Sku, string Title, int Erp, int Shopify, string Status, string? Note);

public sealed class Desk
{
    private const int MaxOrders = 40;
    private readonly string _secret;
    private StandInShopify _shop = null!;
    private int _next;
    private byte[]? _lastBody;
    private string? _lastId;

    public Desk(string? secret = null)
    {
        _secret = secret ?? "demo-webhook-secret";
        Reset();
    }

    public SemaphoreSlim Gate { get; } = new(1, 1);
    public StandInErp Erp { get; private set; } = null!;
    public OrderPipeline Pipeline { get; private set; } = null!;
    public ShopifyClient Shopify { get; private set; } = null!;
    public List<StockRow> Stock { get; private set; } = [];

    public void Reset()
    {
        _shop = new StandInShopify(TimeProvider.System);
        Shopify = new ShopifyClient(new HttpClient(_shop) { BaseAddress = new Uri("https://stand-in.myshopify.test/") });
        Erp = new StandInErp();
        Pipeline = new OrderPipeline(Erp, _secret);
        Stock = [];
        _next = 1041;
        (_lastBody, _lastId) = (null, null);
        Send("normal");
    }

    public bool Send(string scenario)
    {
        if (scenario == "redeliver")
        {
            if (_lastBody is null) return false;
            Pipeline.Receive(_lastBody, Pipeline.Sign(_lastBody), _lastId);
            return true;
        }
        List<OrderLine> lines = scenario switch
        {
            "normal" or "forged" => [new("TENT-2P", 1), new("BAG-20F", 2)],
            "unknown-sku" => [new("LAMP-H", 1), new("STOVE-C", 1)],
            "erp-down" => [new("POLE-TR", 2)],
            "erp-timeout" => [new("STOVE-C", 3)],
            _ => [],
        };
        if (lines.Count == 0 || Pipeline.Orders.Count >= MaxOrders) return false;
        Erp.NextFault = scenario switch { "erp-down" => ErpFault.Down, "erp-timeout" => ErpFault.TimeoutAfterSave, _ => ErpFault.None };
        var n = _next++;
        var customers = new[] { "A. Rivera", "J. Okafor", "M. Lindqvist", "S. Haddad", "T. Nguyen" };
        var order = new ShopOrder(820000000 + n, $"#{n}", customers[n % customers.Length], lines);
        var body = Encoding.UTF8.GetBytes(JsonSerializer.Serialize(order, new JsonSerializerOptions { PropertyNamingPolicy = JsonNamingPolicy.CamelCase }));
        var id = Guid.NewGuid().ToString();
        var signature = scenario == "forged" ? "bm90LXRoZS1yaWdodC1zaWduYXR1cmU=" : Pipeline.Sign(body);
        if (Pipeline.Receive(body, signature, id) == Intake.Accepted) (_lastBody, _lastId) = (body, id);
        return true;
    }

    public async Task CompareStockAsync()
    {
        var variants = await Shopify.VariantsAsync();
        Stock = variants.Select(v =>
        {
            var erp = Erp.Stock.GetValueOrDefault(v.Sku);
            return new StockRow(v.Sku, v.Title, erp, v.Available, erp == v.Available ? "match" : "drift", null);
        }).ToList();
    }

    public async Task PushStockAsync()
    {
        var variants = await Shopify.VariantsAsync();
        var rows = new List<StockRow>();
        foreach (var v in variants)
        {
            var erp = Erp.Stock.GetValueOrDefault(v.Sku);
            if (erp == v.Available) { rows.Add(new(v.Sku, v.Title, erp, v.Available, "match", null)); continue; }
            var errors = await Shopify.SetAvailableAsync(v.InventoryItemId, erp);
            rows.Add(errors.Count == 0
                ? new(v.Sku, v.Title, erp, erp, "updated", null)
                : new(v.Sku, v.Title, erp, v.Available, "rejected", string.Join(" ", errors)));
        }
        Stock = rows;
    }
}
