namespace BillPay;

public enum Health { Up, Down, LosesReplies }

public enum SendOutcome { Accepted, Unavailable, NoReply }

public sealed class Provider(string name, string[] markets, string[] rails, decimal fee)
{
    private readonly Dictionary<string, string> _accepted = [];

    public string Name => name;
    public string[] Markets => markets;
    public string[] Rails => rails;
    public decimal Fee => fee;
    public Health Health { get; set; } = Health.Up;
    public int Failures { get; set; }
    public bool CircuitOpen => Failures >= 3;
    public int SkippedWhileOpen { get; set; }
    public int MoneyMovements => _accepted.Count;

    public (SendOutcome, string?) Send(string paymentId)
    {
        if (Health == Health.Down) return (SendOutcome.Unavailable, null);
        if (!_accepted.TryGetValue(paymentId, out var reference))
            _accepted[paymentId] = reference = $"{name[..3].ToUpperInvariant()}-{_accepted.Count + 1:D5}";
        return Health == Health.LosesReplies ? (SendOutcome.NoReply, null) : (SendOutcome.Accepted, reference);
    }

    public string? Lookup(string paymentId) => _accepted.GetValueOrDefault(paymentId);
}
