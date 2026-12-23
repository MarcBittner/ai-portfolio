namespace BillingDesk.Api.Changes;

public sealed class OpenFixed : IOpenInvoices
{
    public IQueryable<Invoice> Open(BillingDb db) =>
        db.Invoices
            .Where(i => i.Status == "Open" && !i.Voided)
            .OrderBy(i => i.Number);
}
