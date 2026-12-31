"""The tie-out. Fixed rules on the two sources; no model is involved."""
from . import data

FIXES = ("210", "510")


def prorated(rent, start):
    return rent * (data.MONTH_DAYS - int(start[8:]) + 1) // data.MONTH_DAYS


def corrections(suite, lines):
    """The correcting entries the books need for one open suite."""
    lease = next(x for x in data.LEASES if x["suite"] == suite)
    if suite == "210":
        wrong = next(e for e in lines if e["suite"] == suite and e["account"] == data.OTHER_ACCOUNT)
        return [dict(wrong, entry="ADJ-1", amount=-wrong["amount"], memo="Take rent out of Other income"),
                dict(wrong, entry="ADJ-2", account=data.RENT_ACCOUNT, memo="Put rent into Base rent")]
    billed = next(e for e in lines if e["suite"] == lease["suite"] and e["account"] == data.RENT_ACCOUNT)
    return [dict(billed, entry="ADJ-3", amount=-billed["amount"], memo="Reverse charge after lease end")]


def classify(lease, roll, lines):
    mine = [e for e in lines if e["suite"] == lease["suite"]]
    booked = sum(e["amount"] for e in mine if e["account"] == data.RENT_ACCOUNT)
    diff = roll - booked
    if diff == 0:
        kind = "agrees"
    elif booked == 0 and lease["free_month"] == data.MONTH_START[:7]:
        kind = "free_month"
    elif lease["start"] > data.MONTH_START and booked == prorated(lease["rent"], lease["start"]):
        kind = "part_month"
    elif any(e["account"] != data.RENT_ACCOUNT and e["amount"] == diff and "rent" in e["memo"].lower() for e in mine):
        kind = "wrong_account"
    elif lease["end"] < data.MONTH_START and booked > 0:
        kind = "billed_after_end"
    else:
        kind = "unexplained"
    return kind, booked, diff, mine


LABELS = {
    "agrees": "Agrees", "free_month": "Free month", "part_month": "Part month",
    "wrong_account": "Booked to the wrong account", "billed_after_end": "Billed after the lease ended",
    "unexplained": "No reason found",
}
ALLOWED = ("free_month", "part_month")
OPEN = ("wrong_account", "billed_after_end", "unexplained")


def tie(fixed=()):
    fixed = [s for s in FIXES if s in fixed]
    lines = data.ledger()
    added = []
    for s in fixed:
        added += corrections(s, lines)
    lines += added
    roll = data.rent_roll()
    rows = []
    for lease in data.LEASES:
        kind, booked, diff, mine = classify(lease, roll[lease["suite"]], lines)
        state = "corrected" if lease["suite"] in fixed and kind == "agrees" else (
            "allowed" if kind in ALLOWED else "open" if kind in OPEN else "agrees")
        rows.append({"suite": lease["suite"], "tenant": lease["tenant"], "roll": roll[lease["suite"]],
                     "books": booked, "diff": diff, "kind": kind, "state": state,
                     "label": "Corrected" if state == "corrected" else LABELS[kind],
                     "clause": lease["clause"],
                     "postings": [{"entry": e["entry"], "account": e["account"],
                                   "account_name": data.ACCOUNTS[e["account"]], "amount": e["amount"],
                                   "memo": e["memo"]} for e in mine]})
    total_roll = sum(r["roll"] for r in rows)
    total_books = sum(r["books"] for r in rows)
    allowed = sum(r["diff"] for r in rows if r["state"] == "allowed")
    open_rows = [r for r in rows if r["state"] == "open"]
    open_net = sum(r["diff"] for r in open_rows)
    return {
        "rows": rows, "roll": total_roll, "books": total_books, "difference": total_roll - total_books,
        "allowed": allowed, "open_net": open_net, "open_gross": sum(abs(r["diff"]) for r in open_rows),
        "open_count": len(open_rows), "unexplained": total_roll - total_books - allowed - open_net,
        "may_report": not open_rows, "next_fix": next((r["suite"] for r in open_rows if r["suite"] in FIXES), None),
        "fixed": fixed, "leases": len(rows), "agreeing": sum(r["kind"] == "agrees" for r in rows),
    }
