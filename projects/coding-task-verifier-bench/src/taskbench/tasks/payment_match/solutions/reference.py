def match(invoices, payments):
    first = {}
    for invoice in invoices:
        first.setdefault(invoice.ref, invoice.number)
    return [[p.ident, first.get(p.ref)] for p in payments]
