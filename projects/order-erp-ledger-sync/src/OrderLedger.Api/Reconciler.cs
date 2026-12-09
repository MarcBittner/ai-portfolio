namespace OrderLedger.Api;

public static class Reconciler
{
    public static ReconciliationReport Compute(
        IReadOnlyList<OrderState> orders,
        IReadOnlyList<JournalEntry> journals,
        DateTimeOffset now,
        int staleSeconds)
    {
        var findings = new List<Finding>();
        var byRef = journals.ToLookup(j => j.ExternalRef, StringComparer.Ordinal);
        var known = new HashSet<string>(StringComparer.Ordinal);
        var matched = 0;
        long ordersPosted = 0;

        foreach (var o in orders.OrderBy(o => o.OrderId))
        {
            var xref = OrderMath.ExternalRef(o.OrderId);
            known.Add(xref);
            if (o.SyncStatus == SyncStatus.Posted)
            {
                ordersPosted += o.TotalCents;
                var receivable = Receivable(byRef[xref]);
                if (!byRef.Contains(xref))
                    findings.Add(new Finding(FindingKinds.MissingInErp, o.OrderId, xref, o.TotalCents, 0, "Order is marked posted but the ERP has no journal for it"));
                else if (receivable != o.TotalCents)
                    findings.Add(new Finding(FindingKinds.AmountMismatch, o.OrderId, xref, o.TotalCents, receivable, "ERP receivable differs from the order total"));
                else
                    matched++;
            }
            else if (o.SyncStatus == SyncStatus.DeadLetter)
                findings.Add(new Finding(FindingKinds.Stuck, o.OrderId, xref, o.TotalCents, 0, "Posting failed repeatedly and is parked in the dead-letter state"));
            else if ((now - o.CreatedAt).TotalSeconds > staleSeconds)
                findings.Add(new Finding(FindingKinds.Lagging, o.OrderId, xref, o.TotalCents, 0, "Order has waited longer than the sync window"));
        }

        foreach (var j in journals.OrderBy(j => j.ExternalRef, StringComparer.Ordinal))
        {
            var debit = j.Lines.Sum(l => l.DebitCents);
            var credit = j.Lines.Sum(l => l.CreditCents);
            if (!known.Contains(j.ExternalRef))
                findings.Add(new Finding(FindingKinds.Orphan, null, j.ExternalRef, 0, debit, "ERP journal has no matching order"));
            if (debit != credit)
                findings.Add(new Finding(FindingKinds.Unbalanced, OrderMath.OrderIdOf(j.ExternalRef), j.ExternalRef, credit, debit, "Journal debits and credits differ"));
        }

        return new ReconciliationReport(matched, ordersPosted, Receivable(journals), findings);
    }

    static long Receivable(IEnumerable<JournalEntry> journals) =>
        journals.SelectMany(j => j.Lines).Where(l => l.Account == Accounts.Receivable).Sum(l => l.DebitCents - l.CreditCents);
}
