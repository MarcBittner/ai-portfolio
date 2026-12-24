namespace ReplayDesk;

/// <summary>A request the desk will not carry out, with the reason in words for the person who asked.</summary>
public sealed class DeskRefused(string message) : Exception(message);

public static class DeskActions
{
    public const int MaxBody = 8_000;

    public static void Approve(Workspace w, long number, decimal amount)
    {
        var item = Find(w, number);
        if (item.Verdict != Verdict.Approve) throw new DeskRefused("This message does not wait for an approval.");
        if (item.Amount != amount) throw new DeskRefused($"The amount is now {item.Amount:$#,##0.00;-$#,##0.00}. Read it again before you approve.");
        w.Approvals[number] = new(amount);
        w.Journal.Add($"Approved: {item.Message.MessageId} may be booked out of sequence for {amount:$#,##0.00;-$#,##0.00}.");
    }

    public static void Void(Workspace w, long number, string reference)
    {
        var item = Find(w, number);
        if (item.Verdict != Verdict.VoidExtra || item.CarrierRecords!.All(r => r.Ref != reference))
            throw new DeskRefused($"{reference} is not an extra record of this message.");
        w.Carrier.Void(reference);
        w.Journal.Add($"Voided at the carrier: {reference}, an extra record of {item.Message.MessageId}.");
    }

    public static void Repair(Workspace w, long number, string body)
    {
        var item = Find(w, number);
        if (!item.CanRepair) throw new DeskRefused("Only a message that cannot be read, or that exists in different versions, can be changed.");
        if (body.Length > MaxBody) throw new DeskRefused($"The body is longer than {MaxBody:#,##0} characters.");
        var read = TxnReader.Read(body);
        if (read.Txn is not { } txn) throw new DeskRefused(string.Join(" ", read.Errors));
        if (txn.Policy != (item.Read.Policy ?? item.Message.SessionId) || (item.Read.Sequence is { } n && n != txn.Sequence))
            throw new DeskRefused("A repair keeps the policy and the sequence number. This would turn the message into another transaction.");
        var i = w.Broker.DeadLetters.FindIndex(d => d.Number == number);
        w.Broker.DeadLetters[i] = item.Message with { Body = body, BodyAsReceived = item.Message.BodyAsReceived ?? item.Message.Body };
        w.Journal.Add($"Repaired: the body of {item.Message.MessageId}. The message as received is kept.");
    }

    private static PlanItem Find(Workspace w, long number) =>
        Planner.Plan(w).FirstOrDefault(i => i.Message.Number == number) ?? throw new DeskRefused("This message is no longer on the dead letter queue.");
}
