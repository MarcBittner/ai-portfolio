namespace WeatherGateway;

public record Decision(int Status, string? Reason, Subscription? Subscription, int? Limit, int? Remaining, int? RetryAfter, ApiVersion? Api);

public class Gateway(GatewayConfig initial, TimeProvider clock)
{
    public const string KeyHeader = "Ocp-Apim-Subscription-Key";
    private readonly object _lock = new();
    private readonly Dictionary<string, Queue<DateTimeOffset>> _windows = new();
    private readonly GatewayConfig _initial = initial;

    public GatewayConfig Published { get; private set; } = initial;
    public int Revision { get; private set; } = 1;

    public Decision Admit(string version, string operation, string? key)
    {
        lock (_lock)
        {
            var config = Published;
            var api = config.Apis.FirstOrDefault(a => a.Version == version);
            if (api is null || !api.Operations.Contains(operation))
                return new(404, $"{version} {operation} is not published", null, null, null, null, null);

            var sub = config.Subscriptions.FirstOrDefault(s => s.Key == key);
            if (sub is null)
                return config.RequireKey
                    ? new(401, key is null or "" ? "Subscription key is missing" : "Subscription key is not recognised", null, null, null, null, api)
                    : new(200, null, null, null, null, null, api);
            if (!sub.Active) return new(403, "Subscription is suspended", sub, null, null, null, api);

            var product = config.Products.First(p => p.Name == sub.Product);
            if (!product.Versions.Contains(version) || !product.Operations.Contains(operation))
                return new(403, $"The {product.Name} product does not include {version} {operation}", sub, null, null, null, api);

            var now = clock.GetUtcNow();
            if (!_windows.TryGetValue(sub.Key, out var window)) _windows[sub.Key] = window = new();
            while (window.Count > 0 && now - window.Peek() >= TimeSpan.FromMinutes(1)) window.Dequeue();
            if (window.Count >= product.RequestsPerMinute)
            {
                var wait = (int)Math.Ceiling((window.Peek() + TimeSpan.FromMinutes(1) - now).TotalSeconds);
                return new(429, $"Rate limit of {product.RequestsPerMinute} a minute reached", sub, product.RequestsPerMinute, 0, wait, api);
            }
            window.Enqueue(now);
            return new(200, null, sub, product.RequestsPerMinute, product.RequestsPerMinute - window.Count, null, api);
        }
    }

    public ReleaseReport Publish(GatewayConfig next)
    {
        lock (_lock)
        {
            var report = ReleaseCheck.Compare(Published, next);
            if (report.CanPublish && report.Changes.Count > 0)
            {
                Published = next;
                Revision++;
                _windows.Clear();
            }
            return report;
        }
    }

    public void Reset()
    {
        lock (_lock)
        {
            Published = _initial;
            Revision = 1;
            _windows.Clear();
        }
    }
}
