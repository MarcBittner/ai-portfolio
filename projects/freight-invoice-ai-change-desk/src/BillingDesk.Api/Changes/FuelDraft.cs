namespace BillingDesk.Api.Changes;

public sealed class FuelDraft : IInvoiceTotal
{
    const decimal FuelRate = 0.18m;

    public decimal Total(Invoice invoice)
    {
        var charges = invoice.Linehaul + invoice.Accessorials;
        var fuel = Math.Round(charges * FuelRate, 2);
        return charges + fuel;
    }
}
