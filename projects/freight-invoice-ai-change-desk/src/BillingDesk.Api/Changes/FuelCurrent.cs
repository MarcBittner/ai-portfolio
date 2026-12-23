namespace BillingDesk.Api.Changes;

public sealed class FuelCurrent : IInvoiceTotal
{
    public decimal Total(Invoice invoice) =>
        invoice.Linehaul + invoice.Accessorials;
}
