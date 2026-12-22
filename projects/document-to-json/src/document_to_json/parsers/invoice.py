from ..checks import Check, add, equal, total_of
from ..fields import day, find, first_line, money
from .items import check_items, read_items


def parse(lines: list[str]):
    items = read_items(lines)
    fields = {
        "vendor": first_line(lines),
        "invoice_number": find(lines, "invoice (?:number|no\\.?|#)"),
        "invoice_date": day(lines, "invoice date"),
        "due_date": day(lines, "due date"),
        "po_number": find(lines, "(?:po|purchase order) (?:number|no\\.?|#)"),
        "subtotal": money(lines, "sub ?total"),
        "tax": money(lines, r"tax(?: \([\d.]+%\))?"),
        "total": money(lines, "(?:total|amount) due"),
    }
    subtotal, tax, total = (fields[name].value for name in ("subtotal", "tax", "total"))
    issued, due = fields["invoice_date"].value, fields["due_date"].value
    checks = [
        *check_items(items),
        equal("items add up to subtotal", total_of([i.amount for i in items]), subtotal),
        equal("subtotal + tax = total", add(subtotal, tax), total),
    ]
    if issued and due:
        checks.append(Check("due date is not before invoice date", due >= issued, f"{issued} to {due}"))
    return fields, items, checks
