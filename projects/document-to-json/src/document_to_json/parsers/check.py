from ..checks import Check, equal
from ..fields import day, find, first_line, money
from ..words import amount_in_words


def parse(lines: list[str]):
    fields = {
        "payer": first_line(lines),
        "check_number": find(lines, "check (?:number|no\\.?|#)"),
        "date": day(lines, "date"),
        "payee": find(lines, "pay to the order of"),
        "amount": money(lines, "amount"),
        "amount_in_words": find(lines, "amount in words"),
        "memo": find(lines, "memo"),
    }
    written = fields["amount_in_words"].value
    spoken = amount_in_words(written) if written else None
    if spoken is None:
        checks = [Check("words match figures", False, "cannot read the written amount")]
    else:
        checks = [equal("words match figures", spoken, fields["amount"].value, tolerance=0)]
    return fields, [], checks
