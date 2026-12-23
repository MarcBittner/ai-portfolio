namespace WeatherGateway;

public record Call(DateTimeOffset At, string Id, string Customer, string Version, string Operation, int Status, double Ms);

public class Telemetry(TimeProvider clock)
{
    private const int Keep = 500;
    private readonly object _lock = new();
    private readonly Queue<Call> _calls = new();

    public void Record(Call call)
    {
        lock (_lock)
        {
            _calls.Enqueue(call);
            while (_calls.Count > Keep) _calls.Dequeue();
        }
    }

    public void Clear()
    {
        lock (_lock) _calls.Clear();
    }

    public object Snapshot()
    {
        List<Call> recent;
        lock (_lock) recent = _calls.Where(c => clock.GetUtcNow() - c.At < TimeSpan.FromMinutes(15)).ToList();
        var customers = recent.GroupBy(c => c.Customer).OrderBy(g => g.Key).Select(g =>
        {
            var ms = g.Select(c => c.Ms).Order().ToList();
            return new
            {
                customer = g.Key,
                requests = g.Count(),
                succeeded = g.Count(c => c.Status < 400),
                refused = g.Count(c => c.Status is 401 or 403 or 404),
                throttled = g.Count(c => c.Status == 429),
                p95Ms = Math.Round(ms[(int)Math.Ceiling(ms.Count * 0.95) - 1], 1),
            };
        }).ToList();
        return new { customers, alerts = Alerts(recent), calls = recent.AsEnumerable().Reverse().Take(8) };
    }

    public static List<string> Alerts(IReadOnlyCollection<Call> calls)
    {
        var alerts = new List<string>();
        foreach (var g in calls.GroupBy(c => c.Customer))
        {
            if (g.Count(c => c.Status == 429) >= 3) alerts.Add($"{g.Key} is hitting its rate limit: check the plan or the client's retry loop");
            if (g.Count(c => c.Status == 401) >= 3) alerts.Add($"{g.Count(c => c.Status == 401)} calls with a missing or unknown key");
            if (g.Count(c => c.Status >= 500) >= 1) alerts.Add($"Server errors on requests from {g.Key}");
        }
        return alerts;
    }
}
