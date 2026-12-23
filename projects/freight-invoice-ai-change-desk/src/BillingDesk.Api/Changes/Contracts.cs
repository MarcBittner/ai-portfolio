namespace BillingDesk.Api.Changes;

public interface IInvoiceTotal { decimal Total(Invoice invoice); }
public interface IOpenInvoices { IQueryable<Invoice> Open(BillingDb db); }
public interface IDetention { decimal Charge(Invoice invoice); }
