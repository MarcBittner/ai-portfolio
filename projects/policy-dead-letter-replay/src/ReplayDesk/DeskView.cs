namespace ReplayDesk;

public sealed record PolicyLine(int Sequence, string Type, string Effective, decimal AnnualPremium, string Queue, IReadOnlyList<string> Carrier, decimal? Ledger, bool Late);

/// <summary>What the screen shows. All of it is read from the workspace at the moment of asking.</summary>
public static class DeskView
{
    public static object Of(Workspace w, RunReport? run = null, BlindReport? blind = null, string? notice = null)
    {
        var plan = Planner.Plan(w);
        return new
        {
            w.Version,
            Now = w.Broker.Now.UtcDateTime,
            DuplicateHours = Math.Round(w.Broker.DuplicateWindow.TotalHours, 2),
            w.ChecksFirst,
            Runnable = plan.Count(i => i.Runs),
            Unbooked = plan.Sum(i => i.Amount ?? 0),
            Items = plan.OrderBy(i => i.Step ?? int.MaxValue).Select(i => Item(w, i)),
            Policies = plan.Select(i => i.Read.Policy ?? i.Message.SessionId).Distinct().ToDictionary(p => p, p => Lines(w, plan, p)),
            Journal = w.Journal.AsEnumerable().Reverse().Take(100),
            Run = run,
            Blind = blind,
            Notice = notice,
        };
    }

    private static object Item(Workspace w, PlanItem i)
    {
        var resend = i.Runs && i.Verdict != Verdict.Settle ? Runner.Resend(i, "new") : null;
        return new
        {
            Id = i.Message.Number,
            i.Message.MessageId,
            Policy = i.Read.Policy ?? i.Message.SessionId,
            i.Read.Sequence,
            Program = i.Read.Txn?.Program,
            Type = i.Read.Txn?.Type.ToString(),
            Effective = i.Read.Txn?.Effective,
            AnnualPremium = i.Read.Txn?.AnnualPremium,
            Enqueued = i.Message.Enqueued.UtcDateTime,
            i.Message.Deliveries,
            i.Message.Reason,
            i.Message.Description,
            FunctionLog = i.Message.FunctionLog is null ? null : Runner.Failures(i.Message),
            i.CanRepair,
            i.Message.Body,
            Repaired = i.Message.BodyAsReceived is not null,
            i.Verdict,
            i.Why,
            i.Step,
            i.Amount,
            i.OnLedger,
            Carrier = (i.CarrierRecords ?? (i.Read is { Policy: { } p, Sequence: { } n } ? w.Carrier.Active(p, n) : [])).Select(r => r.Ref),
            OldIdDropped = w.Broker.WouldDrop(i.Message.MessageId),
            Headers = resend?.ApplicationProperties,
        };
    }

    private static List<PolicyLine> Lines(Workspace w, IReadOnlyList<PlanItem> plan, string policy)
    {
        var queue = plan.Where(i => i.Read.Policy == policy && i.Read.Sequence is not null).ToLookup(i => i.Read.Sequence!.Value);
        var ledger = (w.Ledger.Find(policy)?.Entries ?? []).ToLookup(e => e.Sequence);
        var carrier = w.Carrier.Records.Where(r => r.Policy == policy).ToLookup(r => r.Sequence);
        var highest = queue.Select(g => g.Key).Concat(ledger.Select(g => g.Key)).Concat(carrier.Select(g => g.Key)).DefaultIfEmpty(0).Max();
        return [.. Enumerable.Range(1, highest).Select(n =>
        {
            var (q, l, c) = (queue[n].FirstOrDefault(i => i.Read.Txn is not null)?.Read.Txn, ledger[n].FirstOrDefault(), carrier[n].FirstOrDefault());
            return new PolicyLine(n, q?.Type.ToString() ?? l?.Type.ToString() ?? (queue[n].Any() ? "Cannot be read" : c is null ? "Never seen" : "Known to the carrier only"),
                (q?.Effective ?? l?.Effective ?? c?.Effective)?.ToString("yyyy-MM-dd") ?? "", q?.AnnualPremium ?? l?.AnnualPremium ?? c?.AnnualPremium ?? 0,
                queue[n].Any() ? queue[n].Count() > 1 ? $"Dead letter, {queue[n].Count()} copies" : "Dead letter" : "",
                [.. carrier[n].Select(r => r.Voided ? $"{r.Ref} (void)" : r.Ref)], ledger[n].Any() ? ledger[n].Sum(e => e.Amount) : null, l?.OutOfSequence ?? false);
        })];
    }
}
