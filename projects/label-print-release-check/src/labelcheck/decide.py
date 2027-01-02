"""The decision, from saved measurements and the lot record. Standard library only.

The run beforehand and the live server both call `decide`. It passes only what every test below
allows; anything it cannot tell goes to a person.
"""

from . import gs1

SETTINGS = ("loose", "middle", "strict")
NAMES = {
    "title": "product name",
    "ref": "part number",
    "device": "device number",
    "lot": "lot number",
    "expiry": "expiry date",
    "storage": "storage temperature",
    "single_use": "single-use line",
    "artwork": "artwork version",
    "symbol": "2D code",
}
# Where the value starts in its printed line, after the words before it.
VALUE_START = {"title": 0, "ref": 4, "device": 5, "lot": 4, "expiry": 7, "storage": 6, "single_use": 0,
               "artwork": 14}
VALUE_END = {"storage": 17}
REQUIRED = ("device", "lot", "expiry", "storage", "symbol")
IDENTIFIERS = {"01": "device number", "17": "expiry date", "10": "lot number"}


def _text(record: dict, field: str) -> str:
    from_record = {
        "title": record["product"],
        "ref": f"REF {record['ref']}",
        "device": f"(01) {record['gtin']}",
        "lot": f"LOT {record['lot']}",
        "expiry": f"USE BY {record['expiry']}",
        "storage": f"STORE {record['storage_low']} TO {record['storage_high']} °C",
        "single_use": "SINGLE USE",
        "artwork": f"ART TS-L7 REV {record['artwork']}",
    }
    return from_record[field]


def place(record: dict, field: str, index: int) -> str:
    """'The last digit of the expiry date', in the words a person would use."""
    text = _text(record, field)
    name = NAMES[field]
    char = text[index]
    if field == "storage" and char in "-.":
        return "The minus sign in the storage temperature" if char == "-" else (
            "A decimal point in the storage temperature")
    if index < VALUE_START[field] or index >= VALUE_END.get(field, len(text)):
        return f"A character beside the {name}"
    if field == "artwork":
        return "The artwork version letter"
    value = text[VALUE_START[field] : VALUE_END.get(field, len(text))]
    if not char.isalnum():
        return f"A character in the {name}"
    kind = "digit" if char.isdigit() else "letter"
    same = [i for i, c in enumerate(value) if c.isdigit() == char.isdigit() and c.isalnum()]
    nth = same.index(index - VALUE_START[field]) + 1
    if nth == len(same):
        return f"The last {kind} of the {name}"
    ordinal = {1: "first", 2: "second", 3: "third"}.get(nth, f"{nth}th")
    return f"The {ordinal} {kind} of the {name}"


def _wrong_text(record: dict, item: dict) -> str:
    where = place(record, item["field"], item["index"])
    expected, seen = item["expected"], item["seen"]
    if expected == " ":
        return f"There is a mark in the {NAMES[item['field']]} where the approved label is blank."
    if seen == " ":
        tail = "" if expected in "-." else f" It should be {expected}."
        return f"{where} is missing or too faint to count.{tail}"
    # The check also records which character fitted best. That guess is often wrong, so it is not shown.
    return f"{where} does not match the approved label. It should be {expected}."


def _readable(identifier: str, value: str | None) -> str:
    if value is None:
        return "missing"
    if identifier == "17" and len(value) == 6:
        return f"20{value[:2]}-{value[2:4]}-{value[4:]}"
    return value


def _code_faults(content: str, record: dict) -> str | None:
    elements = gs1.split(content)
    if elements is None:
        return "The 2D code does not hold a device number, expiry date and lot number in the standard form."
    if not gs1.gtin_ok(elements.get("01", "")):
        return "The device number in the 2D code fails its check digit."
    for identifier, expected in gs1.expected_elements(record).items():
        found = elements.get(identifier)
        if found != expected:
            shown, wanted = _readable(identifier, found), _readable(identifier, expected)
            return (f"The 2D code says the {IDENTIFIERS[identifier]} is {shown}. "
                    f"The lot record says {wanted}.")
    return None


def _result(decision, cause, reason, box=None, measured="", limit="", severity=0.0) -> dict:
    return {"decision": decision, "cause": cause, "reason": reason, "box": box, "measured": measured,
            "limit": limit, "severity": severity}


def decide(m: dict, record: dict, limits: dict, setting: str) -> dict:
    boxes = m.get("boxes", {})
    if not m["straight"] or m["fit"] < limits["fit"]:
        return _result("person", "straight",
                       "Cannot tell: the label in this photo could not be found and straightened.",
                       None, f"{m['fit']:.3f}", f"{limits['fit']:.3f}", 2.5)

    # What the label says. No setting changes these.
    if m["code"] is not None:
        fault = _code_faults(m["code"], record)
        if fault:
            return _result("person", "code", fault, boxes.get("symbol"), m["code"].replace(gs1.SEPARATOR, " "),
                           "".join(k + v for k, v in gs1.expected_elements(record).items()), 4.5)
    wrong = [w for w in m["wrong"] if w["gain"] >= limits["content_gain"]]
    if wrong:
        # Name a digit of a required field before a mark elsewhere.
        worst = max(wrong, key=lambda w: (w["field"] in REQUIRED, w["expected"] != " ", w["gain"]))
        return _result("person", "text", _wrong_text(record, worst), worst["box"], f"{worst['gain']:.3f}",
                       f"{limits['content_gain']:.3f}",
                       (5.0 if worst["field"] in REQUIRED else 3.5) + min(worst["gain"], 0.9))

    # What could not be looked at.
    for field, share in sorted(m["glare"].items()):
        if share > limits["glare"]:
            return _result("person", "glare", f"Cannot tell: glare covers the {NAMES[field]}.", boxes.get(field),
                           f"{share:.3f}", f"{limits['glare']:.3f}", 2.4)
    if m["code"] is None:
        return _result("person", "unreadable", "Cannot tell: the 2D code could not be read.", boxes.get("symbol"),
                       "not read", "read", 2.6)

    # How well it is printed. Only this has a setting.
    worst = m["print"]
    limit = limits["print"][setting]
    if worst["score"] > limit:
        what = "ink is missing or too pale" if worst["kind"] == "missing" else "there is ink that does not belong"
        where = NAMES[worst["field"]]
        if worst["field"] == "symbol":
            size = f"{worst['score']:.0%} of the small squares in that patch are wrong"
        elif worst["score"] < 1:
            size = f"The wrong patch is {worst['score']:.0%} of the ink of one character"
        else:
            size = "The wrong patch is larger than a whole character"
        reason = f"Print damaged in the {where}: {what}. {size}; the {setting} check allows {limit:.0%}."
        return _result("person", "print", reason, worst["box"], f"{worst['score']:.3f}", f"{limit:.3f}",
                       1.0 + min(worst["score"], 0.99))
    return _result("pass", "ok", "No difference beyond the limit was found.", None, f"{worst['score']:.3f}", f"{limit:.3f}")
