using Azure.Messaging.ServiceBus;
using Microsoft.Azure.Functions.Worker;
using ReplayDesk;

namespace ReplayDeskTests;

public sealed record Dead(string MessageId, string? SessionId, string? Reason, string? Description, int Deliveries, string Body);

public interface IQueue : IAsyncDisposable
{
    Task Send(ServiceBusMessage message);
    Task Deliver(string session, Func<ServiceBusReceivedMessage, ServiceBusMessageActions, Task> handler);
    Task<IReadOnlyList<Dead>> DeadLetters(string session);
}

/// <summary>
/// The same tests for the queue in memory and, when SERVICEBUS_EMULATOR holds a connection string, for Microsoft's Service Bus emulator.
/// The emulator needs a queue policy-transactions with sessions, duplicate detection and a maximum of 10 deliveries.
/// </summary>
public class QueueBehaviourTests
{
    private readonly string _run = Guid.NewGuid().ToString("N")[..8];

    public static TheoryData<string> Queues()
    {
        var data = new TheoryData<string> { "memory" };
        if (Environment.GetEnvironmentVariable("SERVICEBUS_EMULATOR") is { Length: > 0 }) data.Add("emulator");
        return data;
    }

    private static IQueue Open(string kind) => kind == "memory" ? new MemoryQueue() : new EmulatorQueue(Environment.GetEnvironmentVariable("SERVICEBUS_EMULATOR")!);

    private ServiceBusMessage Message(string id, string session, string body = "{}") => Workspace.Message(body, $"{_run}-{id}", $"{_run}-{session}");

    [Theory, MemberData(nameof(Queues))]
    public async Task A_message_that_keeps_failing_is_dead_lettered_after_ten_deliveries_and_only_then_the_next_one_comes(string kind)
    {
        await using var q = Open(kind);
        await q.Send(Message("a", "s"));
        await q.Send(Message("b", "s"));
        var seen = new List<string>();
        await q.Deliver($"{_run}-s", async (m, actions) =>
        {
            seen.Add($"{m.MessageId[9..]}{m.DeliveryCount}");
            if (m.MessageId.EndsWith('a')) throw new InvalidOperationException("no");
            await actions.CompleteMessageAsync(m);
        });
        Assert.Equal(["a1", "a2", "a3", "a4", "a5", "a6", "a7", "a8", "a9", "a10", "b1"], seen);
        var dead = Assert.Single(await q.DeadLetters($"{_run}-s"));
        Assert.Equal($"{_run}-a", dead.MessageId);
        Assert.Equal("MaxDeliveryCountExceeded", dead.Reason);
        Assert.StartsWith("Message could not be consumed after 10 delivery attempts", dead.Description);
    }

    [Theory, MemberData(nameof(Queues))]
    public async Task A_dead_letter_sent_back_under_its_own_ID_disappears_without_an_error(string kind)
    {
        await using var q = Open(kind);
        await q.Send(Message("a", "s"));
        await q.Deliver($"{_run}-s", (m, actions) => actions.DeadLetterMessageAsync(m, null, "InvalidTransaction", "state is wrong"));
        var dead = Assert.Single(await q.DeadLetters($"{_run}-s"));
        Assert.Equal(("InvalidTransaction", "state is wrong"), (dead.Reason, dead.Description));

        var delivered = new List<string>();
        await q.Send(Message("a", "s"));
        await q.Send(Message("a", "s2"));
        await q.Send(Message("A", "s"));
        await q.Send(Message("a2", "s"));
        foreach (var s in new[] { "s", "s2" })
            await q.Deliver($"{_run}-{s}", async (m, actions) => { delivered.Add(m.MessageId); await actions.CompleteMessageAsync(m); });
        Assert.Equal([$"{_run}-a2"], delivered);
    }

    [Theory, MemberData(nameof(Queues))]
    public async Task The_function_does_not_repeat_the_carrier_call_when_the_desk_sends_the_message_again(string kind)
    {
        await using var q = Open(kind);
        var policy = $"{_run}-P";
        var (carrier, ledger) = (new CarrierApi(), new Ledger());
        Task Function(ServiceBusReceivedMessage m, ServiceBusMessageActions a) => new ApplyPolicyTransaction(carrier, ledger, false).Run(m, a, default);

        carrier.Script([CarrierAnswer.AcceptsThenTimesOut], CarrierAnswer.Refuses);
        await q.Send(Workspace.Message(Desk.Body(policy, 1, "NewBusiness", "2026-01-01", 3650), $"{_run}-t1", policy));
        await q.Deliver(policy, Function);
        var dead = Assert.Single(await q.DeadLetters(policy));
        Assert.Single(carrier.Records);
        Assert.Null(ledger.Find(policy));

        carrier.Script([], CarrierAnswer.Accepts);
        var w = new Workspace(new Broker(TimeSpan.FromMinutes(5)) { Now = Desk.Now }, carrier, ledger);
        w.Broker.AddDeadLetter(new(0, dead.MessageId, dead.SessionId!, Desk.Now, dead.Body, new Dictionary<string, object>()));
        var item = Planner.Plan(w).Single();
        Assert.Equal(Verdict.LedgerOnly, item.Verdict);
        await q.Send(Runner.Resend(item, Runner.NewId(1, dead.MessageId)));
        await q.Deliver(policy, Function);
        Assert.Single(carrier.Records);
        Assert.Equal(3650m, ledger.Find(policy)!.Total);
    }

    private sealed class MemoryQueue : IQueue
    {
        private readonly Broker _broker = new(TimeSpan.FromMinutes(5)) { Now = Desk.Now };
        public Task Send(ServiceBusMessage message) { _broker.Send(message); return Task.CompletedTask; }
        public Task Deliver(string session, Func<ServiceBusReceivedMessage, ServiceBusMessageActions, Task> handler) => _broker.Drain(handler);
        public Task<IReadOnlyList<Dead>> DeadLetters(string session) => Task.FromResult<IReadOnlyList<Dead>>(
            [.. _broker.DeadLetters.Where(d => d.SessionId == session).Select(d => new Dead(d.MessageId, d.SessionId, d.Reason, d.Description, d.Deliveries, d.Body))]);
        public ValueTask DisposeAsync() => ValueTask.CompletedTask;
    }

    private sealed class EmulatorQueue(string connection) : IQueue
    {
        private readonly ServiceBusClient _client = new(connection);

        public async Task Send(ServiceBusMessage message)
        {
            await using var sender = _client.CreateSender(ApplyPolicyTransaction.QueueName);
            await sender.SendMessageAsync(message);
        }

        public async Task Deliver(string session, Func<ServiceBusReceivedMessage, ServiceBusMessageActions, Task> handler)
        {
            await using var receiver = await _client.AcceptSessionAsync(ApplyPolicyTransaction.QueueName, session);
            while (await receiver.ReceiveMessageAsync(TimeSpan.FromSeconds(2)) is { } m)
            {
                var actions = new ReceiverActions(receiver);
                try { await handler(m, actions); } catch { /* the Functions host abandons the message when the function throws */ }
                if (!actions.Settled) await receiver.AbandonMessageAsync(m);
            }
        }

        public async Task<IReadOnlyList<Dead>> DeadLetters(string session)
        {
            await using var receiver = _client.CreateReceiver(ApplyPolicyTransaction.QueueName, new ServiceBusReceiverOptions { SubQueue = SubQueue.DeadLetter });
            var found = new List<ServiceBusReceivedMessage>();
            while (await receiver.PeekMessagesAsync(100) is { Count: > 0 } page) found.AddRange(page);
            return [.. found.Where(m => m.SessionId == session).Select(m => new Dead(m.MessageId, m.SessionId, m.DeadLetterReason, m.DeadLetterErrorDescription, m.DeliveryCount, m.Body.ToString()))];
        }

        public ValueTask DisposeAsync() => _client.DisposeAsync();
    }

    private sealed class ReceiverActions(ServiceBusReceiver receiver) : ServiceBusMessageActions
    {
        public bool Settled { get; private set; }

        public override async Task CompleteMessageAsync(ServiceBusReceivedMessage message, CancellationToken cancellationToken = default)
        {
            await receiver.CompleteMessageAsync(message, cancellationToken);
            Settled = true;
        }

        public override async Task DeadLetterMessageAsync(ServiceBusReceivedMessage message, Dictionary<string, object>? propertiesToModify = null,
            string? deadLetterReason = null, string? deadLetterErrorDescription = null, CancellationToken cancellationToken = default)
        {
            await receiver.DeadLetterMessageAsync(message, deadLetterReason, deadLetterErrorDescription, cancellationToken);
            Settled = true;
        }
    }
}
