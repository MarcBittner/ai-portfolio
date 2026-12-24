using Azure.Messaging.ServiceBus;

namespace ReplayDesk;

public sealed record Approval(decimal Amount);

/// <summary>The queue, the carrier, the ledger and the decisions of one visitor.</summary>
public sealed class Workspace(Broker broker, CarrierApi carrier, Ledger ledger)
{
    public Broker Broker { get; } = broker;
    public CarrierApi Carrier { get; } = carrier;
    public Ledger Ledger { get; } = ledger;
    public bool ChecksFirst { get; set; }
    public Dictionary<long, Approval> Approvals { get; } = [];
    public List<string> Journal { get; } = [];
    public int Version { get; set; } = 1;
    public int Resends { get; set; }

    public Task Deliver() => Broker.Drain((m, a) => new ApplyPolicyTransaction(Carrier, Ledger, ChecksFirst).Run(m, a, CancellationToken.None));

    public Workspace Copy()
    {
        var c = new Workspace(Broker.Copy(), Carrier.Copy(), Ledger.Copy()) { ChecksFirst = ChecksFirst, Version = Version, Resends = Resends };
        foreach (var (k, v) in Approvals) c.Approvals[k] = v;
        c.Journal.AddRange(Journal);
        return c;
    }

    public static ServiceBusMessage Message(string body, string messageId, string session) =>
        new(body) { MessageId = messageId, SessionId = session, ContentType = "application/json" };
}
