"""The comparison. Deterministic: every finding carries the lines it came from."""

from dataclasses import asdict

from . import reader

CHECKS = [
    "OVER_QUANTITY",
    "UNDER_QUANTITY",
    "NO_EVIDENCE",
    "DUPLICATE_ENTRY",
    "UNIT_MISMATCH",
    "NO_QUANTITY",
    "NOT_ON_CHANGE_ORDER",
    "UNREAD_LINE",
]
BLOCKING = {"OVER_QUANTITY", "UNDER_QUANTITY", "NO_EVIDENCE", "NOT_ON_CHANGE_ORDER"}
ENTRY_CHECK = {
    "duplicate": "DUPLICATE_ENTRY",
    "unit": "UNIT_MISMATCH",
    "no_qty": "NO_QUANTITY",
    "off_order": "NOT_ON_CHANGE_ORDER",
    "unread": "UNREAD_LINE",
}


def num(x: float) -> str:
    return f"{x:,.2f}".rstrip("0").rstrip(".")


def usd(cents: int) -> str:
    return f"${cents / 100:,.2f}"


def run(co_text: str, log_text: str, use_model: bool = True, visitor: str = "", disabled: tuple = ()) -> dict:
    items = reader.change_order(co_text)
    entries = reader.daily_log(log_text, items, use_model, visitor)
    findings: list[dict] = []

    def add(check, co_lines, log_lines, message, cents=0):
        if check not in disabled:
            findings.append(
                {
                    "check": check,
                    "severity": "block" if check in BLOCKING else "review",
                    "co_lines": co_lines,
                    "log_lines": log_lines,
                    "message": message,
                    "cents": cents,
                }
            )

    rows = []
    for item in items:
        work = [e for e in entries if e.kind == "work" and e.item == item.line]
        logged = round(sum(e.qty for e in work), 2)
        diff = round(logged - item.qty, 2)
        cents = round(diff * item.cents)
        sources = [e.line for e in work]
        unit = "sheets" if item.unit == "sheet" else item.unit
        rows.append(
            {
                "line": item.line,
                "name": item.name,
                "unit": unit,
                "ordered": item.qty,
                "logged": logged,
                "difference": diff,
                "cents": cents,
                "log_lines": sources,
            }
        )
        if not work:
            add("NO_EVIDENCE", [item.line], [],
                f"{item.name}: the change order claims {num(item.qty)} {unit}, the log shows no installed quantity.",
                -cents)
        elif diff > 0:
            add("OVER_QUANTITY", [item.line], sources,
                f"{item.name}: the log shows {num(logged)} {unit}, the change order covers {num(item.qty)}. "
                f"{num(diff)} {unit} ({usd(cents)}) built and not written up.", cents)
        elif diff < 0:
            add("UNDER_QUANTITY", [item.line], sources,
                f"{item.name}: the change order claims {num(item.qty)} {unit}, the log supports {num(logged)}. "
                f"{usd(-cents)} has no field record.", -cents)

    for e in entries:
        if e.kind in ENTRY_CHECK:
            add(ENTRY_CHECK[e.kind], [e.item] if e.item else [], [e.line], f"Log line {e.line}: {e.note}.")

    blockers = sum(f["severity"] == "block" for f in findings)
    return {
        "rows": rows,
        "findings": findings,
        "entries": [asdict(e) for e in entries],
        "decision": "hold" if blockers else "review" if findings else "match",
        "unwritten_cents": sum(r["cents"] for r in rows if r["cents"] > 0),
        "unsupported_cents": -sum(r["cents"] for r in rows if r["cents"] < 0),
    }
