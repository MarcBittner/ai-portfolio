namespace BillingDesk.Api.Changes;

public sealed class OpenCurrent : IOpenInvoices
{
    public IQueryable<Invoice> Open(BillingDb db) =>
        db.Invoices.ToList()
            .Where(i => i.Status == "Open" && !i.Voided)
            .AsQueryable();
}
