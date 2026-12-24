namespace ReplayDesk;

public sealed record LedgerEntry(
    int Sequence, TxnType Type, DateOnly Effective, decimal AnnualPremium, decimal Amount, string MessageId, bool OutOfSequence = false);

/// <summary>The transaction cannot be booked as things stand. The function lets it surface, so the message is retried.</summary>
public sealed class BookingRefused(string message) : Exception(message);

public static class Premium
{
    public const int TermDays = 365;

    public static int DaysLeft(DateOnly termStart, DateOnly effective) => termStart.AddDays(TermDays).DayNumber - effective.DayNumber;

    /// <summary>Pro rata: the change in yearly premium for the days it applies.</summary>
    public static decimal For(decimal yearlyChange, int days) => Math.Round(yearlyChange * days / TermDays, 2, MidpointRounding.AwayFromZero);

    /// <summary>What a policy should have booked if every transaction had arrived in order. Null when the chain has a gap or runs backwards.</summary>
    public static decimal? OfChain(IEnumerable<PolicyTxn> txns)
    {
        decimal total = 0, yearly = 0;
        var next = 1;
        DateOnly start = default, last = default;
        var ended = false;
        foreach (var t in txns.OrderBy(t => t.Sequence))
        {
            if (t.Sequence != next || ended) return null;
            if (next == 1) start = last = t.Effective;
            var days = DaysLeft(start, t.Effective);
            if (t.Effective < last || days < 0) return null;
            total += For(t.AnnualPremium - yearly, days);
            (yearly, last, ended) = (t.AnnualPremium, t.Effective, t.Type == TxnType.Cancellation);
            next++;
        }
        return total;
    }
}

/// <summary>Entries stay in the order they were booked, which is not always the order of their numbers.</summary>
public sealed class PolicyAccount(string policy, DateOnly termStart)
{
    public string Policy { get; } = policy;
    public DateOnly TermStart { get; } = termStart;
    public List<LedgerEntry> Entries { get; } = [];
    public decimal Total => Entries.Sum(e => e.Amount);
    public decimal YearlyNow => Entries.Last(e => !e.OutOfSequence).AnnualPremium;
    public bool Cancelled => Entries.Any(e => e.Type == TxnType.Cancellation);
    public bool Has(int sequence) => Entries.Any(e => e.Sequence == sequence);
    public LedgerEntry? Before(int sequence) => Entries.Where(e => e.Sequence < sequence).MaxBy(e => e.Sequence);
    public LedgerEntry? After(int sequence) => Entries.Where(e => e.Sequence > sequence).MinBy(e => e.Sequence);

    public PolicyAccount Copy()
    {
        var c = new PolicyAccount(Policy, TermStart);
        c.Entries.AddRange(Entries);
        return c;
    }
}

public sealed class Ledger
{
    private readonly SortedDictionary<string, PolicyAccount> _accounts = new(StringComparer.Ordinal);

    public IEnumerable<PolicyAccount> Accounts => _accounts.Values;
    public PolicyAccount? Find(string policy) => _accounts.GetValueOrDefault(policy);
    public void Put(PolicyAccount account) => _accounts[account.Policy] = account;

    /// <summary>Books against whatever premium the policy has now. It does not look at the order; that is the trap a late message falls into.</summary>
    public LedgerEntry Book(PolicyTxn t, string messageId)
    {
        var account = CheckCanBook(t);
        account ??= new PolicyAccount(t.Policy, t.Effective);
        var yearly = account.Entries.Count == 0 ? 0 : account.YearlyNow;
        var entry = new LedgerEntry(t.Sequence, t.Type, t.Effective, t.AnnualPremium,
            Premium.For(t.AnnualPremium - yearly, Premium.DaysLeft(account.TermStart, t.Effective)), messageId);
        account.Entries.Add(entry);
        _accounts[t.Policy] = account;
        return entry;
    }

    public PolicyAccount? CheckCanBook(PolicyTxn t)
    {
        var account = Find(t.Policy);
        if (t.Type == TxnType.NewBusiness)
            return account is null ? null : throw new BookingRefused($"Policy {t.Policy} is already on the ledger.");
        if (account is null) throw new BookingRefused($"Policy {t.Policy} is not on the ledger.");
        if (account.Cancelled) throw new BookingRefused($"Policy {t.Policy} is cancelled.");
        if (Premium.DaysLeft(account.TermStart, t.Effective) is < 0 or > Premium.TermDays)
            throw new BookingRefused($"{t.Effective:MMM d, yyyy} is outside the term of policy {t.Policy}.");
        return account;
    }

    /// <summary>
    /// A later transaction was priced as if this one did not exist. So this one is owed only for the days
    /// between its own date and the date of the next one; the policy's present premium stays as it is.
    /// </summary>
    public LedgerEntry BookOutOfSequence(PolicyTxn t, string messageId)
    {
        var account = CheckOutOfSequence(t);
        var before = account.Before(t.Sequence)!;
        var after = account.After(t.Sequence)!;
        var entry = new LedgerEntry(t.Sequence, t.Type, t.Effective, t.AnnualPremium,
            Premium.For(t.AnnualPremium - before.AnnualPremium, after.Effective.DayNumber - t.Effective.DayNumber), messageId, true);
        account.Entries.Add(entry);
        return entry;
    }

    public PolicyAccount CheckOutOfSequence(PolicyTxn t)
    {
        var account = Find(t.Policy) ?? throw new BookingRefused($"Policy {t.Policy} is not on the ledger.");
        if (account.Has(t.Sequence)) throw new BookingRefused($"Transaction {t.Sequence} is already on the ledger.");
        if (t.Type != TxnType.Endorsement) throw new BookingRefused("Only an endorsement can be booked out of sequence.");
        var before = account.Before(t.Sequence) ?? throw new BookingRefused("Nothing is booked ahead of it.");
        var after = account.After(t.Sequence) ?? throw new BookingRefused("Nothing later is booked, so it is not out of sequence.");
        if (t.Effective < before.Effective || t.Effective > after.Effective)
            throw new BookingRefused($"It takes effect on {t.Effective:MMM d, yyyy}, outside the dates of transactions {before.Sequence} and {after.Sequence}.");
        return account;
    }

    public Ledger Copy()
    {
        var c = new Ledger();
        foreach (var a in _accounts.Values) c.Put(a.Copy());
        return c;
    }
}
