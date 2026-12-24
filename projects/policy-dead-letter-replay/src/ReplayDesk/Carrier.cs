namespace ReplayDesk;

public sealed record CarrierRecord(string Ref, string Policy, int Sequence, decimal AnnualPremium, DateOnly Effective, bool Voided = false);

public enum CarrierAnswer { Accepts, AcceptsThenTimesOut, Refuses }

public sealed class CarrierUnavailable(string message) : Exception(message);

/// <summary>The issuing carrier's API, simulated. Like many partner APIs it stores whatever it accepts and does not notice a second copy.</summary>
public sealed class CarrierApi
{
    private readonly Queue<CarrierAnswer> _next = new();
    private int _lastRef = 1000;

    public List<CarrierRecord> Records { get; } = [];
    public CarrierAnswer Otherwise { get; private set; }

    /// <summary>The next calls get these answers in turn, every call after them gets the last argument.</summary>
    public void Script(IEnumerable<CarrierAnswer> next, CarrierAnswer otherwise)
    {
        _next.Clear();
        foreach (var a in next) _next.Enqueue(a);
        Otherwise = otherwise;
    }

    public string Submit(PolicyTxn t)
    {
        var answer = _next.TryDequeue(out var scripted) ? scripted : Otherwise;
        if (answer == CarrierAnswer.Refuses) throw new CarrierUnavailable("Carrier API answered 503. Nothing was accepted.");
        string id;
        do id = $"CR-{++_lastRef}"; while (Records.Any(r => r.Ref == id));
        Records.Add(new(id, t.Policy, t.Sequence, t.AnnualPremium, t.Effective));
        if (answer == CarrierAnswer.AcceptsThenTimesOut) throw new CarrierUnavailable("Carrier API timed out after 30 seconds. Whether it accepted is not known.");
        return id;
    }

    public CarrierRecord? Lookup(string policy, int sequence)
    {
        if (_next.Count == 0 && Otherwise == CarrierAnswer.Refuses) throw new CarrierUnavailable("Carrier API answered 503 to the lookup.");
        return Active(policy, sequence).FirstOrDefault();
    }

    public IReadOnlyList<CarrierRecord> Active(string policy, int sequence) =>
        [.. Records.Where(r => !r.Voided && r.Policy == policy && r.Sequence == sequence)];

    public void Void(string reference)
    {
        var i = Records.FindIndex(r => r.Ref == reference);
        Records[i] = Records[i] with { Voided = true };
    }

    public CarrierApi Copy()
    {
        var c = new CarrierApi { _lastRef = _lastRef };
        c.Records.AddRange(Records);
        return c;
    }
}
