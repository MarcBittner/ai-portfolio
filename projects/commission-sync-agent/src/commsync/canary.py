"""Release gate for a new connector revision: replay recorded events and diff the money before any traffic."""

from . import ledger

CASES = [(85_000_000, 500, 7000, 2500), (64_000_000, 500, 7000, 0), (123_456_789, 275, 6667, 1250),
         (99_999_999, 250, 5500, 3333), (410_000_050, 600, 8000, 0)]

REVISIONS = {
    "rev-refactor": "Same math, restructured code",
    "rev-float": "Switches the split math to floating point and truncates",
}


def candidate(rev: str, deal: dict) -> list[dict]:
    if rev == "rev-refactor":
        return ledger.journal(dict(deal))
    gross = int(deal["sale_price_cents"] * (deal["commission_bps"] / 10000))
    ref = int(gross * (deal["referral_bps"] / 10000))
    agt = int(gross * (deal["agent_split_bps"] / 10000))
    amounts = {"1200": gross, "2100": agt, "2110": ref, "4000": gross - ref - agt}
    return [{**line, "debit": amounts[line["account"][:4]] if line["debit"] else 0,
             "credit": amounts[line["account"][:4]] if line["credit"] else 0} for line in ledger.journal(deal)]


def run(rev: str) -> dict:
    diffs = []
    for i, (price, bps, split, ref) in enumerate(CASES, 1):
        deal = {"deal_id": f"R-{i}", "sale_price_cents": price, "commission_bps": bps, "agent_id": "A-104",
                "agent_split_bps": split, "referral_bps": ref, "close_date": "2026-12-04"}
        for old, new in zip(ledger.journal(deal), candidate(rev, deal), strict=True):
            delta = (new["debit"] + new["credit"]) - (old["debit"] + old["credit"])
            if delta:
                diffs.append({"deal": deal["deal_id"], "account": old["account"], "delta_cents": delta})
    return {"revision": rev, "replayed": len(CASES), "diffs": diffs, "promote": not diffs,
            "traffic": "0% -> 10% canary" if not diffs else "stays at 0%; current revision keeps 100%"}
