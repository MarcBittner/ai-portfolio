"""Months as plain numbers. Both ends of a job count; "present" is January 2027."""

NOW = "2027-01"
SHORT = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()


def index(month: str) -> int:
    year, m = (NOW if month == "present" else month).split("-")
    return int(year) * 12 + int(m) - 1


def months_of(start: str, end: str) -> range:
    return range(index(start), index(end) + 1)


def union_months(spans) -> int:
    covered: set[int] = set()
    for span in spans:
        covered.update(span)
    return len(covered)


def name(month: str) -> str:
    year, m = (NOW if month == "present" else month).split("-")
    return f"{SHORT[int(m) - 1]} {year}"
