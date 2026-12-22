from ..checks import equal, total_of
from ..fields import day, find, first_line, money
from .items import check_items, read_items


def parse(lines: list[str]):
    items = read_items(lines)
    fields = {
        "buyer": first_line(lines),
        "po_number": find(lines, "(?:po|purchase order) (?:number|no\\.?|#)"),
        "order_date": day(lines, "order date"),
        "vendor": find(lines, "vendor"),
        "total": money(lines, "(?:order )?total"),
    }
    checks = [
        *check_items(items),
        equal("items add up to total", total_of([i.amount for i in items]), fields["total"].value),
    ]
    return fields, items, checks
