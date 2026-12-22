"""One module per document type. Each returns (fields, items, checks)."""

from . import check, invoice, purchase_order, receipt, w2

PARSERS = {
    "receipt": receipt.parse,
    "invoice": invoice.parse,
    "purchase_order": purchase_order.parse,
    "check": check.parse,
    "w2": w2.parse,
}
