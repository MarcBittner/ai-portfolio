"""GS1 element strings for the three identifiers on this label. Standard library only."""

FIXED = {"01": 14, "17": 6}
VARIABLE = {"10": 20}
SEPARATOR = "\x1d"


def check_digit(data: str) -> int:
    """Modulo 10 with weights 3 and 1, counted from the right of the digits before the check digit."""
    total = sum(int(d) * (3 if i % 2 == 0 else 1) for i, d in enumerate(reversed(data)))
    return (10 - total % 10) % 10


def gtin_ok(gtin: str) -> bool:
    return len(gtin) == 14 and gtin.isdigit() and check_digit(gtin[:-1]) == int(gtin[-1])


def split(content: str) -> dict[str, str] | None:
    """The identifiers and their values, or None when the string is not one this label can carry."""
    out: dict[str, str] = {}
    i = 0
    while i < len(content):
        ai = content[i : i + 2]
        i += 2
        if ai in out:
            return None
        if ai in FIXED:
            value = content[i : i + FIXED[ai]]
            if len(value) != FIXED[ai]:
                return None
            i += len(value)
        elif ai in VARIABLE:
            end = content.find(SEPARATOR, i)
            end = len(content) if end < 0 else end
            value = content[i:end]
            if not value or len(value) > VARIABLE[ai]:
                return None
            i = end
        else:
            return None
        out[ai] = value
        if content[i : i + 1] == SEPARATOR:
            i += 1
    return out


def expected_elements(record: dict) -> dict[str, str]:
    year, month, day = record["expiry"].split("-")
    return {"01": record["gtin"], "17": year[2:] + month + day, "10": record["lot"]}
