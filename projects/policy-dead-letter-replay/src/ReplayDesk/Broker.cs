using Azure.Messaging.ServiceBus;
using Microsoft.Azure.Functions.Worker;

namespace ReplayDesk;

public sealed record StoredMessage(
    long Number, string MessageId, string SessionId, DateTimeOffset Enqueued, string Body,
    IReadOnlyDictionary<string, object> Properties, int Deliveries = 0, string? Reason = null, string? Description = null,
    string? BodyAsReceived = null, IReadOnlyList<string>? FunctionLog = null);

/// <summary>
/// One Service Bus queue in memory: sessions, delivery count, dead letter queue and duplicate detection.
/// QueueBehaviourTests holds it to the same tests as Microsoft's Service Bus emulator.
/// </summary>
public sealed class Broker(TimeSpan duplicateWindow)
{
    public const int MaxDeliveryCount = 10;

    private readonly Dictionary<string, DateTimeOffset> _seen = new(StringComparer.OrdinalIgnoreCase);
    private readonly HashSet<string> _loseLock = [];
    private long _number;

    public TimeSpan DuplicateWindow { get; } = duplicateWindow;
    public DateTimeOffset Now { get; set; }
    public List<StoredMessage> Active { get; } = [];
    public List<StoredMessage> DeadLetters { get; } = [];

    /// <summary>True while a message with this ID would be swallowed. Service Bus gives the sender no sign of it.</summary>
    public bool WouldDrop(string messageId) => _seen.TryGetValue(messageId, out var at) && Now - at < DuplicateWindow;

    public void Send(ServiceBusMessage m)
    {
        if (WouldDrop(m.MessageId)) return;
        _seen[m.MessageId] = Now;
        Active.Add(new(++_number, m.MessageId, m.SessionId, Now, m.Body.ToString(), new Dictionary<string, object>(m.ApplicationProperties)));
    }

    public void AddDeadLetter(StoredMessage m)
    {
        DeadLetters.Add(m with { Number = ++_number });
        if (!_seen.TryGetValue(m.MessageId, out var at) || at < m.Enqueued) _seen[m.MessageId] = m.Enqueued;
    }

    /// <summary>The next time this message is completed, its lock has already run out.</summary>
    public void LoseLockOnce(string messageId) => _loseLock.Add(messageId);

    /// <summary>Delivers until the queue is empty. A session holds its later messages back until the one at its head is settled.</summary>
    public async Task Drain(Func<ServiceBusReceivedMessage, ServiceBusMessageActions, Task> handler)
    {
        while (Active.Count > 0)
        {
            var m = Active[0] with { Deliveries = Active[0].Deliveries + 1 };
            Active[0] = m;
            var actions = new Settlement(this, m.Number);
            string? failure = null;
            try { await handler(Received(m), actions); }
            catch (Exception e) { failure = e.Message; }
            if (actions.Settled || Active.Count == 0 || Active[0].Number != m.Number) continue;
            // Service Bus never learns why the function failed. That is only in the function's own log.
            Active[0] = m = m with { FunctionLog = [.. m.FunctionLog ?? [], failure ?? "The function returned without settling the message."] };
            if (m.Deliveries >= MaxDeliveryCount)
                DeadLetter(m, "MaxDeliveryCountExceeded", $"Message could not be consumed after {MaxDeliveryCount} delivery attempts.");
        }
    }

    public Broker Copy()
    {
        var c = new Broker(DuplicateWindow) { Now = Now, _number = _number };
        c.Active.AddRange(Active);
        c.DeadLetters.AddRange(DeadLetters);
        foreach (var (k, v) in _seen) c._seen[k] = v;
        return c;
    }

    private void DeadLetter(StoredMessage m, string reason, string description)
    {
        Active.RemoveAll(x => x.Number == m.Number);
        DeadLetters.Add(m with { Reason = reason, Description = description });
    }

    private static ServiceBusReceivedMessage Received(StoredMessage m) => ServiceBusModelFactory.ServiceBusReceivedMessage(
        body: BinaryData.FromString(m.Body), messageId: m.MessageId, sessionId: m.SessionId, deliveryCount: m.Deliveries,
        sequenceNumber: m.Number, enqueuedTime: m.Enqueued, properties: m.Properties.ToDictionary(p => p.Key, p => p.Value));

    private sealed class Settlement(Broker broker, long number) : ServiceBusMessageActions
    {
        public bool Settled { get; private set; }

        public override Task CompleteMessageAsync(ServiceBusReceivedMessage message, CancellationToken cancellationToken = default)
        {
            if (broker._loseLock.Remove(message.MessageId))
                throw new ServiceBusException("The lock supplied is invalid. Either the lock expired, or the message has already been removed from the queue.", ServiceBusFailureReason.MessageLockLost);
            broker.Active.RemoveAll(x => x.Number == number);
            Settled = true;
            return Task.CompletedTask;
        }

        public override Task DeadLetterMessageAsync(ServiceBusReceivedMessage message, Dictionary<string, object>? propertiesToModify = null,
            string? deadLetterReason = null, string? deadLetterErrorDescription = null, CancellationToken cancellationToken = default)
        {
            broker.DeadLetter(broker.Active.Single(x => x.Number == number), deadLetterReason ?? "", deadLetterErrorDescription ?? "");
            Settled = true;
            return Task.CompletedTask;
        }
    }
}
