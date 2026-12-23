namespace BillingDesk.Api.Changes;

public sealed class FuelFixed : IInvoiceTotal
{
    const decimal FuelRate = 0.18m;

    public decimal Total(Invoice invoice)
    {
        var total = invoice.Linehaul + invoice.Accessorials + invoice.Linehaul * FuelRate;
        return Math.Round(total, 2, MidpointRounding.AwayFromZero);
    }
}
