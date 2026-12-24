namespace ReplayDesk;

/// <summary>SendAgain, LedgerOnly and Settle can be carried out by the desk. The others wait for a person.</summary>
public enum Verdict { SendAgain, LedgerOnly, Settle, Approve, VoidExtra, Fix, Hold, Wait }

public sealed record PlanItem(
    StoredMessage Message, ReadResult Read, Verdict Verdict, string Why, int? Step = null, decimal? Amount = null,
    string? CarrierRef = null, bool OutOfSequence = false, IReadOnlyList<CarrierRecord>? CarrierRecords = null, bool OnLedger = false,
    bool Conflict = false)
{
    public bool CanRepair => Verdict == Verdict.Fix || Conflict;
    public bool Runs => Verdict is Verdict.SendAgain or Verdict.LedgerOnly or Verdict.Settle;
}

/// <summary>
/// Decides for each dead letter whether it may go back, from what the carrier and the ledger already hold.
/// Each policy is played forward on a copy of the ledger, so a later message is judged as if the earlier ones had gone through.
/// </summary>
public static class Planner
{
    public static IReadOnlyList<PlanItem> Plan(Workspace w)
    {
        var step = 0;
        return [.. w.Broker.DeadLetters
            .Select(m => (Message: m, Read: TxnReader.Read(m.Body)))
            .GroupBy(d => d.Read.Policy ?? d.Message.SessionId)
            .OrderBy(g => g.Min(d => d.Message.Enqueued)).ThenBy(g => g.Key, StringComparer.Ordinal)
            .SelectMany(g => PlanPolicy(w, g.Key, [.. g.OrderBy(d => d.Read.Sequence ?? 0).ThenBy(d => d.Message.Enqueued).ThenBy(d => d.Message.Number)]))
            .Select(i => i.Runs ? i with { Step = ++step } : i)];
    }

    private static IEnumerable<PlanItem> PlanPolicy(Workspace w, string policy, List<(StoredMessage Message, ReadResult Read)> dead)
    {
        var projected = w.Ledger.Copy();
        string? blocker = null;
        foreach (var number in dead.GroupBy(d => d.Read.Sequence))
        {
            var readable = number.Where(d => d.Read.Txn is not null).ToList();
            foreach (var d in number.Where(d => d.Read.Txn is null))
            {
                yield return new(d.Message, d.Read, Verdict.Fix, string.Join(" ", d.Read.Errors));
                if (readable.Count == 0)
                    blocker ??= number.Key is null ? "a message of this policy cannot be read, so its place is unknown" : $"transaction {number.Key} must be repaired first";
            }
            if (readable.Count == 0) continue;

            if (readable.Select(d => d.Read.Txn).Distinct().Count() > 1)
            {
                foreach (var d in readable)
                    yield return new(d.Message, d.Read, Verdict.Hold, $"There are different versions of {policy} transaction {number.Key} here. Ask the program which one is right, then repair the other to match.", Conflict: true);
                blocker ??= $"transaction {number.Key} exists in different versions";
                continue;
            }

            var first = Judge(w, projected, readable[0].Message, readable[0].Read, blocker);
            yield return first;
            if (!first.Runs) blocker ??= $"transaction {number.Key} is not settled yet";

            foreach (var copy in readable.Skip(1))
                yield return first.Runs
                    ? new(copy.Message, copy.Read, Verdict.Settle, $"The same transaction as message {readable[0].Message.MessageId}, sent twice under two message IDs. One is enough.")
                    : new(copy.Message, copy.Read, Verdict.Wait, $"A copy of message {readable[0].Message.MessageId}. It can go once that one is settled.");
        }
    }

    private static PlanItem Judge(Workspace w, Ledger projected, StoredMessage m, ReadResult read, string? blocker)
    {
        var t = read.Txn!;
        var records = w.Carrier.Active(t.Policy, t.Sequence);
        var account = w.Ledger.Find(t.Policy);
        var booked = account?.Entries.FirstOrDefault(e => e.Sequence == t.Sequence);
        PlanItem Item(Verdict v, string why, decimal? amount = null, string? carrierRef = null, bool late = false) =>
            new(m, read, v, why, null, amount, carrierRef, late, records, booked is not null);

        if (records.Count > 1)
            return Item(Verdict.VoidExtra, $"The carrier holds {records.Count} records of this one transaction ({string.Join(", ", records.Select(r => r.Ref))}). Void the extra, then go on.");
        var record = records.SingleOrDefault();
        if (record is not null && (record.AnnualPremium != t.AnnualPremium || record.Effective != t.Effective))
            return Item(Verdict.Hold, $"The carrier stored {record.AnnualPremium:$#,##0.##} a year from {record.Effective:MMM d, yyyy} as {record.Ref}. The message says {t.AnnualPremium:$#,##0.##} from {t.Effective:MMM d, yyyy}.");

        if (booked is not null)
        {
            if (booked.AnnualPremium != t.AnnualPremium || booked.Effective != t.Effective)
                return Item(Verdict.Hold, $"The ledger booked {booked.AnnualPremium:$#,##0.##} a year from {booked.Effective:MMM d, yyyy} for this number. The message says something else.");
            return record is null
                ? Item(Verdict.Hold, "It is on the ledger, but the carrier has no record of it. Ask the carrier before anything is sent.")
                : Item(Verdict.Settle, $"Its work is done: the carrier has it as {record.Ref} and the ledger booked {booked.Amount:$#,##0.00;-$#,##0.00}. Only the last step, completing the message, was lost.");
        }

        if (blocker is not null) return Item(Verdict.Wait, $"It has to wait: {blocker}.");

        var ahead = projected.Find(t.Policy);
        var missing = Enumerable.Range(1, t.Sequence - 1).Where(n => ahead?.Has(n) != true).ToList();
        if (missing.Count > 0)
            return Item(Verdict.Hold, $"Transaction {string.Join(", ", missing)} of this policy was never seen: not on the ledger and not on this queue. Ask the program to send it.");

        var later = account?.After(t.Sequence);
        LedgerEntry entry;
        try
        {
            if (later is null && ahead is not null && t.Effective < ahead.Entries.Max(e => e.Effective))
                return Item(Verdict.Hold, $"It takes effect on {t.Effective:MMM d, yyyy}, before the change ahead of it. An underwriter has to price that.");
            entry = later is null ? projected.Book(t, m.MessageId) : Price(ahead!, t);
        }
        catch (BookingRefused e) { return Item(Verdict.Hold, e.Message + " An underwriter has to decide."); }

        if (later is not null)
        {
            var days = later.Effective.DayNumber - t.Effective.DayNumber;
            var why = $"Transaction {later.Sequence} was booked without this one. Sent back as it is, it would set the policy back to {t.AnnualPremium:$#,##0.##} a year. It is owed only for the {days} days from {t.Effective:MMM d, yyyy} to {later.Effective:MMM d, yyyy}.";
            if (!w.Approvals.TryGetValue(m.Number, out var approval) || approval.Amount != entry.Amount)
                return Item(Verdict.Approve, why, entry.Amount, record?.Ref, true);
            projected.BookOutOfSequence(t, m.MessageId);
            return Item(Verdict.SendAgain, "Approved. " + why, entry.Amount, record?.Ref, true);
        }

        if (record is not null && !w.ChecksFirst)
            return Item(Verdict.LedgerOnly, $"The carrier accepted it as {record.Ref} before the call failed. Sent back as it is, the carrier would get it twice. Only the ledger is still missing.", entry.Amount, record.Ref);
        if (record is not null)
            return Item(Verdict.SendAgain, $"The carrier has it as {record.Ref}. The function looks that up first, so only the ledger is written.", entry.Amount);
        var waited = w.Broker.DeadLetters.Any(d => d.Number != m.Number && TxnReader.Read(d.Body) is { Txn: { } o } && o.Policy == t.Policy && o.Sequence < t.Sequence);
        return Item(Verdict.SendAgain, "Neither the carrier nor the ledger has it." + (waited ? " It must follow the one ahead of it." : ""), entry.Amount);
    }

    private static LedgerEntry Price(PolicyAccount account, PolicyTxn t)
    {
        var trial = new Ledger();
        trial.Put(account.Copy());
        return trial.BookOutOfSequence(t, "");
    }
}
