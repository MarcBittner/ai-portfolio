def match(invoices, payments):
    """For each payment: [payment ident, number of the first invoice with its ref, or None]."""
    out = []
    for payment in payments:
        found = None
        for invoice in invoices:
            if invoice.ref == payment.ref:
                found = invoice.number
                break
        out.append([payment.ident, found])
    return out
