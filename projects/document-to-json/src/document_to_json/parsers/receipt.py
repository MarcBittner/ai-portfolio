from ..checks import add, equal, total_of
from ..fields import day, first_line, money
from .items import check_items, read_items


def parse(lines: list[str]):
    items = read_items(lines)
    fields = {
        "merchant": first_line(lines),
        "date": day(lines, "date"),
        "subtotal": money(lines, "sub ?total"),
        "tax": money(lines, r"(?:sales )?tax(?: \([\d.]+%\))?"),
        "total": money(lines, "total"),
    }
    subtotal, tax, total = (fields[name].value for name in ("subtotal", "tax", "total"))
    checks = [
        *check_items(items),
        equal("items add up to subtotal", total_of([i.amount for i in items]), subtotal),
        equal("subtotal + tax = total", add(subtotal, tax), total),
    ]
    return fields, items, checks
