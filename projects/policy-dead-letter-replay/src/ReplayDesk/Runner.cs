using static ReplayDesk.CarrierAnswer;

namespace ReplayDesk;

public enum CarrierToday { Up, TimesOutOnSecondCall, Down }
public enum StepResult { Done, Failed, NotStarted }
public sealed record RunStep(int Step, string MessageId, string Policy, int? Sequence, Verdict Verdict, StepResult Result, string Text);
public sealed record RunReport(bool Finished, string Summary, IReadOnlyList<RunStep> Steps);

/// <summary>
/// Carries out the plan one message at a time. A dead letter is removed only after the carrier and the ledger
/// were read again and show what the plan forecast. The first step that does not stops the run.
/// </summary>
public static class Runner
{
    public static async Task<RunReport> Run(Workspace w, CarrierToday carrier)
    {
        var todo = Planner.Plan(w).Where(i => i.Runs).OrderBy(i => i.Step).ToList();
        var steps = new List<RunStep>();
        var stopped = false;
        w.Carrier.Script(carrier == CarrierToday.TimesOutOnSecondCall ? [Accepts, AcceptsThenTimesOut] : [], carrier == CarrierToday.Up ? Accepts : Refuses);
        foreach (var item in todo)
        {
            var (result, text) = stopped ? (StepResult.NotStarted, "Not started. Nothing was sent.") : await Do(w, item);
            stopped |= result == StepResult.Failed;
            steps.Add(new(item.Step!.Value, item.Message.MessageId, item.Read.Policy ?? item.Message.SessionId, item.Read.Sequence, item.Verdict, result, text));
            if (result != StepResult.NotStarted) w.Journal.Add($"{(result == StepResult.Done ? "Done" : "Stopped")}: {item.Message.MessageId}. {text}");
        }
        w.Carrier.Script([], Accepts);
        var done = steps.Count(s => s.Result == StepResult.Done);
        return new(!stopped, stopped
            ? $"Stopped at step {done + 1} of {steps.Count}. {done} done, {steps.Count - done - 1} not started. The plan below was worked out again from what the carrier and the ledger hold now."
            : $"{done} step{(done == 1 ? "" : "s")} done and checked. {w.Broker.DeadLetters.Count} left on the dead letter queue.", steps);
    }

    private static async Task<(StepResult, string)> Do(Workspace w, PlanItem item)
    {
        var original = item.Message;
        if (item.Verdict == Verdict.Settle)
        {
            w.Broker.DeadLetters.RemoveAll(d => d.Number == original.Number);
            return (StepResult.Done, "Removed from the dead letter queue. Nothing was sent.");
        }

        var txn = item.Read.Txn!;
        // An ID that is on the queue or was used lately would be dropped, or mistaken for another message.
        string id;
        do id = NewId(++w.Resends, original.MessageId); while (w.Broker.WouldDrop(id) || w.Broker.DeadLetters.Any(d => d.MessageId == id));
        w.Broker.Send(Resend(item, id));
        await w.Deliver();

        var entry = w.Ledger.Find(txn.Policy)?.Entries.FirstOrDefault(e => e.MessageId == id);
        var records = w.Carrier.Active(txn.Policy, txn.Sequence);
        if (entry?.Amount == item.Amount && records.Count == 1)
        {
            w.Broker.DeadLetters.RemoveAll(d => d.Number == original.Number);
            return (StepResult.Done, $"Sent as {id}. Checked: carrier record {records[0].Ref}, ledger {entry!.Amount:$#,##0.00;-$#,##0.00}, as forecast.");
        }

        var failure = Failures(w.Broker.DeadLetters.FirstOrDefault(d => d.MessageId == id));
        // The original is still on the dead letter queue, so the failed resend would only be a second copy of it.
        w.Broker.DeadLetters.RemoveAll(d => d.MessageId == id);
        return (StepResult.Failed, (failure ?? "The result is not what the plan forecast.") +
            $" After {Broker.MaxDeliveryCount} deliveries the carrier shows {records.Count} record{(records.Count == 1 ? "" : "s")} and the ledger {(entry is null ? "nothing" : $"{entry.Amount:$#,##0.00;-$#,##0.00}")}. The original stays on the dead letter queue.");
    }

    /// <summary>What the function logged, first failure first, each once.</summary>
    public static string? Failures(StoredMessage? m) => m is null ? null : m.FunctionLog is { Count: > 0 } log ? string.Join(" Then: ", log.Distinct()) : m.Description;

    public static Azure.Messaging.ServiceBus.ServiceBusMessage Resend(PlanItem item, string id)
    {
        var m = Workspace.Message(item.Message.Body, id, item.Read.Txn!.Policy);
        // Marks of an earlier replay belong to that replay. This plan sets its own.
        foreach (var (k, v) in item.Message.Properties.Where(p => p.Key is not (ReplayHeaders.Of or ReplayHeaders.CarrierRef or ReplayHeaders.OutOfSequence))) m.ApplicationProperties[k] = v;
        m.ApplicationProperties[ReplayHeaders.Of] = item.Message.MessageId;
        if (item.CarrierRef is not null) m.ApplicationProperties[ReplayHeaders.CarrierRef] = item.CarrierRef;
        if (item.OutOfSequence) m.ApplicationProperties[ReplayHeaders.OutOfSequence] = true;
        return m;
    }

    /// <summary>Service Bus allows 128 characters for a message ID.</summary>
    public static string NewId(int count, string original) => $"r{count}.{original}" is { Length: > 128 } id ? id[..128] : $"r{count}.{original}";
}
