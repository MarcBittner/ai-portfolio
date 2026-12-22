def match(invoices, payments):
    by_ref = {invoice.ref: invoice.number for invoice in invoices}
    return [[p.ident, by_ref.get(p.ref)] for p in payments]
