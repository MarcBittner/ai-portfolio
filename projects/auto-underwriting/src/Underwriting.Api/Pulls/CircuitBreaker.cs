namespace Underwriting.Api.Pulls;

public sealed class CircuitBreaker(int failureThreshold, TimeSpan openFor, TimeProvider time)
{
    public readonly record struct Permit(long Generation, bool IsProbe);

    private readonly object _gate = new();
    private long _generation;
    private int _failures;
    private long? _openedAt;
    private bool _probing;

    public Permit? TryEnter()
    {
        lock (_gate)
        {
            if (_openedAt is not long openedAt) return new Permit(_generation, false);
            if (_probing || time.GetElapsedTime(openedAt) < openFor) return null;
            _probing = true;
            return new Permit(_generation, true);
        }
    }

    public void Succeeded(Permit permit)
    {
        lock (_gate)
        {
            // A call admitted before the last state change says nothing about the current one.
            if (permit.Generation != _generation) return;
            if (permit.IsProbe) Close();
            else _failures = 0;
        }
    }

    public void Failed(Permit permit)
    {
        lock (_gate)
        {
            if (permit.Generation != _generation) return;
            if (!permit.IsProbe && ++_failures < failureThreshold) return;
            Close();
            _openedAt = time.GetTimestamp();
        }
    }

    /// <summary>No verdict on the source (the caller gave up, or the failure was not the source's); a probe slot is handed back.</summary>
    public void Abandoned(Permit permit)
    {
        lock (_gate)
        {
            if (permit.Generation == _generation && permit.IsProbe) _probing = false;
        }
    }

    public void Reset()
    {
        lock (_gate) Close();
    }

    private void Close()
    {
        _generation++;
        _failures = 0;
        _openedAt = null;
        _probing = false;
    }
}

public sealed class CircuitBreakers(Microsoft.Extensions.Options.IOptions<PullOptions> options, TimeProvider time)
{
    private readonly Dictionary<string, CircuitBreaker> _bySource = Sources.All.ToDictionary(
        s => s,
        _ => new CircuitBreaker(options.Value.BreakerFailures, TimeSpan.FromSeconds(options.Value.BreakerOpenSeconds), time),
        StringComparer.Ordinal);

    public CircuitBreaker For(string source) => _bySource[source];

    public void Reset()
    {
        foreach (var breaker in _bySource.Values) breaker.Reset();
    }
}
