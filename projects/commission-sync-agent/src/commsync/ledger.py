"""Commission math and ERP journal lines. Integer cents only; no model touches this file's numbers."""

from datetime import date

REQUIRED = ("deal_id", "sale_price_cents", "commission_bps", "agent_id", "agent_split_bps", "referral_bps", "close_date")
OPEN_PERIOD_START = date(2026, 12, 1)

AGENTS = {
    "A-104": "R. Okafor",
    "A-117": "M. Lindqvist",
    "A-142": "J. Marchetti",
    "A-410": "S. Banerjee",
}


class Rejected(Exception):
    def __init__(self, code: str, detail: str):
        super().__init__(f"{code}: {detail}")
        self.code, self.detail = code, detail


def _bps(amount: int, bps: int) -> int:
    return (amount * bps + 5000) // 10000


def validate(deal: dict) -> None:
    missing = [k for k in REQUIRED if k not in deal]
    if missing:
        raise Rejected("schema", f"missing field(s): {', '.join(missing)}")
    for k in ("sale_price_cents", "commission_bps", "agent_split_bps", "referral_bps"):
        if type(deal[k]) is not int or deal[k] < 0:
            raise Rejected("schema", f"{k} must be a non-negative integer")
    if deal["agent_id"] not in AGENTS:
        raise Rejected("unknown_agent", f"agent {deal['agent_id']} is not in the directory")
    if deal["agent_split_bps"] + deal["referral_bps"] > 10000:
        total = (deal["agent_split_bps"] + deal["referral_bps"]) / 100
        raise Rejected("split_over_100", f"agent split plus referral is {total:g}% of gross commission")


def posting_date(deal: dict, override: str | None) -> str:
    day = date.fromisoformat(override or deal["close_date"])
    if day < OPEN_PERIOD_START:
        raise Rejected("period_closed", f"ledger period for {day} is closed; open period starts {OPEN_PERIOD_START}")
    return day.isoformat()


def journal(deal: dict, override_date: str | None = None) -> list[dict]:
    validate(deal)
    day = posting_date(deal, override_date)
    gross = _bps(deal["sale_price_cents"], deal["commission_bps"])
    referral = _bps(gross, deal["referral_bps"])
    agent = _bps(gross, deal["agent_split_bps"])
    house = gross - referral - agent
    if house < 0:
        raise Rejected("split_over_100", "rounded splits exceed gross commission")
    lines = [
        ("1200 Accounts receivable", gross, 0),
        (f"2100 Commission payable {deal['agent_id']}", 0, agent),
        ("2110 Referral fee payable", 0, referral),
        ("4000 Brokerage revenue", 0, house),
    ]
    return [{"date": day, "deal": deal["deal_id"], "account": a, "debit": d, "credit": c} for a, d, c in lines if d or c]
