namespace BillPay;

public static class Risk
{
    public static List<Signal> Score(Bill bill, IReadOnlyCollection<Payment> history)
    {
        var signals = new List<Signal>();
        if (bill.NewSupplier)
            signals.Add(new("new-supplier", 25, "First payment to this supplier."));
        if (bill.AccountChanged)
            signals.Add(new("account-changed", 45, "Bank account differs from the last bill from this supplier."));
        if (bill.UsualAmount > 0 && bill.Amount > bill.UsualAmount * 3)
            signals.Add(new("unusual-amount", 30, $"More than three times the usual {bill.UsualAmount:N2}."));
        if (history.Any(p => p.BillId != bill.Id && p.Supplier == bill.Supplier && p.Amount == bill.Amount
                             && p.Currency == bill.Currency && p.Status is Status.Paid or Status.Unconfirmed))
            signals.Add(new("possible-duplicate", 40, "Same supplier and amount already paid under another bill."));
        return signals;
    }
}
