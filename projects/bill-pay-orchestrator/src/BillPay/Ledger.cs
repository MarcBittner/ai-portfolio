namespace BillPay;

public sealed class Ledger
{
    private readonly List<JournalEntry> _entries = [];

    public IReadOnlyList<JournalEntry> Entries => _entries;

    public void Post(string paymentId, string kind, string currency, params Posting[] lines)
    {
        if (lines.Sum(l => l.Debit) != lines.Sum(l => l.Credit))
            throw new InvalidOperationException($"Unbalanced entry for {paymentId}");
        _entries.Add(new(paymentId, kind, currency, lines));
    }

    public bool Balanced =>
        _entries.All(e => e.Lines.Sum(l => l.Debit) == e.Lines.Sum(l => l.Credit));

    public IEnumerable<object> Balances() => _entries
        .SelectMany(e => e.Lines.Select(l => (e.Currency, l.Account, l.Debit, l.Credit)))
        .GroupBy(x => (x.Currency, x.Account))
        .OrderBy(g => g.Key.Currency).ThenBy(g => g.Key.Account)
        .Select(g => new { g.Key.Currency, g.Key.Account, Debit = g.Sum(x => x.Debit), Credit = g.Sum(x => x.Credit) });
}
