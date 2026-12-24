namespace ReplayDesk;

public enum BlindResult { Fine, Lost, FailedAgain, TwiceAtCarrier, WrongPremium, OutOfTurn }
public sealed record BlindRow(long Number, string MessageId, string Policy, BlindResult Result, string Text);
public sealed record BlindReport(IReadOnlyList<BlindRow> Rows, decimal Unbooked, decimal Misbooked, int ExtraCarrierRecords);

/// <summary>What the usual script does: send every dead letter back unchanged, then delete it. Played on a copy with the carrier working.</summary>
public static class BlindTrial
{
    public static async Task<BlindReport> Run(Workspace original)
    {
        var w = original.Copy();
        var dead = w.Broker.DeadLetters.ToList();
        var plan = Planner.Plan(original).ToDictionary(i => i.Message.Number);
        var dropped = new HashSet<long>();
        w.Broker.DeadLetters.Clear();
        foreach (var d in dead)
        {
            if (w.Broker.WouldDrop(d.MessageId)) dropped.Add(d.Number);
            var m = Workspace.Message(d.BodyAsReceived ?? d.Body, d.MessageId, d.SessionId);
            foreach (var (k, v) in d.Properties) m.ApplicationProperties[k] = v;
            w.Broker.Send(m);
        }
        await w.Deliver();

        decimal misbooked = 0;
        var rows = dead.Select(d =>
        {
            var (result, text, off) = Look(original, w, d, plan[d.Number], dropped.Contains(d.Number));
            misbooked += Math.Abs(off);
            return new BlindRow(d.Number, d.MessageId, plan[d.Number].Read.Policy ?? d.SessionId, result, text);
        }).ToList();
        var unbooked = dead.Where(d => dropped.Contains(d.Number) && plan[d.Number].Verdict != Verdict.Settle).Sum(d => plan[d.Number].Amount ?? 0);
        return new(rows, unbooked, misbooked, Extra(w) - Extra(original));
    }

    private static (BlindResult, string, decimal) Look(Workspace before, Workspace after, StoredMessage d, PlanItem item, bool dropped)
    {
        if (dropped)
            return (BlindResult.Lost, $"Lost. The same message ID was used less than {before.Broker.DuplicateWindow.TotalHours:0.##} hours ago, so duplicate detection drops it without an error.", 0);
        if (after.Broker.DeadLetters.FirstOrDefault(x => x.MessageId == d.MessageId) is { } back)
            return (BlindResult.FailedAgain, $"Back on the dead letter queue. {Runner.Failures(back)}", 0);

        var t = item.Read.Txn!;
        var records = after.Carrier.Active(t.Policy, t.Sequence).Count;
        if (records > 1)
            return (BlindResult.TwiceAtCarrier, $"The carrier {(records > before.Carrier.Active(t.Policy, t.Sequence).Count ? "now" : "still")} holds {records} records of one transaction.", 0);

        var account = after.Ledger.Find(t.Policy)!;
        var missing = Enumerable.Range(1, t.Sequence - 1).Where(n => !account.Has(n)).ToList();
        if (missing.Count > 0)
            return (BlindResult.OutOfTurn, $"Booked although transaction {string.Join(", ", missing)} is missing.", 0);
        var times = account.Entries.Count(e => e.Sequence == t.Sequence);
        if (times == 1 && item.Verdict == Verdict.Hold) return (BlindResult.OutOfTurn, $"Booked, although a person had to look first. {item.Why}", 0);
        if (times == 1 && before.Ledger.Find(t.Policy)?.After(t.Sequence) is null) return (BlindResult.Fine, "It would go through as it should.", 0);

        // Only one late message of a policy may carry the difference, or it would be counted twice.
        var owed = Premium.OfChain(account.Entries.DistinctBy(e => e.Sequence).Select(e => new PolicyTxn("", t.Policy, e.Sequence, e.Type, e.Effective, e.AnnualPremium, "")));
        var last = account.Entries[^1].MessageId == d.MessageId;
        return (BlindResult.WrongPremium,
            (times > 1 ? $"The ledger booked it {times} times." : $"The policy is back at {account.YearlyNow:$#,##0.##} a year instead of {account.Entries.MaxBy(e => e.Sequence)!.AnnualPremium:$#,##0.##}.") +
            (owed is { } o && last ? $" The ledger is off by {Math.Abs(o - account.Total):$#,##0.00}." : ""),
            owed is { } x && last ? x - account.Total : 0);
    }

    private static int Extra(Workspace w) => w.Carrier.Records.Where(r => !r.Voided).GroupBy(r => (r.Policy, r.Sequence)).Sum(g => g.Count() - 1);
}
