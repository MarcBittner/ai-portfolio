namespace Underwriting.Api.Pulls;

public sealed class ProviderControls(CircuitBreakers breakers, TimeProvider time) : IProviderControls
{
    public const int MaxLatencyMs = 10_000;
    public const int MaxFailNext = 20;

    private readonly object _gate = new();
    private readonly Dictionary<string, ProviderSettings> _settings = Defaults();

    public IReadOnlyList<ProviderSettings> All
    {
        get
        {
            lock (_gate) return Sources.All.Select(s => _settings[s]).ToList();
        }
    }

    public ProviderSettings? Update(string source, bool? outage, int? failNext, int? latencyMs)
    {
        lock (_gate)
        {
            if (!_settings.TryGetValue(source, out var current)) return null;
            return _settings[source] = current with
            {
                Outage = outage ?? current.Outage,
                FailNext = Math.Clamp(failNext ?? current.FailNext, 0, MaxFailNext),
                LatencyMs = Math.Clamp(latencyMs ?? current.LatencyMs, 0, MaxLatencyMs),
            };
        }
    }

    public void Clear()
    {
        lock (_gate)
        {
            foreach (var (source, settings) in Defaults()) _settings[source] = settings;
        }
        breakers.Reset();
    }

    /// <summary>What a fake provider does before answering: waits, then fails if told to.</summary>
    internal async Task Simulate(string source, CancellationToken ct)
    {
        int latencyMs;
        bool fail;
        lock (_gate)
        {
            var s = _settings[source];
            latencyMs = s.LatencyMs;
            fail = s.Outage || s.FailNext > 0;
            if (!s.Outage && s.FailNext > 0) _settings[source] = s with { FailNext = s.FailNext - 1 };
        }
        if (latencyMs > 0) await Task.Delay(TimeSpan.FromMilliseconds(latencyMs), time, ct);
        if (fail) throw new TransientProviderException("Simulated provider failure");
    }

    private static Dictionary<string, ProviderSettings> Defaults() =>
        Sources.All.ToDictionary(s => s, s => new ProviderSettings(s, false, 0, 0), StringComparer.Ordinal);
}
