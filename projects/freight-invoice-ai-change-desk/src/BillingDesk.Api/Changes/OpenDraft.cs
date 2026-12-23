namespace BillingDesk.Api.Changes;

public sealed class OpenDraft : IOpenInvoices
{
    public IQueryable<Invoice> Open(BillingDb db) =>
        db.Invoices
            .Where(i => i.Status != "Paid")
            .OrderBy(i => i.Number);
}
