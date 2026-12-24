using Azure.Messaging.ServiceBus;
using Microsoft.Azure.Functions.Worker;

namespace ReplayDesk;

/// <summary>Application properties the desk puts on a message it sends again.</summary>
public static class ReplayHeaders
{
    public const string Of = "replay-of";
    public const string CarrierRef = "replay-carrier-ref";
    public const string OutOfSequence = "replay-out-of-sequence";
}

/// <summary>
/// The function under the queue: tell the carrier, then book the premium, then complete the message.
/// An exception leaves the message unsettled, so Service Bus delivers it again until MaxDeliveryCount.
/// </summary>
public sealed class ApplyPolicyTransaction(CarrierApi carrier, Ledger ledger, bool checksFirst)
{
    public const string QueueName = "policy-transactions";

    [Function(nameof(ApplyPolicyTransaction))]
    public async Task Run(
        [ServiceBusTrigger(QueueName, Connection = "ServiceBus", IsSessionsEnabled = true, AutoCompleteMessages = false)] ServiceBusReceivedMessage message,
        ServiceBusMessageActions actions,
        CancellationToken cancel)
    {
        var read = TxnReader.Read(message.Body.ToString());
        if (read.Txn is not { } txn)
        {
            // Retrying cannot repair a bad body, so it goes to the dead letter queue on the first delivery.
            await actions.DeadLetterMessageAsync(message, null, "InvalidTransaction", string.Join(" ", read.Errors), cancel);
            return;
        }

        if (checksFirst && ledger.Find(txn.Policy)?.Has(txn.Sequence) == true)
        {
            await actions.CompleteMessageAsync(message, cancel);
            return;
        }

        var outOfSequence = message.ApplicationProperties.TryGetValue(ReplayHeaders.OutOfSequence, out var o) && o is true;
        if (outOfSequence) ledger.CheckOutOfSequence(txn);
        else ledger.CheckCanBook(txn);

        if (message.ApplicationProperties.TryGetValue(ReplayHeaders.CarrierRef, out var known))
        {
            if (carrier.Active(txn.Policy, txn.Sequence).All(r => r.Ref != known as string))
                throw new BookingRefused($"The carrier has no record {known} for {txn.Policy} transaction {txn.Sequence}.");
        }
        else if (!checksFirst || carrier.Lookup(txn.Policy, txn.Sequence) is null)
        {
            carrier.Submit(txn);
        }

        if (outOfSequence) ledger.BookOutOfSequence(txn, message.MessageId);
        else ledger.Book(txn, message.MessageId);

        await actions.CompleteMessageAsync(message, cancel);
    }
}
