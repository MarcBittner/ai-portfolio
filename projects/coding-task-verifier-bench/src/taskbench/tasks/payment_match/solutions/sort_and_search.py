from bisect import bisect_left


def match(invoices, payments):
    ordered = sorted(((i.ref, n, i.number) for n, i in enumerate(invoices)))
    refs = [row[0] for row in ordered]
    out = []
    for payment in payments:
        at = bisect_left(refs, payment.ref)
        hit = at < len(refs) and refs[at] == payment.ref
        out.append([payment.ident, ordered[at][2] if hit else None])
    return out
