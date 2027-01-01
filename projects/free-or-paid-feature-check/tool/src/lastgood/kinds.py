"""Whether a column now holds a kind of value it did not hold before."""

import datetime
import re

from lastgood.read import plural, shown

NUMBER = re.compile(r"-?(0|[1-9][0-9]*)(\.[0-9]+)?")
DAY = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
TIME = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}[ T][0-9]{2}:[0-9]{2}(:[0-9]{2}(\.[0-9]+)?)?(Z|[+-][0-9]{2}:?[0-9]{2})?")
SLASHES = re.compile(r"[0-9]{1,2}/[0-9]{1,2}/([0-9]{2}|[0-9]{4})")
DOTS = re.compile(r"[0-9]{1,2}\.[0-9]{1,2}\.[0-9]{4}")


def kind(value):
    """The kind of a cell that is not empty. "007" is text: as a number it would lose its zeros."""
    number = NUMBER.fullmatch(value)
    if number:
        return "decimal number" if number.group(2) else "whole number"
    if DAY.fullmatch(value):
        try:
            datetime.date.fromisoformat(value)
            return "date (year-month-day)"
        except ValueError:
            return "text"
    if TIME.fullmatch(value):
        return "date and time"
    if SLASHES.fullmatch(value):
        return "date written with slashes"
    if DOTS.fullmatch(value):
        return "date written with dots"
    if value.lower() in ("yes", "no", "true", "false"):
        return "yes or no"
    return "text"


class Part:
    def __init__(self, header, **_):
        self.seen = [{} for _ in header]

    def row(self, n, cells):
        for seen, value in zip(self.seen, cells):
            value = value.strip()
            if value:
                k = kind(value)
                if k in seen:
                    seen[k]["count"] += 1
                else:
                    seen[k] = {"count": 1, "row": n, "value": shown(value)}

    def finish(self, result):
        for col, seen in zip(result["columns"], self.seen):
            col["kinds"] = seen


def compare(pairs):
    found = []
    for old, new in pairs:
        before = old.get("kinds", {})
        for name, info in new.get("kinds", {}).items():
            # A whole number is also a valid decimal number.
            if name in before or (name == "whole number" and "decimal number" in before):
                continue
            text = (
                f'Column "{new["name"]}" now holds {name}, which it did not before: '
                f'{plural(info["count"], "cell")}, first in data row {info["row"]} ("{info["value"]}").'
            )
            found.append((new["name"], text))
    return found
